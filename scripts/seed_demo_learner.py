"""Tuần 13 (Mục 4 + Lượt 2): tạo/làm mới MỘT tài khoản demo có dữ liệu mẫu để dùng thử thẻ ngữ cảnh, giáo viên ảo,
báo cáo điểm cần luyện và thư tuần.

!!! DỮ LIỆU GIẢ LẬP — không dùng làm số liệu thật. Tài khoản gắn users.is_synthetic = true. !!!

  $env:SEED_DEMO_LEARNER_PASSWORD = "<mật khẩu bạn tự đặt, ≥ 8 ký tự>"
  python scripts/seed_demo_learner.py --dry-run                 # chỉ in kế hoạch, không ghi gì (mặc định DB TEST)
  python scripts/seed_demo_learner.py                           # DB TEST
  python scripts/seed_demo_learner.py --target main             # DB chính (sau khi đã `alembic upgrade head`)
  python scripts/seed_demo_learner.py --db <ten_db_ban_sao>     # một DB cụ thể (ví dụ bản sao)
  python scripts/seed_demo_learner.py --age child               # tài khoản demo nhóm tuổi child

An toàn:
- Chỉ đụng đúng 1 email demo (mặc định demo.tuan13@example.com, đổi bằng --email). Nếu email đó thuộc tài khoản THẬT
  (is_synthetic = false) → TỪ CHỐI, không ghi gì.
- Chạy lặp lại được (idempotent): lần sau chỉ xóa rồi tạo lại đúng dữ liệu mẫu (mastery, lỗi, từ đang ôn, lượt làm bài
  mẫu có đánh dấu answer.seed_demo=true) CỦA tài khoản demo;
  không đổi mật khẩu trừ khi có biến môi trường mật khẩu; không đụng phiên giáo viên/chat đã có.
- Không gọi LLM. Mật khẩu không hardcode, không in ra.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

DEFAULT_EMAIL = "demo.tuan13@example.com"
PASSWORD_ENV = "SEED_DEMO_LEARNER_PASSWORD"
WARNING = "DỮ LIỆU GIẢ LẬP — không dùng làm số liệu thật (users.is_synthetic = true)."

# (document_id, mastery, số ngày trước lần làm cuối) — tất cả đều thuộc A1 để nhất quán với DEFAULT_LEVEL="A1"
MASTERY = [
    ("gram-en-a1-articles-003", 0.22, 2),
    ("gram-en-a1-plurals-004", 0.18, 3),
    ("gram-en-a1-be-001", 0.45, 1),
    ("gram-en-a1-present-simple-002", 0.55, 4),
    ("gram-en-a1-possessives-018", 0.84, 6),
]
# (error_type, số ngày trước) — article lặp nhiều nhất & gần nhất. 14 ngày gần nhất: 7 sự kiện; 14 ngày trước đó: 9 sự kiện
# (đều ≥ 3) → báo cáo so sánh được và ra "tiến bộ" (7 < 9) từ đúng dữ liệu này, không bịa số.
ERRORS = [("article", 0.5), ("article", 1), ("article", 3), ("article", 5),
          ("subject_verb_agreement", 1), ("subject_verb_agreement", 2),
          ("preposition", 9),
          ("article", 16), ("article", 18), ("article", 20), ("word_order", 20), ("word_order", 21),
          ("preposition", 22), ("preposition", 25), ("subject_verb_agreement", 23), ("subject_verb_agreement", 26)]
# Lượt làm bài mẫu cho thư tuần: (số ngày trước, đúng?) → 5 bài trong 4 ngày khác nhau của 7 ngày gần nhất.
ATTEMPTS = [(0.1, True), (1, False), (1.2, True), (3, True), (5, False)]
SEED_MARK = {"seed_demo": True}
# (từ, hộp Leitner, đến hạn sau bao nhiêu ngày; âm = quá hạn)
VOCAB = [("menu", 1, -1), ("water", 2, 0), ("family", 1, 1), ("left", 3, 2), ("library", 2, 3)]


def plan_text(email: str, age: str, level: str) -> str:
    return (f"Tài khoản demo: {email} · nhóm tuổi={age} · trình độ={level}\n"
            f"  topic_mastery: {len(MASTERY)} dòng {[(d, m) for d, m, _ in MASTERY]}\n"
            f"  error_events : {len(ERRORS)} dòng (source=exercise) {[e for e, _ in ERRORS]}\n"
            f"  vocab_progress: {len(VOCAB)} từ đang ôn {[w for w, _, _ in VOCAB]}\n"
            f"  exercise_attempts: {len(ATTEMPTS)} lượt mẫu (attempt_index=1, answer.seed_demo=true) "
            f"vào {len({int(d) for d, _ in ATTEMPTS})} ngày trong 7 ngày gần nhất")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--target", choices=["test", "main"], default="test")
    parser.add_argument("--db", help="tên DB cụ thể (ghi đè --target)")
    parser.add_argument("--email", default=DEFAULT_EMAIL)
    parser.add_argument("--age", choices=["child", "teen", "adult"], default="adult")
    parser.add_argument("--level", choices=["A1", "A2", "B1"], default="A1")
    parser.add_argument("--dry-run", action="store_true", help="chỉ in kế hoạch, không ghi DB")
    args = parser.parse_args(argv)
    if args.db:
        os.environ["POSTGRES_DB"] = args.db

    from sqlalchemy import create_engine, delete, select
    from sqlalchemy.orm import Session

    from app.core import limits as limits_module
    from app.core.config import get_settings
    from app.models import ErrorEvent, Exercise, ExerciseAttempt, LearnerProfile, TopicMastery, User, VocabProgress

    get_settings.cache_clear()
    settings = get_settings()
    url = settings.database_url(test=(args.target == "test" and not args.db))
    email = args.email.strip().lower()
    print(WARNING)
    print(f"DB đích: {url.database} · {'DRY-RUN (không ghi)' if args.dry_run else 'GHI'}")
    print(plan_text(email, args.age, args.level))
    password = os.environ.get(PASSWORD_ENV, "")

    engine = create_engine(url, connect_args={"connect_timeout": 5})
    try:
        with Session(engine) as db:
            user = db.scalar(select(User).where(User.email == email))
            if user is not None and not user.is_synthetic:
                print(f"TỪ CHỐI: {email} là tài khoản thật (is_synthetic=false). Không ghi gì.", file=sys.stderr)
                return 2
            action = "tạo mới" if user is None else "làm mới dữ liệu mẫu (giữ nguyên tài khoản)"
            print(f"Hành động: {action}")
            if user is None and len(password) < 8:
                print(f"TỪ CHỐI: cần đặt biến môi trường {PASSWORD_ENV} (≥ 8 ký tự) để tạo tài khoản demo.", file=sys.stderr)
                return 2 if not args.dry_run else 0
            if args.dry_run:
                return 0

            if user is None:
                from app.schemas.auth import RegisterRequest
                from app.services.auth import register_user

                register_user(db, RegisterRequest(email=email, password=password, age_group=args.age))
                user = db.scalar(select(User).where(User.email == email))
            elif password:
                from app.core.security import hash_password

                user.password_hash = hash_password(password)
            user.is_synthetic = True
            profile = db.get(LearnerProfile, user.user_id)
            profile.age_group = args.age
            profile.current_level_code = args.level
            uid, lang, now = user.user_id, "en", limits_module.utcnow()
            # Chỉ xóa dữ liệu MẪU của đúng tài khoản demo rồi tạo lại → chạy lặp lại cho cùng kết quả.
            db.execute(delete(ErrorEvent).where(ErrorEvent.user_id == uid, ErrorEvent.source == "exercise",
                                                ErrorEvent.exercise_id.is_(None)))
            db.execute(delete(TopicMastery).where(TopicMastery.user_id == uid))
            db.execute(delete(VocabProgress).where(VocabProgress.user_id == uid))
            # Chỉ xóa lượt làm bài MẪU (có dấu seed_demo); lượt thật của tài khoản demo (nếu có) giữ nguyên.
            db.execute(delete(ExerciseAttempt).where(ExerciseAttempt.user_id == uid,
                                                     ExerciseAttempt.answer.contains(SEED_MARK)))
            for doc, m, days in MASTERY:
                db.add(TopicMastery(user_id=uid, language_code=lang, document_id=doc, mastery=m, attempts=3, correct=1,
                                    last_attempt_at=now - timedelta(days=days)))
            for code, days in ERRORS:
                db.add(ErrorEvent(user_id=uid, language_code=lang, error_type=code, source="exercise",
                                  created_at=now - timedelta(days=days)))
            for word, box, due in VOCAB:
                db.add(VocabProgress(user_id=uid, language_code=lang, word=word, box=box, due_at=now + timedelta(days=due)))
            ex_ids = list(
                db.scalars(
                    select(Exercise.exercise_id)
                    .where(Exercise.language_code == lang, Exercise.level_code == args.level)
                    .order_by(Exercise.exercise_id)
                    .limit(len(ATTEMPTS))
                )
            )
            if not ex_ids:
                ex_ids = list(
                    db.scalars(
                        select(Exercise.exercise_id)
                        .where(Exercise.language_code == lang)
                        .order_by(Exercise.exercise_id)
                        .limit(len(ATTEMPTS))
                    )
                )
            if not ex_ids:
                print("Cảnh báo: DB chưa có bài tập nào → bỏ qua lượt làm bài mẫu (thư tuần sẽ đếm 0 bài).")
            for (days, ok), ex_id in zip(ATTEMPTS, ex_ids):
                db.add(ExerciseAttempt(user_id=uid, exercise_id=ex_id, language_code=lang, answer=SEED_MARK,
                                       is_correct=ok, score=1.0 if ok else 0.0, graded_by="rule",
                                       grading_status="graded", attempt_index=1, created_at=now - timedelta(days=days)))
            db.commit()
            counts = {
                "topic_mastery": db.query(TopicMastery).filter(TopicMastery.user_id == uid).count(),
                "error_events": db.query(ErrorEvent).filter(ErrorEvent.user_id == uid).count(),
                "vocab_progress": db.query(VocabProgress).filter(VocabProgress.user_id == uid).count(),
                "exercise_attempts": db.query(ExerciseAttempt).filter(ExerciseAttempt.user_id == uid).count(),
            }
            print(f"Xong ({action}). Số dòng của tài khoản demo: {counts}")
            return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
