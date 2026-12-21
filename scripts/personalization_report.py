"""Tuần 17 (Phần C — sau đăng ký): báo cáo MÔ TẢ log cá nhân hóa. CHỈ ĐỌC (giao dịch READ ONLY), 0 LLM, 0 mạng.

  python scripts/personalization_report.py               # DB TEST (mặc định, an toàn)
  python scripts/personalization_report.py --db main     # DB chính (chỉ đọc)

In ra (không ghi file):
  C1. Theo nguồn × lý do chọn: số dòng, số dòng bị thay thế, tỉ lệ được làm (bỏ dòng bị thay thế chưa làm khỏi mẫu số),
      tỉ lệ đúng lần đầu, trung vị thời gian làm (ms), tỉ lệ dùng gợi ý, số người khác nhau.
  C2. Mastery trước/sau ở các (người, chủ đề) đã làm ≥ 3 lần, và phân bố độ chắc chắn (confidence = n/(n+k)).
Nhóm có dưới 5 người khác nhau: in "quá ít, không đọc" thay cho số.

Ẩn danh: KHÔNG in user_id, email, tuổi, mã bài nộp hay văn bản người học. Người học chỉ được đếm qua một khóa băm với
muối ngẫu nhiên TẠO MỚI MỖI LẦN CHẠY (không lưu, không in) → không nối được giữa hai lần chạy.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import secrets
import statistics
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

MIN_USERS = 5
MIN_TOPIC_ATTEMPTS = 3
HINT_WINDOW = timedelta(hours=24)
TOO_FEW = "quá ít, không đọc"
LABEL = "Dữ liệu hệ thống, chưa phải bằng chứng hiệu quả học. Chưa dùng để chỉnh tham số."
CONF_BUCKETS = ((0.0, 0.5, "< 0,50"), (0.5, 0.75, "0,50–0,75"), (0.75, 1.01, "≥ 0,75"))


@dataclass(frozen=True)
class EventRow:
    """Một dòng selection_events đã ẩn danh (chỉ dùng trong bộ nhớ)."""
    user_key: str
    source: str
    reason_code: str
    superseded: bool
    answered: bool
    first_try_correct: bool | None
    elapsed_ms: int | None
    used_hint: bool | None


@dataclass(frozen=True)
class MasteryPair:
    user_key: str
    before: float  # mastery_at_pick ở lần chọn ĐẦU TIÊN có mastery của chủ đề đó
    after: float   # mastery hiện tại trong topic_mastery (chưa tính quên)


def user_key(user_id, salt: bytes) -> str:
    return hmac.new(salt, str(user_id).encode("utf-8"), hashlib.sha256).hexdigest()[:16]


def _rate(values: list[bool]) -> float | None:
    return round(sum(values) / len(values), 4) if values else None


def counts_for_done_rate(r: EventRow) -> bool:
    """Dòng bị thay thế mà chưa làm là bản sao do tải lại trang → không vào mẫu số. CHỈ đúng với nguồn `exercises_next`;
    nguồn daily_plan/recommendation xem `done_rate_all` (xem summarize_groups)."""
    return r.answered or not r.superseded


def summarize_groups(rows: list[EventRow], min_users: int = MIN_USERS) -> dict[tuple[str, str], dict]:
    """C1 — hàm thuần. Nhóm < min_users người khác nhau → chỉ còn số người và cờ masked, không có tỉ lệ nào."""
    groups: dict[tuple[str, str], list[EventRow]] = defaultdict(list)
    for r in rows:
        groups[(r.source, r.reason_code)].append(r)
    out = {}
    for key, rs in sorted(groups.items()):
        users = len({r.user_key for r in rs})
        if users < min_users:
            out[key] = {"users": users, "masked": True}
            continue
        answered = [r for r in rs if r.answered]
        elapsed = [r.elapsed_ms for r in answered if r.elapsed_ms is not None]
        out[key] = {
            "users": users, "masked": False, "rows": len(rs), "superseded": sum(1 for r in rs if r.superseded),
            "done_rate": _rate([r.answered for r in rs if counts_for_done_rate(r)]),
            # Mẫu số ĐỦ (kể cả dòng bị thay thế chưa làm). Với nguồn daily_plan/recommendation đây là số phải đọc: bộ gợi ý
            # chỉ đổi sau khi người học làm việc khác, nên loại dòng bị thay thế sẽ loại đúng những gợi ý bị phớt lờ (thiên lệch lên).
            "done_rate_all": _rate([r.answered for r in rs]),
            "first_try_correct_rate": _rate([r.first_try_correct for r in answered if r.first_try_correct is not None]),
            "elapsed_median_ms": int(statistics.median(elapsed)) if elapsed else None,
            "hint_rate": _rate([r.used_hint for r in answered if r.used_hint is not None]),
        }
    return out


def mastery_change(pairs: list[MasteryPair], min_users: int = MIN_USERS) -> dict:
    """C2 — hàm thuần: trung bình trước/sau và trung vị thay đổi. < min_users người → masked."""
    users = len({p.user_key for p in pairs})
    if users < min_users:
        return {"users": users, "pairs": len(pairs), "masked": True}
    diffs = [p.after - p.before for p in pairs]
    return {"users": users, "pairs": len(pairs), "masked": False,
            "before_mean": round(statistics.fmean(p.before for p in pairs), 4),
            "after_mean": round(statistics.fmean(p.after for p in pairs), 4),
            "change_median": round(statistics.median(diffs), 4)}


def confidence_buckets(rows: list[tuple[str, int]], k: float, min_users: int = MIN_USERS) -> dict:
    """C2 — hàm thuần: phân bố confidence = n/(n+k) trên các (người, chủ đề). rows = [(user_key, attempts)]."""
    users = len({u for u, _ in rows})
    if users < min_users:
        return {"users": users, "topics": len(rows), "masked": True}
    counts = {label: 0 for _, _, label in CONF_BUCKETS}
    for _, n in rows:
        c = n / (n + k)
        for lo, hi, label in CONF_BUCKETS:
            if lo <= c < hi:
                counts[label] += 1
                break
    return {"users": users, "topics": len(rows), "masked": False, "k": k, "buckets": counts}


def collect(db, salt: bytes) -> tuple[list[EventRow], list[MasteryPair], list[tuple[str, int]]]:
    """Chỉ SELECT. Trả dữ liệu đã ẩn danh; user_id không rời hàm này."""
    from sqlalchemy import select

    from app.models import ExerciseAttempt, SelectionEvent, TopicMastery

    events = list(db.scalars(select(SelectionEvent).order_by(SelectionEvent.created_at, SelectionEvent.event_id)))
    attempt_ids = [e.attempt_id for e in events if e.attempt_id is not None]
    attempts = {a.attempt_id: a for a in db.scalars(select(ExerciseAttempt).where(ExerciseAttempt.attempt_id.in_(attempt_ids)))} \
        if attempt_ids else {}
    retries: dict[tuple, list] = defaultdict(list)
    for uid, eid, at in db.execute(select(ExerciseAttempt.user_id, ExerciseAttempt.exercise_id, ExerciseAttempt.created_at)
                                   .where(ExerciseAttempt.attempt_index >= 2)):
        retries[(uid, eid)].append(at)
    rows = []
    for e in events:
        a = attempts.get(e.attempt_id)
        first_ok = bool(a.is_correct) if a is not None and a.grading_status == "graded" and (a.attempt_index or 1) == 1 else None
        hint = None
        if a is not None and e.answered_at is not None:
            hint = any(e.answered_at <= t <= e.answered_at + HINT_WINDOW for t in retries.get((e.user_id, a.exercise_id), []))
        rows.append(EventRow(user_key=user_key(e.user_id, salt), source=e.source, reason_code=e.reason_code,
                             superseded=e.superseded_at is not None, answered=e.answered_at is not None, first_try_correct=first_ok,
                             elapsed_ms=a.elapsed_ms if a is not None and e.source == "exercises_next" else None, used_hint=hint))

    first_pick: dict[tuple, float] = {}
    for e in events:
        topic = e.document_id or e.lesson_id
        if topic and e.mastery_at_pick is not None:
            first_pick.setdefault((e.user_id, topic), float(e.mastery_at_pick))
    pairs, conf = [], []
    for tm in db.scalars(select(TopicMastery)):
        conf.append((user_key(tm.user_id, salt), int(tm.attempts or 0)))
        if int(tm.attempts or 0) >= MIN_TOPIC_ATTEMPTS and (tm.user_id, tm.document_id) in first_pick:
            pairs.append(MasteryPair(user_key(tm.user_id, salt), first_pick[(tm.user_id, tm.document_id)], float(tm.mastery)))
    return rows, pairs, conf


def _f(v, pct: bool = True) -> str:
    if v is None:
        return "-"
    return f"{v * 100:.1f}%" if pct else str(v)


def render(groups: dict, mastery: dict, conf: dict) -> str:
    """Văn bản báo cáo. Chỉ số đếm/tỉ lệ; không có mã người dùng."""
    lines = [f"NHÃN: {LABEL}", "", "C1. Theo nguồn × lý do chọn (nhóm < 5 người: không in số):"]
    lines.append(f"  {'nguồn':<15} {'lý do':<14} {'người':>5} {'dòng':>5} {'thay thế':>8} {'được làm':>9} {'làm(tất cả)':>11} {'đúng lần đầu':>12} "
                 f"{'trung vị ms':>11} {'gợi ý':>7}")
    if not groups:
        lines.append("  (chưa có dữ liệu)")
    for (src, reason), g in groups.items():
        if g["masked"]:
            lines.append(f"  {src:<15} {reason:<14} {g['users']:>5}  {TOO_FEW}")
            continue
        lines.append(f"  {src:<15} {reason:<14} {g['users']:>5} {g['rows']:>5} {g['superseded']:>8} {_f(g['done_rate']):>9} "
                     f"{_f(g['done_rate_all']):>11} {_f(g['first_try_correct_rate']):>12} {_f(g['elapsed_median_ms'], pct=False):>11} {_f(g['hint_rate']):>7}")
    lines.append("  'được làm' loại dòng bị thay thế (đúng cho exercises_next: tải lại trang). Với daily_plan/recommendation hãy đọc 'làm(tất cả)':")
    lines.append("  gợi ý bị phớt lờ rồi bị thay thế vẫn tính là chưa làm.")
    lines += ["", f"C2. Mastery trước/sau (người + chủ đề đã làm ≥ {MIN_TOPIC_ATTEMPTS} lần):"]
    if mastery["masked"]:
        lines.append(f"  {mastery['users']} người, {mastery['pairs']} cặp — {TOO_FEW}")
    else:
        lines.append(f"  {mastery['users']} người, {mastery['pairs']} cặp | trước TB {mastery['before_mean']:.3f} | "
                     f"sau TB {mastery['after_mean']:.3f} | trung vị thay đổi {mastery['change_median']:+.3f}")
    lines.append("  'trước' = mastery lúc máy chọn bài lần đầu cho chủ đề; 'sau' = mastery hiện lưu (chưa tính quên).")
    lines.append("  Không có nhóm đối chứng: mastery tăng có thể chỉ do luyện nhiều, không chứng minh cách chọn bài tốt.")
    lines += ["", "Phân bố độ chắc chắn (confidence = lần làm / (lần làm + k)):"]
    if conf["masked"]:
        lines.append(f"  {conf['users']} người, {conf['topics']} chủ đề — {TOO_FEW}")
    else:
        lines.append(f"  {conf['users']} người, {conf['topics']} (người, chủ đề), k = {conf['k']:g}")
        for label, n in conf["buckets"].items():
            lines.append(f"    {label:<10} {n:>5}")
    lines += ["", LABEL]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", choices=("test", "main"), default="test", help="DB đọc (mặc định: test)")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from app.core.config import get_settings
    from app.core.languages import LearningConfig, get_language_config

    url = get_settings().database_url(test=args.db == "test")
    print(f"DB: {url.database} (chỉ đọc)")
    k = float((get_language_config("en").learning or LearningConfig()).confidence_k)
    engine = create_engine(url, connect_args={"connect_timeout": 5})
    try:
        with Session(engine) as db:
            db.execute(text("SET TRANSACTION READ ONLY"))
            rows, pairs, conf = collect(db, secrets.token_bytes(32))
            db.rollback()
    finally:
        engine.dispose()
    print(render(summarize_groups(rows), mastery_change(pairs), confidence_buckets(conf, k)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
