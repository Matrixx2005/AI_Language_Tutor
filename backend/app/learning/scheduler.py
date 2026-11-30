"""Ôn tập ngắt quãng kiểu Leitner (Tuần 6A, C2) — hàm thuần, lịch theo múi giờ địa phương (USER_TIMEZONE).

- Làm SAI (bài chưa có trong lịch) → hộp 1, đến hạn sau intervals[0] ngày.
- Ôn ĐÚNG → lên hộp kế tiếp (khoảng cách intervals[hộp−1]); đúng ở hộp cao nhất → hoàn tất (due_at = None).
- Ôn SAI → về hộp 1, lapses + 1.
- Hạn là ĐẦU NGÀY địa phương (00:00) của ngày đến hạn → "đến hạn hôm nay" khi due_at < nửa đêm của ngày mai địa phương.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Schedule:
    box: int
    due_at: datetime | None  # None = hoàn tất
    lapses: int
    last_result: str


def local_midnight_after(now: datetime, days: int, tz: str) -> datetime:
    zone = ZoneInfo(tz)
    local_date = now.astimezone(zone).date() + timedelta(days=days)
    return datetime.combine(local_date, time(0, 0), tzinfo=zone).astimezone(ZoneInfo("UTC"))


def start_review(now: datetime, tz: str, intervals: tuple[int, ...]) -> Schedule:
    return Schedule(box=1, due_at=local_midnight_after(now, intervals[0], tz), lapses=0, last_result="incorrect")


def after_review(box: int, lapses: int, correct: bool, now: datetime, tz: str, intervals: tuple[int, ...]) -> Schedule:
    if not correct:
        return Schedule(box=1, due_at=local_midnight_after(now, intervals[0], tz), lapses=lapses + 1, last_result="incorrect")
    if box >= len(intervals):
        return Schedule(box=len(intervals), due_at=None, lapses=lapses, last_result="correct")
    new_box = box + 1
    return Schedule(box=new_box, due_at=local_midnight_after(now, intervals[new_box - 1], tz), lapses=lapses, last_result="correct")


def is_due_today(due_at: datetime | None, now: datetime, tz: str) -> bool:
    return due_at is not None and due_at < local_midnight_after(now, 1, tz)


def is_due_tomorrow(due_at: datetime | None, now: datetime, tz: str) -> bool:
    return due_at is not None and local_midnight_after(now, 1, tz) <= due_at < local_midnight_after(now, 2, tz)
