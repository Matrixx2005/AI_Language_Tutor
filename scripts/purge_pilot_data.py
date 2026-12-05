"""Tuần 8 (R9, docs/tuan-07/PILOT_PLAN.md mục 6): xóa dữ liệu tài khoản pilot sau tối đa 30 ngày.

Mặc định chạy ở chế độ `--dry-run` (chỉ liệt kê, KHÔNG xóa) và nhắm vào DB TEST (`--target test`).
Để xóa thật trên DB chính phải truyền TƯỜNG MINH `--target main --execute`.

Ví dụ:
  python scripts/purge_pilot_data.py --emails-file pilot_emails.txt              # không có --execute = chỉ liệt kê
  python scripts/purge_pilot_data.py --emails pilot1@example.com pilot2@example.com --older-than-days 30 --target main --execute
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))


def normalize_emails(raw_emails: list[str], emails_file: Path | None = None) -> set[str]:
    """Chuẩn hóa danh sách email cần xóa (bỏ dòng trống và dòng chú thích `#`)."""
    out: set[str] = set()
    for item in raw_emails:
        cleaned = item.strip().lower()
        if cleaned:
            out.add(cleaned)
    if emails_file is not None:
        for line in emails_file.read_text(encoding="utf-8").splitlines():
            cleaned = line.strip().lower()
            if cleaned and not cleaned.startswith("#"):
                out.add(cleaned)
    return out


def is_eligible_for_purge(created_at: datetime, now: datetime, older_than_days: int) -> bool:
    """True nếu tài khoản đã đủ tuổi (≥ older_than_days). `older_than_days=0` = xóa ngay không chờ."""
    if older_than_days <= 0:
        return True
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return now - created_at >= timedelta(days=older_than_days)


def purge(db, emails: set[str], *, older_than_days: int, execute: bool, now: datetime | None = None) -> dict[str, int]:
    from sqlalchemy import select
    from app.models import User
    from app.services.account import delete_account

    now = now or datetime.now(timezone.utc)
    if not emails:
        return {"matched": 0, "eligible": 0, "deleted": 0}
    users = list(db.scalars(select(User).where(User.email.in_(sorted(emails)))))
    eligible = [u for u in users if is_eligible_for_purge(u.created_at, now, older_than_days)]
    deleted = 0
    if execute:
        for u in eligible:
            delete_account(db, u)
            deleted += 1
    return {"matched": len(users), "eligible": len(eligible), "deleted": deleted}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--emails", nargs="*", default=[], help="Danh sách email tài khoản pilot cần xóa.")
    parser.add_argument("--emails-file", type=Path, default=None, help="Tệp văn bản, mỗi dòng một email.")
    parser.add_argument("--older-than-days", type=int, default=30, help="Chỉ xóa tài khoản tạo từ ≥ N ngày trước (mặc định 30; 0 = xóa ngay).")
    parser.add_argument("--target", choices=["test", "main"], default="test")
    parser.add_argument("--execute", action="store_true", help="Thực sự xóa (bỏ qua = chỉ dry-run).")
    args = parser.parse_args(argv)

    emails = normalize_emails(args.emails, args.emails_file)
    if not emails:
        print("Cần truyền --emails hoặc --emails-file (không xóa hàng loạt thiếu danh sách).", file=sys.stderr)
        return 2

    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    from app.core.config import get_settings

    engine = create_engine(get_settings().database_url(test=args.target == "test"))
    with Session(engine) as db:
        summary = purge(db, emails, older_than_days=args.older_than_days, execute=args.execute)
    mode = "EXECUTE" if args.execute else "DRY-RUN"
    print(f"[{mode}][DB={args.target}] matched={summary['matched']} eligible={summary['eligible']} deleted={summary['deleted']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
