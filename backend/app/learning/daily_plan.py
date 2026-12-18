"""Tuần 10 (A3) + Tuần 13 Lượt 4 (G4): Kế hoạch 'Bài hôm nay' (DailyPlan) — hàm THUẦN, tất định, không gọi LLM.

Ràng buộc bắt buộc:
- Tổng thời gian ước tính luôn trong [min_minutes, max_minutes] (mặc định 5–10 phút) khi nguồn có đủ mục;
  tuyệt đối không vượt max_minutes.
- Không trùng lặp bước theo khóa duy nhất `(kind, target_key)` (loại bước + bài/lỗi/đích mục tiêu), giữ bước có ưu tiên cao hơn;
  đồng thời không lặp lại cùng `exercise_id` giữa thẻ ôn và bài tập.
- Không vượt trình độ hiện tại của người học (`current_level`): bài cấp cao hơn chỉ được phép khi ĐỒNG THỜI người học đã làm
  xong bài xếp lớp (`has_completed_placement=True`) VÀ mọi bài tiên quyết của bài đó trong `lesson_graph_v1.json` đều đạt ngưỡng.
- Thứ tự xen kẽ giữa các dạng (review → dictation → vocab → exercise → ...) và 100% tất định theo `seed`.
"""
from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from urllib.parse import quote

from app.learning.recommendations import (
    LEVEL_RANK,
    PREREQ_PASS_MASTERY,
    LessonNode,
    is_lesson_unlocked,
    load_lesson_graph,
)

STEP_MINUTES: dict[str, float] = {
    "review": 1.0,
    "dictation": 1.0,
    "vocab": 0.5,
    "exercise": 1.5,
}


@dataclass(frozen=True)
class PlanStep:
    step_id: str
    kind: str  # "review" | "dictation" | "vocab" | "exercise"
    ref_id: str
    title: str
    estimated_minutes: float
    target_path: str
    completed: bool = False

    def to_dict(self) -> dict:
        return {
            "step_id": self.step_id,
            "kind": self.kind,
            "ref_id": self.ref_id,
            "title": self.title,
            "estimated_minutes": self.estimated_minutes,
            "target_path": self.target_path,
            "completed": self.completed,
        }


@dataclass(frozen=True)
class DailyPlan:
    steps: tuple[PlanStep, ...]
    estimated_minutes: float
    min_steps_to_complete: int
    completed_steps: int

    def to_dict(self) -> dict:
        return {
            "steps": [s.to_dict() for s in self.steps],
            "estimated_minutes": self.estimated_minutes,
            "min_steps_to_complete": self.min_steps_to_complete,
            "completed_steps": self.completed_steps,
            "total_steps": len(self.steps),
        }


def _extract_target(item: dict) -> str:
    for field in ("target_key", "document_id", "topic", "error_type"):
        val = item.get(field)
        if val is not None and str(val).strip():
            return str(val).strip().lower()
    title = str(item.get("title") or "").strip()
    if ":" in title:
        suffix = title.split(":", 1)[1].strip().lower()
        if suffix:
            return suffix
    return str(item["id"]).strip().lower()


def step_unique_key(kind: str, item: dict) -> tuple[str, str]:
    """Khóa duy nhất của mỗi bước trong kế hoạch: (loại bước, bài/lỗi/đích mục tiêu)."""
    return (kind, _extract_target(item))


def is_item_level_allowed(
    item: dict,
    *,
    current_level: str,
    mastery: Mapping[str, float] | None = None,
    has_completed_placement: bool = False,
    graph_by_id: Mapping[str, LessonNode] | None = None,
) -> bool:
    """Kiểm trình độ cho mục ứng viên: không vượt `current_level`, trừ ngoại lệ đồ thị tiên quyết khi đã xong placement."""
    user_rank = LEVEL_RANK.get(current_level, 1)
    doc_id = str(item.get("document_id") or "").strip()
    node = graph_by_id.get(doc_id) if (graph_by_id and doc_id) else None
    item_level = str(item.get("level") or (node.level if node else "")).strip()
    if not item_level:
        return True
    item_rank = LEVEL_RANK.get(item_level, 99)
    if item_rank <= user_rank:
        return True
    if not has_completed_placement or node is None or not node.prerequisites or not mastery or not graph_by_id:
        return False
    if any(mastery.get(pid, 0.0) < PREREQ_PASS_MASTERY for pid in node.prerequisites):
        return False
    return is_lesson_unlocked(node, dict(mastery), dict(graph_by_id), current_level)


def _pick_unique(
    items: list[dict],
    rng: random.Random,
    seen_keys: set[tuple[str, str]],
    seen_refs: set[str],
    kind: str,
    cap: int,
    *,
    current_level: str,
    mastery: Mapping[str, float] | None,
    has_completed_placement: bool,
    graph_by_id: Mapping[str, LessonNode],
    check_level: bool = True,
) -> list[dict]:
    if cap <= 0:
        return []
    # Bước 1: lọc trình độ và khử trùng theo thứ tự đầu vào để luôn giữ mục có ưu tiên cao hơn khi trùng khóa.
    candidates: list[dict] = []
    local_keys: set[tuple[str, str]] = set()
    local_refs: set[str] = set()
    for it in items:
        ref = str(it["id"])
        ukey = step_unique_key(kind, it)
        if ukey in seen_keys or ukey in local_keys or ref in seen_refs or ref in local_refs:
            continue
        if check_level and not is_item_level_allowed(
            it,
            current_level=current_level,
            mastery=mastery,
            has_completed_placement=has_completed_placement,
            graph_by_id=graph_by_id,
        ):
            continue
        local_keys.add(ukey)
        local_refs.add(ref)
        candidates.append(it)

    # Bước 2: trộn tất định trong từng nhóm cùng mức `priority` (mặc định 0) để vừa giữ thứ tự ưu tiên vừa đa dạng theo ngày.
    decorated = [(int(it.get("priority", 0)), rng.random(), idx, it) for idx, it in enumerate(candidates)]
    decorated.sort(key=lambda row: (row[0], row[1], row[2]))

    picked: list[dict] = []
    for _prio, _tie, _idx, it in decorated:
        ukey = step_unique_key(kind, it)
        ref = str(it["id"])
        seen_keys.add(ukey)
        if kind in ("review", "exercise"):
            seen_refs.add(ref)
        picked.append(it)
        if len(picked) >= cap:
            break
    return picked


def exercise_target_path(exercise_id: object) -> str:
    """Đường mở đúng bài tập của bước kế hoạch (LearnPage đọc tham số `exercise`)."""
    return f"/learn?exercise={quote(str(exercise_id), safe='')}"


def build_daily_plan(
    *,
    seed: int,
    due_reviews: list[dict],
    dictation_pool: list[dict],
    new_vocab_pool: list[dict],
    error_exercises: list[dict],
    fallback_exercises: list[dict],
    completed_refs: set[str] | None = None,
    min_minutes: int = 5,
    max_minutes: int = 10,
    current_level: str = "A1",
    mastery: Mapping[str, float] | None = None,
    has_completed_placement: bool = False,
    lesson_graph: Sequence[LessonNode] | None = None,
) -> DailyPlan:
    """Dựng kế hoạch Bài hôm nay tất định từ trạng thái người học (không gọi DB/LLM)."""
    rng = random.Random(seed)
    done = completed_refs or set()
    seen_keys: set[tuple[str, str]] = set()
    seen_refs: set[str] = set()
    nodes = tuple(lesson_graph) if lesson_graph is not None else load_lesson_graph()
    graph_by_id = {n.lesson_id: n for n in nodes}

    common_kw = dict(
        current_level=current_level,
        mastery=mastery,
        has_completed_placement=has_completed_placement,
        graph_by_id=graph_by_id,
    )

    # Thứ tự ưu tiên: thẻ ôn đến hạn → chính tả → từ mới → bài luyện đúng lỗi (ưu tiên cao hơn fallback) → fallback.
    reviews = _pick_unique(due_reviews, rng, seen_keys, seen_refs, "review", 3, check_level=False, **common_kw)
    dictations = _pick_unique(dictation_pool, rng, seen_keys, seen_refs, "dictation", 3, **common_kw)
    vocabs = _pick_unique(new_vocab_pool, rng, seen_keys, seen_refs, "vocab", 3, **common_kw)
    exercises = _pick_unique(error_exercises, rng, seen_keys, seen_refs, "exercise", 2, **common_kw)
    if len(exercises) < 2:
        extra_ex = _pick_unique(fallback_exercises, rng, seen_keys, seen_refs, "exercise", 2 - len(exercises), **common_kw)
        exercises.extend(extra_ex)

    buckets: dict[str, list[PlanStep]] = {
        "review": [
            PlanStep(
                step_id=f"review:{it['id']}",
                kind="review",
                ref_id=str(it["id"]),
                title=str(it.get("title", "Ôn thẻ đến hạn")),
                estimated_minutes=STEP_MINUTES["review"],
                target_path="/vocab" if str(it["id"]).startswith("v-") else "/review",
                completed=f"review:{it['id']}" in done,
            )
            for it in reviews
        ],
        "dictation": [
            PlanStep(
                step_id=f"dictation:{it['id']}",
                kind="dictation",
                ref_id=str(it["id"]),
                title=str(it.get("title", "Chép chính tả")),
                estimated_minutes=STEP_MINUTES["dictation"],
                target_path="/learn?tab=dictation",
                completed=f"dictation:{it['id']}" in done,
            )
            for it in dictations
        ],
        "vocab": [
            PlanStep(
                step_id=f"vocab:{it['id']}",
                kind="vocab",
                ref_id=str(it["id"]),
                title=str(it.get("title", f"Từ mới: {it['id']}")),
                estimated_minutes=STEP_MINUTES["vocab"],
                target_path="/vocab",
                completed=f"vocab:{it['id']}" in done,
            )
            for it in vocabs
        ],
        "exercise": [
            PlanStep(
                step_id=f"exercise:{it['id']}",
                kind="exercise",
                ref_id=str(it["id"]),
                title=str(it.get("title", "Luyện lỗi hay mắc")),
                estimated_minutes=STEP_MINUTES["exercise"],
                target_path=exercise_target_path(it["id"]),
                completed=f"exercise:{it['id']}" in done,
            )
            for it in exercises
        ],
    }

    # Xen kẽ thứ tự theo vòng tròn để không lặp nhàm chán, luôn tôn trọng ngân sách max_minutes
    order = ("review", "dictation", "vocab", "exercise")
    selected: list[PlanStep] = []
    total_min = 0.0
    while True:
        progressed = False
        for kind in order:
            if buckets[kind]:
                cand = buckets[kind][0]
                if total_min + cand.estimated_minutes <= float(max_minutes) + 1e-9:
                    selected.append(buckets[kind].pop(0))
                    total_min = round(total_min + cand.estimated_minutes, 2)
                    progressed = True
        if not progressed:
            break

    # Nếu chưa đủ min_minutes (VD: người mới chưa có thẻ ôn), bổ sung thêm từ dictation/fallback/vocab không trùng & đúng trình độ
    if total_min < float(min_minutes):
        extra_pools = [
            ("dictation", dictation_pool, "/learn?tab=dictation", "Chép chính tả"),
            ("exercise", fallback_exercises, "/learn", "Luyện tập thêm"),
            ("vocab", new_vocab_pool, "/review?tab=vocab", "Từ mới"),
        ]
        for kind, raw_pool, path, default_title in extra_pools:
            if total_min >= float(min_minutes):
                break
            extra_items = _pick_unique(raw_pool, rng, seen_keys, seen_refs, kind, 5, **common_kw)
            for it in extra_items:
                dur = STEP_MINUTES[kind]
                if total_min + dur <= float(max_minutes) + 1e-9:
                    step_id = f"{kind}:{it['id']}"
                    selected.append(
                        PlanStep(
                            step_id=step_id,
                            kind=kind,
                            ref_id=str(it["id"]),
                            title=str(it.get("title", default_title)),
                            estimated_minutes=dur,
                            target_path=exercise_target_path(it["id"]) if kind == "exercise" else path,
                            completed=step_id in done,
                        )
                    )
                    total_min = round(total_min + dur, 2)
                if total_min >= float(min_minutes):
                    break

    completed_steps = sum(1 for s in selected if s.completed)
    min_req = max(1, min(3, len(selected))) if selected else 0
    return DailyPlan(
        steps=tuple(selected),
        estimated_minutes=round(total_min, 2),
        min_steps_to_complete=min_req,
        completed_steps=completed_steps,
    )
