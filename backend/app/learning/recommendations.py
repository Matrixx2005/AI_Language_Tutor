"""Tuần 12 (Mục 2 — sau đăng ký): Đồ thị tiên quyết 33 bài học & hàm thuần recommend_lessons (0 LLM, tất định)."""
from __future__ import annotations

import json
import random
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.core.config import PROJECT_ROOT

LESSON_GRAPH_PATH = PROJECT_ROOT / "data" / "processed" / "lesson_graph_v1.json"
LEVEL_RANK = {"A1": 1, "A2": 2, "B1": 3}
PREREQ_PASS_MASTERY = 0.60
WEAK_MASTERY = 0.60
MASTERED_THRESHOLD = 0.75

VALID_REASON_CODES = frozenset({"review_due", "fix_weak", "next_in_path", "unlock_new", "challenge"})


@dataclass(frozen=True)
class LessonNode:
    lesson_id: str
    level: str
    order: int
    estimated_minutes: int
    prerequisites: tuple[str, ...]


@dataclass(frozen=True)
class LearnerRecommendationState:
    current_level: str
    mastery: dict[str, float]
    due_review_lessons: tuple[str, ...] = ()
    recent_lesson_ids: tuple[str, ...] = ()
    challenges_today: int = 0


@dataclass(frozen=True)
class LessonRecommendation:
    lesson_id: str
    level: str
    reason_code: str
    reason_vi: str
    estimated_minutes: int

    def to_dict(self) -> dict:
        return {
            "lesson_id": self.lesson_id,
            "level": self.level,
            "reason_code": self.reason_code,
            "reason_vi": self.reason_vi,
            "estimated_minutes": self.estimated_minutes,
        }


@lru_cache(maxsize=2)
def load_lesson_graph(path: Path = LESSON_GRAPH_PATH) -> tuple[LessonNode, ...]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    nodes = [
        LessonNode(
            lesson_id=str(n["lesson_id"]),
            level=str(n["level"]),
            order=int(n["order"]),
            estimated_minutes=int(n.get("estimated_minutes", 5)),
            prerequisites=tuple(str(p) for p in n.get("prerequisites", [])),
        )
        for n in raw.get("nodes", [])
    ]
    return tuple(sorted(nodes, key=lambda x: x.order))


def validate_lesson_graph(nodes: tuple[LessonNode, ...] | list[LessonNode], valid_lesson_ids: set[str] | None = None) -> list[str]:
    """Kiểm tra đồ thị: id tồn tại, không vòng lặp, cấp thấp không phụ thuộc cấp cao (A1 không phụ thuộc A2/B1)."""
    errors: list[str] = []
    by_id: dict[str, LessonNode] = {}
    for n in nodes:
        if n.lesson_id in by_id:
            errors.append(f"duplicate_lesson_id:{n.lesson_id}")
        by_id[n.lesson_id] = n
        if n.level not in LEVEL_RANK:
            errors.append(f"invalid_level:{n.lesson_id}:{n.level}")
        if valid_lesson_ids is not None and n.lesson_id not in valid_lesson_ids:
            errors.append(f"unknown_lesson_id:{n.lesson_id}")

    for n in nodes:
        for p in n.prerequisites:
            if p not in by_id:
                errors.append(f"missing_prerequisite:{n.lesson_id}->{p}")
                continue
            if LEVEL_RANK.get(by_id[p].level, 0) > LEVEL_RANK.get(n.level, 0):
                errors.append(f"level_inversion:{n.lesson_id}({n.level})->{p}({by_id[p].level})")

    # Kiểm vòng lặp (3-color DFS)
    color: dict[str, int] = {}

    def dfs(nid: str) -> None:
        color[nid] = 1
        for p in by_id[nid].prerequisites:
            if p not in by_id:
                continue
            st = color.get(p, 0)
            if st == 1:
                errors.append(f"cycle_detected:{nid}->{p}")
            elif st == 0:
                dfs(p)
        color[nid] = 2

    for nid in by_id:
        if color.get(nid, 0) == 0:
            dfs(nid)

    return errors


def is_lesson_unlocked(
    node: LessonNode,
    mastery: dict[str, float],
    by_id: dict[str, LessonNode],
    current_level: str,
) -> bool:
    """Bài mở khóa khi mọi tiên quyết đạt >= 0.60, hoặc tiên quyết thuộc cấp thấp hơn trình độ hiện tại (từ placement)."""
    user_rank = LEVEL_RANK.get(current_level, 1)
    for prereq_id in node.prerequisites:
        pnode = by_id.get(prereq_id)
        if pnode is None:
            continue
        if LEVEL_RANK.get(pnode.level, 1) < user_rank:
            continue
        if mastery.get(prereq_id, 0.0) < PREREQ_PASS_MASTERY:
            return False
    return True


def lesson_status_map(
    nodes: tuple[LessonNode, ...],
    mastery: dict[str, float],
    current_level: str,
) -> dict[str, str]:
    """Trạng thái từng bài trên Đường xếp khối: mastered | unlocked | locked."""
    by_id = {n.lesson_id: n for n in nodes}
    out: dict[str, str] = {}
    for n in nodes:
        m = mastery.get(n.lesson_id, 0.0)
        if m >= MASTERED_THRESHOLD:
            out[n.lesson_id] = "mastered"
        elif is_lesson_unlocked(n, mastery, by_id, current_level):
            out[n.lesson_id] = "unlocked"
        else:
            out[n.lesson_id] = "locked"
    return out


def recommend_lessons(
    user_state: LearnerRecommendationState,
    graph: tuple[LessonNode, ...] | list[LessonNode],
    *,
    seed: int = 0,
    max_items: int = 3,
) -> list[LessonRecommendation]:
    """Hàm thuần chọn tối đa 3 gợi ý bài học theo thứ tự ưu tiên, tất định theo seed.

    Ưu tiên: review_due -> fix_weak (tiên quyết đã đạt) -> next_in_path -> unlock_new -> challenge (<=1/ngày).
    Bất biến: không gợi ý bài khóa, tránh lặp bài vừa làm (trừ khi không còn lựa chọn nào khác), reason_vi <= 90 ký tự.
    """
    nodes = tuple(sorted(graph, key=lambda x: x.order))
    by_id = {n.lesson_id: n for n in nodes}
    rng = random.Random(seed)
    recent = set(user_state.recent_lesson_ids)
    user_rank = LEVEL_RANK.get(user_state.current_level, 1)

    unlocked = [n for n in nodes if is_lesson_unlocked(n, user_state.mastery, by_id, user_state.current_level)]
    if not unlocked:
        return []

    picked: list[LessonRecommendation] = []
    used: set[str] = set()
    challenges_added = 0

    def try_add(node: LessonNode, code: str, reason_vi: str, *, allow_recent: bool = False) -> bool:
        nonlocal challenges_added
        if len(picked) >= max_items:
            return False
        if node.lesson_id in used:
            return False
        if not allow_recent and node.lesson_id in recent:
            return False
        if code == "challenge" and (user_state.challenges_today + challenges_added) >= 1:
            return False
        used.add(node.lesson_id)
        if code == "challenge":
            challenges_added += 1
        picked.append(
            LessonRecommendation(
                lesson_id=node.lesson_id,
                level=node.level,
                reason_code=code,
                reason_vi=reason_vi[:90],
                estimated_minutes=node.estimated_minutes,
            )
        )
        return True

    # 1) Đến hạn ôn (review_due)
    for lid in user_state.due_review_lessons:
        node = by_id.get(lid)
        if node and node in unlocked:
            try_add(node, "review_due", "Đến lịch ôn lại để nhớ lâu hơn nhé!")

    # 2) Chủ đề yếu (0 < mastery < 0.60) mà tiên quyết đã đạt
    weak_nodes = [
        n for n in unlocked
        if 0.0 < user_state.mastery.get(n.lesson_id, 0.0) < WEAK_MASTERY
    ]
    weak_nodes.sort(key=lambda n: (user_state.mastery.get(n.lesson_id, 0.0), n.order))
    for n in weak_nodes:
        try_add(n, "fix_weak", "Chủ điểm này còn hơi khó, mình luyện thêm chút nhé!")

    # 3) Bài kế tiếp trên lộ trình ở đúng trình độ hiện tại (hoặc bài đầu của cấp từ placement)
    same_level = [
        n for n in unlocked
        if LEVEL_RANK.get(n.level, 1) == user_rank and user_state.mastery.get(n.lesson_id, 0.0) < MASTERED_THRESHOLD
    ]
    for n in same_level:
        if try_add(n, "next_in_path", "Bài tiếp theo trên đường xếp khối của bạn!"):
            break

    # 4) Bài mới đã mở khóa (cùng cấp hoặc thấp hơn)
    new_unlocked = [
        n for n in unlocked
        if user_state.mastery.get(n.lesson_id, 0.0) == 0.0 and LEVEL_RANK.get(n.level, 1) <= user_rank
    ]
    rng.shuffle(new_unlocked)
    for n in new_unlocked:
        try_add(n, "unlock_new", "Khám phá thêm một khối kiến thức mới nhé!")

    # 5) Tối đa 1 bài thử thách/ngày (cấp cao hơn đã mở khóa hoặc bài đã học để củng cố)
    if len(picked) < max_items and (user_state.challenges_today + challenges_added) < 1:
        higher = [n for n in unlocked if LEVEL_RANK.get(n.level, 1) > user_rank and n.lesson_id not in used]
        if higher:
            try_add(higher[0], "challenge", "Thử thách nhẹ vượt cấp hôm nay nhé!")

    # Fallback: nếu mọi bài chưa gần đây đều đã hết, cho phép gợi ý lại bài mở khóa để luôn có >= 1 gợi ý
    if not picked:
        for n in unlocked:
            if try_add(n, "next_in_path", "Ôn nhẹ một bài để giữ nhịp học hôm nay nhé!", allow_recent=True):
                break

    return picked
