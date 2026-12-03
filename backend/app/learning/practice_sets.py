"""Tuần 12 (Mục 6, sau đăng ký): Tạo bộ luyện tập 5 câu tập trung theo lỗi/chủ điểm, 0 LLM.

Nguyên tắc:
- 2 câu dễ (ưu tiên cùng dạng vừa sai hoặc dạng trắc nghiệm/ghép cặp chấm quy tắc)
- 2 câu vừa (dạng khác để đa dạng)
- 1 câu thử thách (viết/sửa câu/sắp xếp)
- KHÔNG lặp lại bài người học đã làm trong 24 giờ gần nhất.
- Khi kho có ít hơn `size` câu hợp lệ → thu ngắn thật và trả `notice_vi` trung thực, KHÔNG bịa/lặp.
"""
from __future__ import annotations

import hashlib
from collections.abc import Collection, Sequence
from dataclasses import dataclass

from app.exercises.kids_types import arrange_diverse_session

EASY_TYPES = frozenset({"mcq", "true_false", "match_pairs", "listen_choose", "word_order_kids"})
CHALLENGE_TYPES = frozenset({"translate_vi_en", "error_correction", "fix_the_sentence", "reorder", "cloze"})


@dataclass(frozen=True)
class PracticeCandidate:
    exercise_id: str
    document_id: str
    exercise_type: str
    error_type: str
    level_code: str = "A1"
    source_key: str | None = None


@dataclass(frozen=True)
class PracticeSetResult:
    items: tuple[PracticeCandidate, ...]
    requested_size: int
    notice_vi: str | None


def _stable_rank(seed: int, exercise_id: str) -> str:
    return hashlib.sha256(f"{seed}:{exercise_id}".encode("utf-8")).hexdigest()


def build_practice_set(
    candidates: Sequence[PracticeCandidate],
    *,
    target_error_type: str | None = None,
    target_lesson_id: str | None = None,
    missed_exercise_type: str | None = None,
    recent_24h_ids: Collection[str] = (),
    recent_24h_source_keys: Collection[str] = (),
    size: int = 5,
    seed: int = 0,
) -> PracticeSetResult:
    """Tạo bộ luyện tập tất định (0 LLM), không lặp bài hoặc cặp cùng nguồn câu trong 24h."""
    target_size = max(1, min(int(size), 10))
    recent = set(recent_24h_ids)
    recent_sources = {str(k) for k in recent_24h_source_keys if k}

    pool: list[PracticeCandidate] = []
    seen_ids: set[str] = set()
    for c in candidates:
        if c.exercise_id in seen_ids or c.exercise_id in recent:
            continue
        if c.source_key and c.source_key in recent_sources:
            continue
        if target_error_type and c.error_type != target_error_type:
            continue
        if target_lesson_id and c.document_id != target_lesson_id:
            continue
        seen_ids.add(c.exercise_id)
        pool.append(c)

    pool.sort(key=lambda c: _stable_rank(seed, c.exercise_id))

    chosen: list[PracticeCandidate] = []
    used_ids: set[str] = set()
    used_sources: set[str] = set(recent_sources)

    def _pick(predicate, count: int) -> None:
        for c in pool:
            if len(chosen) >= target_size or count <= 0:
                break
            if c.exercise_id in used_ids:
                continue
            if c.source_key and c.source_key in used_sources:
                continue
            if predicate(c):
                chosen.append(c)
                used_ids.add(c.exercise_id)
                if c.source_key:
                    used_sources.add(c.source_key)
                count -= 1

    # 1) 2 câu dễ: ưu tiên cùng dạng vừa sai, sau đó dạng dễ chấm quy tắc
    easy_need = min(2, target_size)
    if missed_exercise_type:
        _pick(lambda c: c.exercise_type == missed_exercise_type, easy_need)
    remaining_easy = easy_need - len(chosen)
    if remaining_easy > 0:
        _pick(lambda c: c.exercise_type in EASY_TYPES, remaining_easy)
    easy_types = {c.exercise_type for c in chosen}

    # 2) 2 câu vừa: ưu tiên dạng khác với các câu dễ đã chọn
    medium_need = min(2, max(0, target_size - len(chosen)))
    if medium_need > 0:
        _pick(lambda c: c.exercise_type not in easy_types, medium_need)

    # 3) 1 câu thử thách: ưu tiên nhóm challenge chưa dùng
    challenge_need = max(0, target_size - len(chosen))
    if challenge_need > 0:
        _pick(lambda c: c.exercise_type in CHALLENGE_TYPES, 1)

    # 4) Bù phần còn thiếu từ pool hợp lệ (không bao giờ lặp id hay lấy bài trong 24h)
    still_need = max(0, target_size - len(chosen))
    if still_need > 0:
        _pick(lambda _c: True, still_need)

    # Sắp xếp để tránh 2 dạng giống nhau liền kề và chống trùng source_key trong cùng phiên
    arranged_dicts = arrange_diverse_session(
        [{"exercise_type": c.exercise_type, "source_key": c.source_key, "_item": c} for c in chosen],
        size=len(chosen),
        recent_source_keys=recent_sources,
    )
    arranged = [d["_item"] for d in arranged_dicts]

    notice_vi: str | None = None
    if len(arranged) == 0:
        notice_vi = "Mình chưa có thêm câu mới cho phần này trong 24 giờ qua."
    elif len(arranged) < target_size:
        notice_vi = f"Mình mới có {len(arranged)} câu cho phần này."

    return PracticeSetResult(
        items=tuple(arranged),
        requested_size=target_size,
        notice_vi=notice_vi,
    )
