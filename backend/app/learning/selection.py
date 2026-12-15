"""Chọn bài tiếp theo v2 (Tuần 6A, C3) — hàm thuần, tất định theo seed, có LÝ DO.

Thứ tự ưu tiên:
  1. review_due   — bài đến hạn ôn (quá hạn lâu nhất trước)
  2. weak_topic   — chủ đề mastery thấp (< ngưỡng) hoặc có lỗi gần đây
  3. new_topic    — chủ đề chưa làm thuộc cấp hiện tại
  4. practice     — luyện thêm (mọi bài còn lại)
Trong mỗi nhóm: tránh 10 bài gần nhất và chủ đề của 2 bài gần nhất (nếu còn lựa chọn), xen kẽ dạng bài (khác dạng bài vừa làm),
rồi chọn theo seed. Bài chưa từng làm được ưu tiên trước bài đã làm; bài làm trong 24h chỉ quay lại khi không còn bài nào khác. (Hai luật "tránh" được thêm sau mô phỏng: thiếu chúng người học bị kẹt ở vài chủ đề.)
C0.5: khi prefer_rule_graded, chỉ chọn dạng chấm bằng quy tắc (nếu còn bài).
"""
from __future__ import annotations

import random
from dataclasses import dataclass

REASONS = {
    "review_due": "Bài này đến hạn ôn lại hôm nay — bạn từng làm sai.",
    "weak_topic": "Chủ đề này bạn chưa vững hoặc vừa mắc lỗi gần đây.",
    "new_topic": "Chủ đề mới ở trình độ hiện tại của bạn.",
    "practice": "Luyện thêm để giữ phong độ.",
}


@dataclass(frozen=True)
class Item:
    exercise_id: str
    document_id: str
    exercise_type: str
    level_code: str


def prefer_rule_graded(mode: str, used_today: int, daily_cap: int, threshold: float = 0.7) -> bool:
    """C0.5: 'true'/'false' cố định; 'auto' bật khi đã dùng > 70% hạn mức LLM ngày (cap = 0 nghĩa là không giới hạn)."""
    if mode == "true":
        return True
    if mode == "false" or not daily_cap:
        return False
    return used_today > threshold * daily_cap


def choose(candidates: list[Item], *, due_review_ids: list[str], mastery: dict[str, float], recent_error_docs: set[str],
           attempted_docs: set[str], current_level: str, recent_exercise_ids: list[str], last_type: str | None,
           weak_threshold: float, rule_graded_types: tuple[str, ...], prefer_rule: bool, seed: int,
           topic: str | None = None, exercise_type: str | None = None, recent_docs: list[str] | tuple = (),
           done_ids: set[str] | frozenset[str] = frozenset(), done_24h_ids: set[str] | frozenset[str] = frozenset()) -> tuple[Item, str] | None:
    """`done_ids`: mọi bài đã từng làm; `done_24h_ids`: bài làm trong 24h qua. Bỏ trống cả hai thì chỉ tránh 10 lượt gần nhất."""
    pool = [c for c in candidates if (topic is None or c.document_id == topic) and (exercise_type is None or c.exercise_type == exercise_type)]
    if prefer_rule:
        rule_pool = [c for c in pool if c.exercise_type in rule_graded_types]
        pool = rule_pool or pool
    if not pool:
        return None
    by_id = {c.exercise_id: c for c in pool}
    recent = set(recent_exercise_ids[:10])

    due = [by_id[i] for i in due_review_ids if i in by_id]  # đã sắp theo quá hạn lâu nhất
    if due:
        return due[0], "review_due"

    def weak(c: Item) -> bool:
        return c.document_id in recent_error_docs or (c.document_id in mastery and mastery[c.document_id] < weak_threshold)

    groups = [
        ("weak_topic", [c for c in pool if weak(c)]),
        ("new_topic", [c for c in pool if c.document_id not in attempted_docs and c.level_code == current_level]),
        ("practice", pool),
    ]
    rng = random.Random(seed)
    for reason, group in groups:
        not_recent = [c for c in group if c.exercise_id not in recent]
        fresh = [c for c in not_recent if c.exercise_id not in done_24h_ids]
        if not fresh and reason != "practice":
            continue
        group = [c for c in fresh if c.exercise_id not in done_ids] or fresh or not_recent or group
        other_topics = [c for c in group if c.document_id not in set(recent_docs[:2])]
        group = other_topics or group
        varied = [c for c in group if c.exercise_type != last_type] or group
        if reason == "weak_topic":  # chủ đề yếu nhất trước
            lowest = min(mastery.get(c.document_id, 0.0) for c in varied)
            varied = [c for c in varied if mastery.get(c.document_id, 0.0) == lowest] or varied
        return rng.choice(sorted(varied, key=lambda c: c.exercise_id)), reason
    return None
