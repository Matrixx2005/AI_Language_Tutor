"""Tuần 15 (A6 + B4 — sau đăng ký): xuất log quyết định chọn bài ra CSV ĐÃ ẨN DANH và in bảng tóm tắt. 0 LLM, 0 mạng, CHỈ ĐỌC DB.

NHÃN: dữ liệu hệ thống, CHƯA PHẢI bằng chứng hiệu quả học. Không có nhóm đối chứng → không kết luận được gì về hiệu quả.

  python scripts/export_selection_log.py                 # DB TEST (mặc định, an toàn)
  python scripts/export_selection_log.py --db main       # DB chính (chỉ đọc)
  python scripts/export_selection_log.py --no-csv        # chỉ in tóm tắt

Ẩn danh: user_id → HMAC-SHA256(muối cục bộ, user_id), cắt 16 ký tự hex. Muối lấy từ biến môi trường SELECTION_LOG_SALT,
không có thì đọc/tạo data/private/selection_log_salt.txt (thư mục bị .gitignore). Muối KHÔNG BAO GIỜ được in ra.
CSV không có email, tuổi, câu trả lời hay văn bản người học. Ghi vào data/private/selection_log/.

Tuần 17 (A3): cột `superseded` = dòng bị một lần chọn mới hơn (cùng người, cùng nguồn) thay thế trước khi được làm
(thường do tải lại trang). "Tỉ lệ được làm" KHÔNG tính dòng bị thay thế mà chưa làm vào mẫu số.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import hmac
import os
import secrets
import statistics
import sys
from collections import defaultdict
from dataclasses import dataclass, fields
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

OUT_DIR = ROOT / "data" / "private" / "selection_log"
SALT_FILE = ROOT / "data" / "private" / "selection_log_salt.txt"
LABEL = "Dữ liệu hệ thống, CHƯA PHẢI bằng chứng hiệu quả học (không có nhóm đối chứng)."
HINT_WINDOW = timedelta(hours=24)


@dataclass(frozen=True)
class Row:
    """Một dòng CSV (đã ẩn danh)."""
    user_hash: str
    created_at: str
    source: str
    reason_code: str
    exercise_id: str
    document_id: str
    exercise_type: str
    level_code: str
    mastery_at_pick: float | None
    mastery_next_pick: float | None  # mastery lúc chọn KẾ TIẾP cùng người, cùng chủ đề (nếu có) — "sau"
    candidate_count: int
    answered: bool
    first_try_correct: bool | None  # chỉ khi bài nộp gắn kèm là lần nộp đầu (attempt_index = 1) và đã chấm
    elapsed_ms: int | None
    elapsed_capped: bool
    used_hint: bool | None  # có lần nộp lại (attempt_index ≥ 2) trong 24 giờ sau → đã thấy gợi ý
    superseded: bool = False  # Tuần 17: bị lần chọn mới hơn thay thế trước khi được làm
    lesson_id: str = ""  # Tuần 17: mã bài học (dòng gợi ý / DailyPlan)


def load_salt() -> bytes:
    env = os.environ.get("SELECTION_LOG_SALT", "")
    if env:
        return env.encode("utf-8")
    if not SALT_FILE.is_file():
        SALT_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(SALT_FILE, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(secrets.token_hex(32))
    return SALT_FILE.read_text(encoding="utf-8").strip().encode("utf-8")


def hash_user(user_id, salt: bytes) -> str:
    return hmac.new(salt, str(user_id).encode("utf-8"), hashlib.sha256).hexdigest()[:16]


def _rate(values: list[bool]) -> float | None:
    return round(sum(values) / len(values), 4) if values else None


def _mean(values: list[float]) -> float | None:
    return round(statistics.fmean(values), 4) if values else None


def counts_for_done_rate(r: Row) -> bool:
    """A3: dòng có vào mẫu số "tỉ lệ được làm" không. Bị thay thế mà chưa làm → không (là bản sao do tải lại);
    bị thay thế nhưng vẫn được gắn bài nộp (A2) → có."""
    return r.answered or not r.superseded


def summarize(rows: list[Row]) -> dict:
    """Hàm thuần: tóm tắt MÔ TẢ theo reason_code và theo exercise_type. Không suy diễn hiệu quả."""
    by_reason: dict[str, list[Row]] = defaultdict(list)
    by_type: dict[str, list[Row]] = defaultdict(list)
    for r in rows:
        by_reason[r.reason_code].append(r)
        by_type[r.exercise_type or "?"].append(r)
    reasons = {}
    for code, rs in sorted(by_reason.items()):
        answered = [r for r in rs if r.answered]
        reasons[code] = {
            "picks": len(rs),
            "superseded": sum(1 for r in rs if r.superseded),
            "answered_rate": _rate([r.answered for r in rs if counts_for_done_rate(r)]),
            "first_try_correct_rate": _rate([r.first_try_correct for r in answered if r.first_try_correct is not None]),
            "mastery_before_mean": _mean([r.mastery_at_pick for r in rs if r.mastery_at_pick is not None]),
            "mastery_after_mean": _mean([r.mastery_next_pick for r in rs if r.mastery_next_pick is not None]),
            "mastery_pairs": sum(1 for r in rs if r.mastery_at_pick is not None and r.mastery_next_pick is not None),
        }
    types = {}
    for t, rs in sorted(by_type.items()):
        elapsed = [r.elapsed_ms for r in rs if r.elapsed_ms is not None]
        types[t] = {
            "answered": sum(1 for r in rs if r.answered),
            "elapsed_median_ms": int(statistics.median(elapsed)) if elapsed else None,
            "elapsed_n": len(elapsed),
            "elapsed_capped": sum(1 for r in rs if r.elapsed_capped),
            "hint_use_rate": _rate([r.used_hint for r in rs if r.used_hint is not None]),
        }
    return {"label": LABEL, "events": len(rows), "users": len({r.user_hash for r in rows}),
            "superseded_share": _rate([r.superseded for r in rows]), "by_reason": reasons, "by_type": types}


def collect(db, salt: bytes) -> list[Row]:
    """Đọc DB (chỉ SELECT) và dựng các dòng ẩn danh."""
    from sqlalchemy import select

    from app.models import ExerciseAttempt, SelectionEvent

    events = list(db.scalars(select(SelectionEvent).order_by(SelectionEvent.user_id, SelectionEvent.created_at, SelectionEvent.event_id)))
    attempts = {a.attempt_id: a for a in db.scalars(select(ExerciseAttempt).where(
        ExerciseAttempt.attempt_id.in_([e.attempt_id for e in events if e.attempt_id is not None])))} if events else {}
    retries: dict[tuple, list[datetime]] = defaultdict(list)
    for uid, eid, at in db.execute(select(ExerciseAttempt.user_id, ExerciseAttempt.exercise_id, ExerciseAttempt.created_at)
                                   .where(ExerciseAttempt.attempt_index >= 2)):
        retries[(uid, eid)].append(at)
    rows = []
    for i, e in enumerate(events):
        nxt = next((f.mastery_at_pick for f in events[i + 1:] if f.user_id == e.user_id and f.document_id == e.document_id), None)
        a = attempts.get(e.attempt_id)
        first_ok = None
        if a is not None and a.grading_status == "graded" and (a.attempt_index or 1) == 1:
            first_ok = bool(a.is_correct)
        used_hint = None
        if e.answered_at is not None:
            used_hint = any(e.answered_at <= t <= e.answered_at + HINT_WINDOW for t in retries.get((e.user_id, e.exercise_id), []))
        rows.append(Row(
            user_hash=hash_user(e.user_id, salt), created_at=e.created_at.astimezone(timezone.utc).isoformat(), source=e.source,
            reason_code=e.reason_code, exercise_id=str(e.exercise_id or ""), document_id=e.document_id or "",
            exercise_type=e.exercise_type or "", level_code=e.level_code or "", mastery_at_pick=e.mastery_at_pick,
            mastery_next_pick=nxt, candidate_count=e.candidate_count, answered=e.answered_at is not None, first_try_correct=first_ok,
            elapsed_ms=a.elapsed_ms if a is not None else None, elapsed_capped=bool(a.elapsed_capped) if a is not None else False,
            used_hint=used_hint, superseded=e.superseded_at is not None, lesson_id=e.lesson_id or ""))
    return rows


def write_csv(rows: list[Row], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    names = [f.name for f in fields(Row)]
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=names, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({n: getattr(r, n) for n in names})


def print_summary(s: dict) -> None:
    print(f"NHÃN: {s['label']}")
    print(f"Sự kiện: {s['events']} | người học (đã băm): {s['users']}")
    print(f"% dòng bị thay thế (tải lại trang trước khi làm): {_pct(s['superseded_share'])}")
    print("\nTheo lý do chọn (reason_code):")
    print(f"  {'reason':<12} {'chọn':>5} {'thay thế':>8} {'được làm':>9} {'đúng lần đầu':>13} {'mastery trước':>14} {'mastery sau':>12} {'cặp':>4}")
    for code, v in s["by_reason"].items():
        print(f"  {code:<12} {v['picks']:>5} {v['superseded']:>8} {_fmt(v['answered_rate']):>9} {_fmt(v['first_try_correct_rate']):>13} "
              f"{_fmt(v['mastery_before_mean']):>14} {_fmt(v['mastery_after_mean']):>12} {v['mastery_pairs']:>4}")
    print("  Lưu ý: 'được làm' loại dòng bị thay thế, chỉ đúng cho nguồn exercises_next. Bảng này gộp theo lý do, không tách nguồn"
          " (review_due có ở cả exercises_next lẫn gợi ý) → với gợi ý/DailyPlan hãy đọc cột 'làm(tất cả)' của"
          " scripts/personalization_report.py (tách theo nguồn × lý do).")
    print("\nTheo dạng bài (exercise_type):")
    print(f"  {'type':<18} {'đã làm':>7} {'trung vị ms':>12} {'n':>4} {'bị cắt':>7} {'dùng gợi ý':>11}")
    for t, v in s["by_type"].items():
        med = "-" if v["elapsed_median_ms"] is None else str(v["elapsed_median_ms"])
        print(f"  {t:<18} {v['answered']:>7} {med:>12} {v['elapsed_n']:>4} {v['elapsed_capped']:>7} {_fmt(v['hint_use_rate']):>11}")
    print("\n'được làm' không tính dòng bị thay thế mà chưa làm vào mẫu số.")
    print("'mastery sau' = mastery lúc máy chọn bài KẾ TIẾP cùng chủ đề (đã tính quên); thiếu thì để '-'.")


def _pct(v: float | None) -> str:
    return "-" if v is None else f"{v * 100:.1f}%"


def _fmt(v: float | None) -> str:
    return "-" if v is None else f"{v:.3f}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", choices=("test", "main"), default="test", help="DB đọc (mặc định: test)")
    ap.add_argument("--no-csv", action="store_true", help="không ghi CSV, chỉ in tóm tắt")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows cp1252 không in được tiếng Việt

    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.core.config import get_settings

    url = get_settings().database_url(test=args.db == "test")
    print(f"DB: {url.database} (chỉ đọc)")
    engine = create_engine(url, connect_args={"connect_timeout": 5})
    try:
        with Session(engine) as db:
            rows = collect(db, load_salt())
            db.rollback()  # không ghi gì
    finally:
        engine.dispose()
    if not args.no_csv:
        path = OUT_DIR / f"selection_log_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.csv"
        write_csv(rows, path)
        print(f"CSV: {path.relative_to(ROOT)} ({len(rows)} dòng)")
    print_summary(summarize(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
