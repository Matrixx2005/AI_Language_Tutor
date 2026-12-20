"""Bước 7, hướng 1 (sau đăng ký): Jev GỢI Ý bài học + cấp độ cho bài tập `validated` → ghi 2 nhãn unreviewed vào ai_labels.

Không sửa bài tập nào (document_id/level_code/topic/error_type/review_status giữ nguyên), không tự duyệt hay loại bài.
Người duyệt xem nhãn và cờ "Jev không đồng ý" (chỉ khi lệch bài học) ở trang Duyệt bài tập (EXERCISE_ADMIN_ENABLED=true).
Chỉ gửi đề + đáp án của bài tập — không có dữ liệu người học. Không gửi lời giải thích (thường nhắc tới bài học đang ghi,
sẽ "mớm" cho Jev đồng ý). Ghim model theo JEV_MODEL (mặc định jev-1.16.0).

  python scripts/jev_tag_exercises.py                          # mặc định: chỉ ĐẾM, KHÔNG gọi Jev
  python scripts/jev_tag_exercises.py --i-know-real-jev        # gọi Jev thật (cần TYPESAFE_API_KEY), khi chủ dự án đã cho phép
  python scripts/jev_tag_exercises.py --i-know-real-jev --limit 20 --redo

DB chính phải đã `alembic upgrade head` (có bảng ai_labels). Không in nội dung bài tập.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

LEVELS = ("A1", "A2", "B1")
SUMMARY_CHARS = 220


@contextmanager
def open_session():
    """Phiên DB chính (test thay bằng DB test)."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.core.config import get_settings

    engine = create_engine(get_settings().database_url(), connect_args={"connect_timeout": 5})
    try:
        with Session(engine) as db:
            yield db
    finally:
        engine.dispose()


def exercise_text(ex) -> str:
    """Đề + đáp án, không có giải thích, bài học hay cấp độ đang ghi."""
    dump = lambda v: json.dumps(v, ensure_ascii=False, sort_keys=True)  # noqa: E731
    return f"type: {ex.exercise_type}\nprompt: {dump(ex.prompt_payload)}\nanswer: {dump(ex.answer_key)}"


def lesson_criteria(language: str) -> dict[str, str]:
    from app.retrieval.corpus import load_lessons

    return {x.document_id: f"{x.title}. {x.content[:SUMMARY_CHARS]}" for x in load_lessons(language)}


def load_targets(db, *, language: str, model: str, limit: int, redo: bool, table_ready: bool) -> list:
    """Bài validated (mọi trạng thái duyệt — bài approved/rejected cần cho phép đo). Bỏ bài đã có đủ 2 nhãn của model này."""
    from sqlalchemy import func, select

    from app.models import AiLabel, Exercise

    q = select(Exercise).where(Exercise.language_code == language, Exercise.validation_status == "validated")
    if table_ready and not redo:
        done = (select(AiLabel.target_id).where(AiLabel.target_kind == "exercise", AiLabel.model == model,
                                                 AiLabel.kind.in_(("lesson", "level")))
                .group_by(AiLabel.target_id).having(func.count() >= 2))
        q = q.where(Exercise.exercise_id.not_in(done))
    return list(db.scalars(q.order_by(Exercise.created_at).limit(limit)))


def tag_one(labeler, ex, lessons: dict[str, str], retries: int = 2, pause: float = 1.0):
    for attempt in range(retries + 1):
        tag = labeler.tag_exercise(exercise_text(ex), lessons, LEVELS)
        if tag is not None or attempt == retries:
            return tag
        labeler.resume()  # trong script: thử lại sau 1 giây thay vì chờ hết 60 giây
        time.sleep(pause)
    return None


def save(db, ex, tag, model: str) -> bool:
    """Ghi 2 nhãn unreviewed. Trả True khi Jev không đồng ý với BÀI HỌC đang ghi (cấp độ chỉ để tham khảo)."""
    from app.services import ai_labels

    rows = [ai_labels.record(db, target_kind="exercise", target_id=ex.exercise_id, kind="lesson", value=tag.document_id,
                             probability=tag.document_p, model=model),
            ai_labels.record(db, target_kind="exercise", target_id=ex.exercise_id, kind="level", value=tag.level,
                             probability=tag.level_p, model=model)]
    return bool(ai_labels.disagrees(ex, rows))


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--language", default="en")
    parser.add_argument("--limit", type=int, default=500, help="số bài tối đa, mặc định 500")
    parser.add_argument("--redo", action="store_true", help="gắn lại cả bài đã có nhãn (nhãn đã duyệt vẫn giữ nguyên)")
    parser.add_argument("--sleep", type=float, default=0.2, help="nghỉ giữa hai lần gọi Jev (giây)")
    parser.add_argument("--i-know-real-jev", action="store_true", help="cho phép gọi API Jev thật")
    args = parser.parse_args()

    from app.retrieval.jev import JevSettings
    from app.services.week10 import _table_ready

    model = JevSettings().jev_model
    with open_session() as db:
        ready = _table_ready(db, "ai_labels")
        targets = load_targets(db, language=args.language, model=model, limit=max(1, args.limit), redo=args.redo, table_ready=ready)
        by_status = Counter(e.review_status for e in targets)
        print(f"Bài validated cần gắn nhãn ({model}): {len(targets)} — "
              + ", ".join(f"{k} {v}" for k, v in sorted(by_status.items())) if targets else f"Không có bài cần gắn nhãn ({model}).")
        if not ready:
            print("DB chưa có bảng ai_labels: chạy `cd backend && alembic upgrade head` trước khi ghi nhãn.")
        if not args.i_know_real_jev:
            print("Chưa gọi Jev. Thêm --i-know-real-jev khi đã được cho phép gửi đề bài tập tới TypeSafe (không có dữ liệu người học).")
            return 0
        if not ready:
            return 1
        if not targets:
            return 0
        from app.exercises.jev_labels import make_labeler

        labeler = make_labeler()
        if labeler is None:
            print("Chưa có TYPESAFE_API_KEY.")
            return 1
        lessons = lesson_criteria(args.language)
        tagged = failed = disagree = 0
        for i, ex in enumerate(targets, start=1):
            tag = tag_one(labeler, ex, lessons)
            if tag is None:
                failed += 1
            else:
                disagree += save(db, ex, tag, model)
                db.commit()
                tagged += 1
            if i % 20 == 0:
                print(f"  đã xử lý {i}/{len(targets)}")
            time.sleep(args.sleep)
        print(f"Đã ghi nhãn (unreviewed): {tagged} bài; Jev lỗi/không trả id hợp lệ: {failed}; Jev không đồng ý: {disagree}.")
        print("Nhãn chỉ là gợi ý cho người duyệt; không bài tập nào bị sửa. Đo chất lượng: scripts/measure_jev_labels.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
