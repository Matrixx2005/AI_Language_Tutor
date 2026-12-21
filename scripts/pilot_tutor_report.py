"""Tuần 16 (sau đăng ký): báo cáo pilot Jev chọn bài học cho Gia sư — docs/tuan-16/KE_HOACH_PILOT_GIA_SU.md mục 3 và 5.

CHỈ ĐỌC (giao dịch READ ONLY), 0 lời gọi LLM/Jev, không ghi DB, không có endpoint.

  python scripts/pilot_tutor_report.py                        # DB TEST (mặc định)
  python scripts/pilot_tutor_report.py --db main --since 2027-01-05
  python scripts/pilot_tutor_report.py --db main --blind-sheet 60   # thêm phiếu chấm mù + khóa nhánh (data/private/pilot_gia_su/)

Quyền riêng tư: báo cáo chỉ có số tổng hợp, không có user_id, email hay nội dung chat. Người dùng được băm HMAC với muối cục bộ
(PILOT_REPORT_SALT hoặc data/private/pilot_report_salt.txt), không in muối. Phiếu chấm mù có câu hỏi ĐÃ CHE PII lần nữa và tên bài
học kèm theo, KHÔNG có nhánh; khóa nhánh ghi file riêng — người chấm không được mở file khóa.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import hmac
import os
import random
import secrets
import statistics
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

OUT_DIR = ROOT / "data" / "private" / "pilot_gia_su"
SALT_FILE = ROOT / "data" / "private" / "pilot_report_salt.txt"
ARMS = ("jev", "control")
# Ngưỡng ĐẶT TRƯỚC (kế hoạch mục 3.3 và 5). Đổi ở đây = đổi kế hoạch → phải ghi lại lý do trong tài liệu kết quả.
MIN_RATED_PER_ARM = 30
MIN_PAIRED_USERS = 3
NON_INFERIORITY = -0.10
STOP_ERROR_SHARE = 0.20
STOP_ERROR_MIN_TURNS = 10
STOP_LATENCY_MS = 2000
STOP_LATENCY_MIN_TURNS = 30
LABEL = "Pilot nhỏ (5–10 người): chỉ phát hiện chênh lệch LỚN; 'không khác biệt' KHÔNG có nghĩa là hai cách ngang nhau."


@dataclass(frozen=True)
class Turn:
    """Một lượt trả lời của Gia sư thuộc pilot (không có nội dung)."""
    user_hash: str
    day: str
    arm: str
    outcome: str
    ok: bool
    latency_ms: int | None
    cited: bool
    rating: str | None  # "up" | "down" | None (chưa đánh giá)
    message_id: str = ""  # chỉ dùng để tạo phiếu chấm mù; không in, không ghi vào báo cáo


def _salt() -> bytes:
    env = os.environ.get("PILOT_REPORT_SALT", "")
    if env:
        return env.encode("utf-8")
    if not SALT_FILE.is_file():
        SALT_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(SALT_FILE, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(secrets.token_hex(32))
    return SALT_FILE.read_text(encoding="utf-8").strip().encode("utf-8")


def hash_user(user_id, salt: bytes) -> str:
    return hmac.new(salt, str(user_id).encode("utf-8"), hashlib.sha256).hexdigest()[:12]


def _rate(values: list[bool]) -> float | None:
    return round(sum(values) / len(values), 4) if values else None


def _p90(values: list[int]) -> int | None:
    if not values:
        return None
    s = sorted(values)
    return s[min(len(s) - 1, int(0.9 * (len(s) - 1) + 0.5))]


def _percentile(sorted_values: list[float], q: float) -> float:
    i = q * (len(sorted_values) - 1)
    lo, hi = int(i), min(int(i) + 1, len(sorted_values) - 1)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (i - lo)


def paired_difference(turns: list[Turn], *, seed: int = 0, n_boot: int = 2000) -> dict:
    """Hiệu tỉ lệ 👍 (jev − control) trong TỪNG người có đánh giá ở cả hai nhánh; trung vị + khoảng bootstrap 95% theo người."""
    by_user: dict[str, dict[str, list[bool]]] = defaultdict(lambda: {a: [] for a in ARMS})
    for t in turns:
        if t.rating in ("up", "down"):
            by_user[t.user_hash][t.arm].append(t.rating == "up")
    diffs = sorted(sum(v["jev"]) / len(v["jev"]) - sum(v["control"]) / len(v["control"])
                   for v in by_user.values() if v["jev"] and v["control"])
    if not diffs:
        return {"users": 0, "median": None, "ci95": None}
    rng = random.Random(seed)
    boots = sorted(statistics.median(rng.choices(diffs, k=len(diffs))) for _ in range(n_boot))
    return {"users": len(diffs), "median": round(statistics.median(diffs), 4),
            "ci95": (round(_percentile(boots, 0.025), 4), round(_percentile(boots, 0.975), 4))}


def stop_checks(turns: list[Turn]) -> list[str]:
    """Tiêu chí dừng tự động (mục 5.1–5.2). Hạn mức và quyền riêng tư (5.3–5.4) người vận hành tự kiểm."""
    flags = []
    per_day: dict[str, list[Turn]] = defaultdict(list)
    for t in turns:
        if t.arm == "jev":
            per_day[t.day].append(t)
    for day, ts in sorted(per_day.items()):
        errors = sum(1 for t in ts if t.outcome == "error")
        if len(ts) >= STOP_ERROR_MIN_TURNS and errors / len(ts) > STOP_ERROR_SHARE:
            flags.append(f"DỪNG: ngày {day} Jev lỗi {errors}/{len(ts)} lượt (> {STOP_ERROR_SHARE:.0%})")
    lat = {a: [t.latency_ms for t in turns if t.arm == a and t.ok and t.latency_ms is not None] for a in ARMS}
    if all(len(v) >= STOP_LATENCY_MIN_TURNS for v in lat.values()):
        gap = statistics.median(lat["jev"]) - statistics.median(lat["control"])
        if gap > STOP_LATENCY_MS:
            flags.append(f"DỪNG: nhánh jev chậm hơn {int(gap)} ms (trung vị, > {STOP_LATENCY_MS} ms)")
    return flags


def analyze(turns: list[Turn], *, seed: int = 0) -> dict:
    """Báo cáo theo kế hoạch: số liệu từng nhánh, hiệu theo cặp, kết luận theo ngưỡng đặt trước, tiêu chí dừng."""
    arms = {}
    for a in ARMS:
        ts = [t for t in turns if t.arm == a]
        ok = [t for t in ts if t.ok]
        rated = [t for t in ts if t.rating in ("up", "down")]
        lat = [t.latency_ms for t in ok if t.latency_ms is not None]
        arms[a] = {
            "turns": len(ts), "errors": len(ts) - len(ok), "rated": len(rated),
            "up_rate": _rate([t.rating == "up" for t in rated]),
            "cited_rate": _rate([t.cited for t in ok]),
            "latency_median_ms": int(statistics.median(lat)) if lat else None, "latency_p90_ms": _p90(lat),
            "outcomes": dict(sorted(Counter(t.outcome for t in ts).items())),
        }
    paired = paired_difference(turns, seed=seed)
    enough = all(arms[a]["rated"] >= MIN_RATED_PER_ARM for a in ARMS) and paired["users"] >= MIN_PAIRED_USERS
    if not enough:
        verdict = (f"CHƯA KẾT LUẬN ĐƯỢC: cần ≥ {MIN_RATED_PER_ARM} câu được đánh giá mỗi nhánh và ≥ {MIN_PAIRED_USERS} người có "
                   f"đánh giá ở cả hai nhánh (hiện: jev {arms['jev']['rated']}, control {arms['control']['rated']}, {paired['users']} người).")
    elif paired["median"] >= 0 and paired["ci95"][0] > NON_INFERIORITY:
        verdict = (f"ĐẠT điều kiện (a): trung vị hiệu 👍 ≥ 0 và cận dưới khoảng 95% > {NON_INFERIORITY}. "
                   "Còn phải đạt (b) chấm mù và (c) không chạm tiêu chí dừng.")
    else:
        verdict = f"KHÔNG ĐẠT điều kiện (a) (trung vị {paired['median']}, khoảng 95% {paired['ci95']})."
    return {"label": LABEL, "users": len({t.user_hash for t in turns}), "arms": arms, "paired": paired,
            "verdict": verdict, "stop": stop_checks(turns)}


def collect(db, salt: bytes, since: date | None = None) -> list[Turn]:
    """Các lượt trả lời thuộc pilot (pilot_arm khác null) + đánh giá 👍/👎 của chính người hỏi. Chỉ SELECT."""
    from sqlalchemy import select

    from app.models import ChatMessageRow, ChatSession, Feedback

    q = (select(ChatMessageRow, ChatSession.user_id).join(ChatSession, ChatSession.session_id == ChatMessageRow.session_id)
         .where(ChatMessageRow.role == "assistant", ChatMessageRow.pilot_arm.is_not(None)))
    if since is not None:
        q = q.where(ChatMessageRow.created_at >= datetime.combine(since, datetime.min.time(), tzinfo=timezone.utc))
    rows = db.execute(q.order_by(ChatMessageRow.created_at)).all()
    ratings = {(f.user_id, f.target_id): f.rating for f in db.scalars(
        select(Feedback).where(Feedback.target_type == "chat_message",
                               Feedback.target_id.in_([m.message_id for m, _ in rows])))} if rows else {}
    out = []
    for m, uid in rows:
        out.append(Turn(user_hash=hash_user(uid, salt), day=m.created_at.astimezone(timezone.utc).date().isoformat(),
                        arm=m.pilot_arm, outcome=m.jev_outcome or "not_asked", ok=m.status == "ok", latency_ms=m.latency_ms,
                        cited=bool((m.citations or {}).get("valid")), rating=ratings.get((uid, m.message_id)),
                        message_id=str(m.message_id)))
    return out


def blind_sheet(db, turns: list[Turn], n: int, *, seed: int = 0) -> tuple[list[dict], list[dict]]:
    """Phiếu chấm mù (không có nhánh) + khóa nhánh. Câu hỏi là tin người học NGAY TRƯỚC câu trả lời, che PII lần nữa."""
    import uuid

    from sqlalchemy import select

    from app.llm.safety import redact_pii
    from app.models import ChatMessageRow

    pool = [t for t in turns if t.ok]
    random.Random(seed).shuffle(pool)
    sheet, key = [], []
    for i, t in enumerate(pool[:n], start=1):
        answer = db.get(ChatMessageRow, uuid.UUID(t.message_id))
        question = db.scalar(select(ChatMessageRow).where(
            ChatMessageRow.session_id == answer.session_id, ChatMessageRow.role == "user",
            ChatMessageRow.created_at <= answer.created_at).order_by(ChatMessageRow.created_at.desc()).limit(1))
        titles = [str(s.get("title") or s.get("document_id")) for s in (answer.sources or []) if isinstance(s, dict)]
        sheet.append({"muc": i, "cau_hoi": redact_pii(question.content if question else ""),
                      "bai_hoc_kem_theo": "; ".join(titles) or "(không kèm bài học)",
                      "danh_gia (Đúng/Một phần/Sai)": "", "ghi_chu": ""})
        key.append({"muc": i, "nhanh": t.arm})
    return sheet, key


def _write_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:  # utf-8-sig: Excel mở đúng tiếng Việt
        if rows:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)


def render(report: dict) -> str:
    lines = [f"NHÃN: {report['label']}", f"Người tham gia (đã băm): {report['users']}", "",
             f"{'nhánh':<8} {'lượt':>5} {'lỗi':>4} {'được đánh giá':>14} {'tỉ lệ 👍':>8} {'có trích bài':>12} "
             f"{'trễ trung vị':>12} {'trễ p90':>8}  kết quả hỏi Jev"]
    for a, v in report["arms"].items():
        f = (lambda x: "-" if x is None else f"{x:.3f}")
        lines.append(f"{a:<8} {v['turns']:>5} {v['errors']:>4} {v['rated']:>14} {f(v['up_rate']):>8} {f(v['cited_rate']):>12} "
                     f"{str(v['latency_median_ms'] or '-'):>12} {str(v['latency_p90_ms'] or '-'):>8}  {v['outcomes']}")
    p = report["paired"]
    lines += ["", f"Hiệu tỉ lệ 👍 theo cặp trong người (jev − control): {p['users']} người, trung vị {p['median']}, khoảng 95% {p['ci95']}",
              f"KẾT LUẬN (a): {report['verdict']}", ""]
    lines += report["stop"] or ["Tiêu chí dừng tự động: chưa chạm (hạn mức Jev và quyền riêng tư: người vận hành tự kiểm)."]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", choices=("test", "main"), default="test")
    ap.add_argument("--since", type=date.fromisoformat, default=None, help="chỉ tính từ ngày này (YYYY-MM-DD, UTC)")
    ap.add_argument("--blind-sheet", type=int, default=0, metavar="N", help="xuất N mục phiếu chấm mù (đề xuất ≤ 60)")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from app.core.config import get_settings

    url = get_settings().database_url(test=args.db == "test")
    print(f"DB: {url.database} (chỉ đọc)")
    engine = create_engine(url, connect_args={"connect_timeout": 5})
    try:
        with Session(engine) as db:
            db.execute(text("SET TRANSACTION READ ONLY"))
            turns = collect(db, _salt(), args.since)
            print(render(analyze(turns)))
            if args.blind_sheet > 0:
                sheet, key = blind_sheet(db, turns, args.blind_sheet)
                stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                _write_csv(sheet, OUT_DIR / f"phieu_cham_mu_{stamp}.csv")
                _write_csv(key, OUT_DIR / f"KHOA_NHANH_khong_dua_nguoi_cham_{stamp}.csv")
                print(f"\nPhiếu chấm mù: {len(sheet)} mục → {OUT_DIR.relative_to(ROOT)} (file KHOA_NHANH để riêng, không đưa người chấm)")
            db.rollback()
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
