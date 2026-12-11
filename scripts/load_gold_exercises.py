"""Tuần 13 – Lượt 6 (D5): nạp bài ĐẠT VÀNG (đã có người duyệt Giữ/Sửa) vào bảng exercises.

  python scripts/load_gold_exercises.py                          # DB test
  python scripts/load_gold_exercises.py --target main --dry-run  # DB chính: xem trước
  python scripts/load_gold_exercises.py --target main --confirm-main <tên DB>   # ghi thật: chủ dự án đã cho phép + đã sao lưu

Sau đăng ký – sản phẩm, không thuộc thí nghiệm. 0 LLM. Ghi thật vào DB chính bị từ chối, trừ khi --confirm-main đúng TÊN DB. Nguồn ghi ở
generation_meta.source = "tatoeba_gold_v1" (bảng exercises không có cột source; không tạo migration).
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import export_review_packs as packs
import import_review as ir
import review_common as rc

SOURCE = "tatoeba_gold_v1"
MAIN_DB = "ai_language_tutor"
NEEDED_COLUMNS = {"language_code", "level_code", "exercise_type", "document_id", "source_document_ids", "topic", "error_type",
                  "prompt_payload", "answer_key", "explanation", "generation_meta", "content_hash", "validation_status",
                  "review_status", "reviewer", "reviewed_at"}


class LoadRefused(RuntimeError):
    pass


def gold_items(results_path: Path, draft_path: Path | None = None) -> tuple[list[dict], dict[str, int]]:
    """(các bài đạt vàng, đếm trạng thái). Chưa có kết quả duyệt → không có bài nào."""
    draft_path = draft_path or packs.EXERCISES
    draft = rc.read_json(draft_path)["items"]
    if not results_path.exists():
        return [], {"unreviewed": len(draft)}
    results = rc.read_json(results_path)
    for name in (ir.GOLD1, ir.GOLD2):
        p = results["packs"].get(name)
        if p and p["draft_sha256"] != rc.sha256_text(draft_path):
            raise LoadRefused(f"{name} được duyệt trên bản nháp khác bản hiện tại — phải xuất và duyệt lại")
    status = ir.gold_status(results, draft, ir.second_sample_ids(packs.build_packs()))
    return [s for s in status.values() if s["status"] == "gold"], dict(Counter(s["status"] for s in status.values()))


def check_target(db_name: str | None, dry_run: bool, main_names: set[str], confirm_main: str | None = None) -> None:
    """Từ chối ghi thật vào DB chính (hoặc tên DB rỗng), trừ khi confirm_main trùng TÊN DB thật trên kết nối."""
    if not dry_run and (not db_name or (db_name in main_names and confirm_main != db_name)):
        raise LoadRefused(f"TỪ CHỐI ghi vào DB chính {db_name!r}: chỉ được --dry-run")


def check_columns(connection) -> None:
    from sqlalchemy import inspect

    missing = NEEDED_COLUMNS - {c["name"] for c in inspect(connection).get_columns("exercises")}
    if missing:
        raise LoadRefused(f"Bảng exercises thiếu cột {sorted(missing)} — DỪNG, không tự tạo migration")


def load(db, items: list[dict], *, dry_run: bool, main_names: set[str], confirm_main: str | None = None) -> Counter:
    """Nạp vào phiên DB (không commit). Bài đã có (cùng content_hash) được bỏ qua."""
    from sqlalchemy import select

    from app.core.languages import get_language_config
    from app.exercises.validators import content_hash
    from app.models.exercise import Exercise

    check_target(db.get_bind().engine.url.database, dry_run, main_names, confirm_main)
    check_columns(db.connection())
    config = get_language_config("en")
    existing = set(db.scalars(select(Exercise.content_hash).where(Exercise.language_code == "en")))
    report: Counter = Counter()
    for s in items:
        x = s["item"]
        h = content_hash("en", x["exercise_type"], x["prompt_payload"], config)
        if h in existing:
            report["da_co"] += 1
            continue
        existing.add(h)
        report["them"] += 1
        if dry_run:
            continue
        db.add(Exercise(language_code="en", level_code=x["level_code"], exercise_type=x["exercise_type"], document_id=x["document_id"],
                        source_document_ids=[x["document_id"]], topic=x["topic"], error_type=x["error_type"],
                        prompt_payload=x["prompt_payload"], answer_key=x["answer_key"], explanation=x["explanation"],
                        generation_meta={"source": SOURCE, "source_key": x["exercise_key"], "source_pair_id": x["source_pair_id"],
                                         "license": "CC BY 2.0 FR", "edited": s["edited"]},
                        content_hash=h, validation_status="validated", review_status="approved", reviewer=s["reviewer"][:120],
                        reviewed_at=datetime.fromisoformat(s["date"]).replace(tzinfo=UTC)))
    if not dry_run:
        db.flush()
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--target", choices=["test", "main"], default="test")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--confirm-main", metavar="TEN_DB", help="gõ đúng tên DB chính để ghi thật")
    parser.add_argument("--results", type=Path, default=ir.DEFAULT_OUT)
    args = parser.parse_args(argv)
    if args.target == "main" and not args.dry_run and not args.confirm_main:
        print("TỪ CHỐI: DB chính chỉ được chạy với --dry-run (hoặc --confirm-main <tên DB>).", file=sys.stderr)
        return 2
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from app.core.config import get_settings

    settings = get_settings()
    try:
        items, status = gold_items(args.results)
        print(f"Trạng thái duyệt: {status}")
        engine = create_engine(settings.database_url(test=args.target == "test"), connect_args={"connect_timeout": 10})
        with Session(engine) as db:
            if args.dry_run:
                db.execute(text("SET TRANSACTION READ ONLY"))
            report = load(db, items, dry_run=args.dry_run, main_names={MAIN_DB, settings.postgres_db},
                          confirm_main=args.confirm_main)
            if args.dry_run:
                db.rollback()
            else:
                db.commit()
        engine.dispose()
    except LoadRefused as e:
        print(f"{e}", file=sys.stderr)
        return 2
    print(f"[{args.target}] đạt vàng {len(items)}: thêm {report['them']}, đã có {report['da_co']} — "
          + ("DRY-RUN (không ghi)" if args.dry_run else "đã ghi"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
