"""Tuần 12 (Mục 5 — sau đăng ký): Gợi ý sửa lỗi 2 cấp, luồng thử lại (tối đa 2 lần) và hàng ôn lỗi ngắn."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path

import yaml

from app.core.config import PROJECT_ROOT

ERROR_HINTS_PATH = PROJECT_ROOT / "languages" / "en_week12_ext.yaml"
FORBIDDEN_WORDS = ("sai rồi", "ngu", "tệ", "dốt", "kém cỏi")
MAX_RETRIES = 2  # Thử lần 1 (gợi ý cấp 1) -> thử lại 1 (lần 2, gợi ý cấp 2) -> thử lại 2 (lần 3, chốt đáp án)
ERROR_REVIEW_DAILY_CAP = 10
# Khoảng ôn ngắn hơn cho câu sai: 10 phút trong phiên -> 1 ngày -> 3 ngày -> 7 ngày
ERROR_LEITNER_DELTAS = (
    timedelta(minutes=10),
    timedelta(days=1),
    timedelta(days=3),
    timedelta(days=7),
)


@dataclass(frozen=True)
class ErrorHintEntry:
    error_type: str
    hint_l1_vi: str
    hint_l2_vi: str
    explain_vi: str


@dataclass(frozen=True)
class RetryDecision:
    attempt_index: int
    is_correct: bool
    is_final: bool
    can_retry: bool
    reveal_solution: bool
    record_mastery: bool
    record_error_event: bool
    hint_level: int
    hint_vi: str
    explain_vi: str


@lru_cache(maxsize=2)
def load_error_hints(path: Path = ERROR_HINTS_PATH) -> dict[str, ErrorHintEntry]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    raw_map = raw.get("error_hints") or {}
    out: dict[str, ErrorHintEntry] = {}
    for code, entry in raw_map.items():
        if isinstance(entry, dict):
            out[str(code)] = ErrorHintEntry(
                error_type=str(code),
                hint_l1_vi=str(entry.get("hint_l1_vi", "")).strip(),
                hint_l2_vi=str(entry.get("hint_l2_vi", "")).strip(),
                explain_vi=str(entry.get("explain_vi", "")).strip(),
            )
    return out


def get_error_hint(error_type: str) -> ErrorHintEntry:
    hints = load_error_hints()
    return hints.get(error_type) or hints["other"]


def evaluate_retry_step(attempt_index: int, is_correct: bool, error_type: str = "other") -> RetryDecision:
    """Hàm thuần quyết định luồng thử lại (tối đa MAX_RETRIES=2 lần thử lại = tối đa 3 lần nộp).

    - Lần 1 sai: chưa lộ đáp án, gợi ý cấp 1, chưa cập nhật mastery, chưa ghi ErrorEvent.
    - Lần 2 sai: chưa lộ đáp án, gợi ý cấp 2, chưa cập nhật mastery, chưa ghi ErrorEvent.
    - Lần 3 sai (hoặc bất kỳ lần nào đúng): chốt cuối, lộ đáp án, cập nhật mastery; chỉ ghi ErrorEvent 1 lần nếu cuối cùng vẫn sai.
    """
    idx = max(1, min(attempt_index, MAX_RETRIES + 1))
    entry = get_error_hint(error_type)

    if is_correct:
        return RetryDecision(
            attempt_index=idx,
            is_correct=True,
            is_final=True,
            can_retry=False,
            reveal_solution=True,
            record_mastery=True,
            record_error_event=False,
            hint_level=0,
            hint_vi="",
            explain_vi="",
        )

    if idx <= MAX_RETRIES:
        return RetryDecision(
            attempt_index=idx,
            is_correct=False,
            is_final=False,
            can_retry=True,
            reveal_solution=False,
            record_mastery=False,
            record_error_event=False,
            hint_level=idx,
            hint_vi=entry.hint_l1_vi if idx == 1 else entry.hint_l2_vi,
            explain_vi="",
        )

    return RetryDecision(
        attempt_index=idx,
        is_correct=False,
        is_final=True,
        can_retry=False,
        reveal_solution=True,
        record_mastery=True,
        record_error_event=True,
        hint_level=2,
        hint_vi=entry.hint_l2_vi,
        explain_vi=entry.explain_vi,
    )


def next_error_review_due(
    box: int,
    now: datetime,
    *,
    error_cards_created_today: int,
    daily_cap: int = ERROR_REVIEW_DAILY_CAP,
) -> datetime | None:
    """Tính hạn ôn ngắn cho thẻ lỗi (10 phút -> 1 -> 3 -> 7 ngày), tối đa 10 thẻ lỗi mới/ngày."""
    if box == 0 and error_cards_created_today >= daily_cap:
        return None
    clamped = max(0, min(box, len(ERROR_LEITNER_DELTAS) - 1))
    return now + ERROR_LEITNER_DELTAS[clamped]
