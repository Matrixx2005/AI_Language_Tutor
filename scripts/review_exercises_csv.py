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
    if meta.get("generator") == "template_v1":
        return "template_v1"
    model = meta.get("model_id") or meta.get("model") or ""
    pv = meta.get("prompt_version") or ""
    mode = meta.get("rag_mode") or ""
    parts = [p for p in (model, pv, mode) if p]
    return " | ".join(parts) if parts else "khong_ro"


def export_unreviewed_csv(session: Session, out_path: Path) -> int:
    """Xuất toàn bộ bài (validation_status='validated', review_status='unreviewed') ra CSV.

    Nếu `out_path` đã tồn tại, giữ nguyên giá trị cột `quyet_dinh` của các dòng cũ
    có `exercise_id` vẫn còn hiệu lực; dòng mới luôn để trống `quyet_dinh`.
    """
    existing_decisions: dict[str, str] = {}
    if out_path.exists():
        try:
            with out_path.open("r", encoding="utf-8-sig", newline="") as old_fh:
                for old_row in csv.DictReader(old_fh):
                    eid = (old_row.get("exercise_id") or "").strip()
                    dec = (old_row.get("quyet_dinh") or "").strip()
                    if eid and dec:
                        existing_decisions[eid] = dec
        except Exception:
            existing_decisions = {}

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
            eid_str = str(ex.exercise_id)
            writer.writerow({
                "exercise_id": eid_str,
                "level": ex.level_code,
                "loai": ex.exercise_type,
                "chu_diem": ex.topic,
                "de": json.dumps(ex.prompt_payload, ensure_ascii=False),
                "dap_an": json.dumps(ex.answer_key, ensure_ascii=False),
                "giai_thich": ex.explanation or "",
                "nguon_goc": _format_source(ex.generation_meta),
                "quyet_dinh": existing_decisions.get(eid_str, ""),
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

    Quy tắc an toàn (Tuần 12 Mục 0):
    - (a) Từ chối đổi trạng thái bài có validation_status != 'validated'.
    - (b) Nếu CSV có BẤT KỲ dòng lỗi nào → KHÔNG ghi gì (dừng toàn bộ, trả danh sách lỗi).
    - (c) 'Sửa' được đếm riêng trong trường `needs_edit`, không đổi trạng thái.
    """
    approved = 0
    rejected = 0
    needs_edit = 0
    skipped = 0
    errors: list[str] = []
    planned: list[tuple[Exercise, str]] = []
    now = datetime.now(timezone.utc)

    for idx, row in enumerate(rows, start=2):  # dòng 1 là header
        raw_id = (row.get("exercise_id") or "").strip()
        raw_dec = (row.get("quyet_dinh") or "").strip()
        norm_dec = raw_dec.lower()

        if norm_dec in ("sửa", "sua"):
            needs_edit += 1
            skipped += 1
            continue

        if norm_dec == "":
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

        if ex.validation_status != "validated":
            errors.append(
                f"Dòng {idx}: từ chối đổi trạng thái exercise_id={raw_id} vì validation_status={ex.validation_status!r} != 'validated'."
            )
            continue

        target_status = DECISION_MAP[norm_dec]
        if target_status == "approved":
            approved += 1
        else:
            rejected += 1
        planned.append((ex, target_status))

    # (b) Có BẤT KỲ dòng lỗi nào → KHÔNG ghi gì (atomic all-or-nothing)
    aborted_on_errors = len(errors) > 0
    if not dry_run and not aborted_on_errors and planned:
        for ex, target_status in planned:
            logger.info("review_csv id=%s %s->%s reviewer=%s", ex.exercise_id, ex.review_status, target_status, reviewer)
            ex.review_status = target_status
            ex.reviewer = reviewer
            ex.reviewed_at = now
        session.commit()
    elif dry_run and not aborted_on_errors:
        for ex, target_status in planned:
            logger.info("review_csv dry_run=True id=%s %s->%s reviewer=%s", ex.exercise_id, ex.review_status, target_status, reviewer)

    return {
        "dry_run": dry_run,
        "aborted_on_errors": aborted_on_errors,
        "approved": approved if not aborted_on_errors else 0,
        "rejected": rejected if not aborted_on_errors else 0,
        "needs_edit": needs_edit,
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
