"""Số liệu dashboard (Tuần 6A, C0.6 + C4) — hàm thuần.

- Mọi "độ chính xác", thành thạo và sao chỉ tính LẦN NỘP ĐẦU của mỗi bài với mỗi người (C0.6); làm lại vẫn lưu, dùng cho ôn tập.
- Sao tính lại từ lần làm đầu mỗi khi xem (không lưu số dư) → không lệch dữ liệu, làm lại không "cày" thêm sao.
- Ngày tính theo USER_TIMEZONE.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class AttemptRow:
    exercise_id: str
    document_id: str
    exercise_type: str
    is_correct: bool | None
    created_at: datetime
    graded: bool = True


def first_attempts(rows: list[AttemptRow]) -> list[AttemptRow]:
    """Lần nộp sớm nhất của mỗi bài (các lần sau bị bỏ khỏi thống kê)."""
    first: dict[str, AttemptRow] = {}
    for r in sorted(rows, key=lambda r: r.created_at):
        first.setdefault(r.exercise_id, r)
    return list(first.values())


def local_day(ts: datetime, tz: str) -> date:
    return ts.astimezone(ZoneInfo(tz)).date()


def streak(active_days: set[date], today: date) -> int:
    """Số ngày liên tiếp có ≥ 1 lần nộp, kết thúc hôm nay — hoặc hôm qua nếu hôm nay chưa học (chuỗi chưa đứt)."""
    day = today if today in active_days else today - timedelta(days=1)
    count = 0
    while day in active_days:
        count += 1
        day -= timedelta(days=1)
    return count


def stars(rows: list[AttemptRow], points: dict[str, int]) -> int:
    return sum(points.get(r.exercise_type, 1) for r in first_attempts(rows) if r.graded and r.is_correct)


def activity(rows: list[AttemptRow], now: datetime, tz: str, days: int = 14) -> list[dict]:
    today = local_day(now, tz)
    counts: dict[date, list[int]] = {today - timedelta(days=i): [0, 0] for i in range(days)}
    for r in rows:
        d = local_day(r.created_at, tz)
        if d in counts:
            counts[d][0] += 1
            counts[d][1] += int(bool(r.is_correct))
    return [{"date": d.isoformat(), "attempts": v[0], "correct": v[1]} for d, v in sorted(counts.items())]


def accuracy_by(rows: list[AttemptRow], key: str) -> dict[str, float]:
    agg: dict[str, list[int]] = {}
    for r in first_attempts(rows):
        if not r.graded or r.is_correct is None:
            continue
        a = agg.setdefault(getattr(r, key), [0, 0])
        a[0] += int(r.is_correct)
        a[1] += 1
    return {k: round(c / n, 4) for k, (c, n) in sorted(agg.items())}
