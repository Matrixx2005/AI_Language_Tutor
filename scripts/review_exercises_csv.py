"""Tuần 11B (Hướng 2): Công cụ xuất/nhập CSV duyệt nhanh bài tập cốt lõi (KHÔNG có lệnh duyệt tất cả).

Cách dùng:
  1) Xuất 162 bài (unreviewed, validated) ra CSV (cột quyet_dinh để trống):
     python scripts/review_exercises_csv.py export --out docs/tuan-11/EXERCISES_REVIEW.csv

  2) Chủ dự án mở CSV và điền vào cột `quyet_dinh`: `Giữ` (→ approved), `Bỏ` (→ rejected_by_human),
     hoặc `Sửa` / để trống (bỏ qua, không đổi trạng thái).

  3) Kiểm tra thử không ghi DB (--dry-run):
     python scripts/review_exercises_csv.py import --csv docs/tuan-11/EXERCISES_REVIEW.csv --reviewer admin@example.com --dry-run

  4) Ghi thật vào DB:
     python scripts/review_exercises_csv.py import --csv docs/tuan-11/EXERCISES_REVIEW.csv --reviewer admin@example.com
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_sessionmaker
from app.models.exercise import Exercise

logger = logging.getLogger("review_exercises_csv")

CSV_COLUMNS = [
    "exercise_id",
    "level",
    "loai",
    "chu_diem",
    "de",
    "dap_an",
    "giai_thich",
    "nguon_goc",
    "quyet_dinh",
]

DECISION_MAP = {
    "giữ": "approved",
    "giu": "approved",
    "bỏ": "rejected_by_human",
    "bo": "rejected_by_human",
}
SKIP_DECISIONS = {"", "sửa", "sua"}


def _format_source(meta: dict | None) -> str:
    if not isinstance(meta, dict) or not meta:
        return "khong_ro"
    model = meta.get("model_id") or meta.get("model") or ""
    pv = meta.get("prompt_version") or ""
    mode = meta.get("rag_mode") or ""
    parts = [p for p in (model, pv, mode) if p]
    return " | ".join(parts) if parts else "khong_ro"


def export_unreviewed_csv(session: Session, out_path: Path) -> int:
    """Xuất toàn bộ bài (validation_status='validated', review_status='unreviewed') ra CSV."""
    rows = list(
        session.scalars(
            select(Exercise)
            .where(
                Exercise.validation_status == "validated",
                Exercise.review_status == "unreviewed",
            )
            .order_by(Exercise.level_code, Exercise.topic, Exercise.exercise_type, Exercise.exercise_id)
        )
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for ex in rows:
            writer.writerow({
                "exercise_id": str(ex.exercise_id),
                "level": ex.level_code,
                "loai": ex.exercise_type,
                "chu_diem": ex.topic,
                "de": json.dumps(ex.prompt_payload, ensure_ascii=False),
                "dap_an": json.dumps(ex.answer_key, ensure_ascii=False),
                "giai_thich": ex.explanation or "",
                "nguon_goc": _format_source(ex.generation_meta),
                "quyet_dinh": "",  # Để trống cho chủ dự án điền Giữ / Bỏ / Sửa
            })
    return len(rows)


def apply_review_rows(
    session: Session,
    rows: list[dict[str, str]],
    *,
    reviewer: str,
    dry_run: bool = True,
) -> dict:
    """Áp dụng quyết định duyệt từng dòng từ CSV. Không có đường duyệt hàng loạt.

    Trả về dict báo cáo: approved, rejected, skipped, errors, dry_run.
    """
    approved = 0
    rejected = 0
    skipped = 0
    errors: list[str] = []
    now = datetime.now(timezone.utc)

    for idx, row in enumerate(rows, start=2):  # dòng 1 là header
        raw_id = (row.get("exercise_id") or "").strip()
        raw_dec = (row.get("quyet_dinh") or "").strip()
        norm_dec = raw_dec.lower()

        if norm_dec in SKIP_DECISIONS:
            skipped += 1
            continue

        if norm_dec not in DECISION_MAP:
            errors.append(f"Dòng {idx}: quyết định không hợp lệ {raw_dec!r} (chỉ nhận Giữ / Bỏ / Sửa / trống).")
            continue

        try:
            ex_uuid = uuid.UUID(raw_id)
        except ValueError:
            errors.append(f"Dòng {idx}: exercise_id không phải UUID hợp lệ ({raw_id!r}).")
            continue

        ex = session.get(Exercise, ex_uuid)
        if ex is None:
            errors.append(f"Dòng {idx}: không tìm thấy exercise_id={raw_id} trong DB.")
            continue

        target_status = DECISION_MAP[norm_dec]
        if target_status == "approved":
            approved += 1
        else:
            rejected += 1

        logger.info("review_csv dry_run=%s id=%s %s->%s reviewer=%s", dry_run, raw_id, ex.review_status, target_status, reviewer)
        if not dry_run:
            ex.review_status = target_status
            ex.reviewer = reviewer
            ex.reviewed_at = now

    if not dry_run and (approved > 0 or rejected > 0):
        session.commit()

    return {
        "dry_run": dry_run,
        "approved": approved,
        "rejected": rejected,
        "skipped": skipped,
        "errors": errors,
    }


def import_review_csv(session: Session, csv_path: Path, *, reviewer: str, dry_run: bool = True) -> dict:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        rows = list(reader)
    return apply_review_rows(session, rows, reviewer=reviewer, dry_run=dry_run)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Xuất/nhập CSV duyệt bài tập thủ công (không có duyệt tất cả).")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_exp = sub.add_parser("export", help="Xuất các bài (unreviewed, validated) ra CSV.")
    p_exp.add_argument("--out", required=True, help="Đường dẫn file CSV xuất ra.")

    p_imp = sub.add_parser("import", help="Nhập quyết định Giữ/Bỏ từ CSV vào DB.")
    p_imp.add_argument("--csv", required=True, help="Đường dẫn file CSV đã điền quyết định.")
    p_imp.add_argument("--reviewer", required=True, help="Email hoặc tên người duyệt.")
    p_imp.add_argument("--dry-run", action="store_true", help="Chỉ kiểm tra và in log, KHÔNG ghi DB.")

    args = parser.parse_args(argv)
    with get_sessionmaker()() as session:
        if args.cmd == "export":
            count = export_unreviewed_csv(session, Path(args.out))
            print(f"Đã xuất {count} bài (unreviewed, validated) ra {args.out}")
            return 0
        res = import_review_csv(session, Path(args.csv), reviewer=args.reviewer, dry_run=args.dry_run)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 1 if res["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
