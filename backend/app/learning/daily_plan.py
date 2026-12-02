"""Tuần 10 (A3): Kế hoạch 'Bài hôm nay' (DailyPlan) — hàm THUẦN, tất định theo hạt giống, không gọi LLM.

Ràng buộc bắt buộc:
- Tổng thời gian ước tính luôn trong [min_minutes, max_minutes] (mặc định 5–10 phút) khi nguồn có đủ mục;
  tuyệt đối không vượt max_minutes.
- Không trùng lặp bài/thẻ (mọi step có unique_key duy nhất).
- Thứ tự xen kẽ giữa các dạng (review → dictation → vocab → exercise → ...) để không gây chán.
- Luôn trả kế hoạch hợp lệ ngay cả khi thiếu dữ liệu (người mới chưa có sổ lỗi hoặc chưa có thẻ ôn).
"""
from __future__ import annotations

import random
from dataclasses import dataclass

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


def _dedup_shuffle(items: list[dict], rng: random.Random, seen: set[str], kind: str, cap: int) -> list[dict]:
    pool = [it for it in items if f"{kind}:{it['id']}" not in seen]
    rng.shuffle(pool)
    picked: list[dict] = []
    for it in pool:
        key = f"{kind}:{it['id']}"
        if key in seen:
            continue
        seen.add(key)
        picked.append(it)
        if len(picked) >= cap:
            break
    return picked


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
) -> DailyPlan:
    """Dựng kế hoạch Bài hôm nay tất định từ trạng thái người học (không gọi DB/LLM)."""
    rng = random.Random(seed)
    done = completed_refs or set()
    seen: set[str] = set()

    # Tối đa theo đặc tả A3: 3 thẻ ôn, 3 câu chính tả, 3 từ mới, 1–2 bài luyện đúng lỗi (thiếu → fallback)
    reviews = _dedup_shuffle(due_reviews, rng, seen, "review", 3)
    dictations = _dedup_shuffle(dictation_pool, rng, seen, "dictation", 3)
    vocabs = _dedup_shuffle(new_vocab_pool, rng, seen, "vocab", 3)
    exercises = _dedup_shuffle(error_exercises, rng, seen, "exercise", 2)
    if len(exercises) < 2:
        extra_ex = _dedup_shuffle(fallback_exercises, rng, seen, "exercise", 2 - len(exercises))
        exercises.extend(extra_ex)

    buckets: dict[str, list[PlanStep]] = {
        "review": [
            PlanStep(
                step_id=f"review:{it['id']}",
                kind="review",
                ref_id=str(it["id"]),
                title=str(it.get("title", "Ôn thẻ đến hạn")),
                estimated_minutes=STEP_MINUTES["review"],
                target_path="/review",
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
                target_path="/review?tab=vocab",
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
                target_path="/learn",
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

    # Nếu chưa đủ min_minutes (VD: người mới chưa có thẻ ôn), bổ sung thêm từ dictation/vocab/fallback không trùng
    if total_min < float(min_minutes):
        extra_pools = [
            ("dictation", dictation_pool, "/learn?tab=dictation", "Chép chính tả"),
            ("exercise", fallback_exercises, "/learn", "Luyện tập thêm"),
            ("vocab", new_vocab_pool, "/review?tab=vocab", "Từ mới"),
        ]
        for kind, raw_pool, path, default_title in extra_pools:
            if total_min >= float(min_minutes):
                break
            extra_items = _dedup_shuffle(raw_pool, rng, seen, kind, 5)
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
                            target_path=path,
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
