"""C6 (Tuần 6A): tạo 1 tài khoản demo với ~14 ngày làm bài để dashboard có dữ liệu minh họa.

!!! DỮ LIỆU GIẢ LẬP — không dùng làm số liệu thật. Tài khoản gắn users.is_synthetic = true. !!!

  $env:SEED_DEMO_EMAIL = "demo@example.com"; $env:SEED_DEMO_PASSWORD = "<mật khẩu bạn tự đặt>"
  python scripts/seed_demo.py                 # mặc định DB TEST
  python scripts/seed_demo.py --target main   # DB chính — chỉ khi chủ dự án cho phép
  python scripts/seed_demo.py --cleanup       # xóa tài khoản demo (và mọi dữ liệu của nó) trên DB đích

Email/mật khẩu KHÔNG hardcode (biến môi trường). Không gọi LLM: mọi lượt làm là bài chấm bằng quy tắc, đi qua đúng
service nộp bài (nên topic_mastery, review_items, error_events được cập nhật như người dùng thật), rồi dời thời gian
`created_at` về các ngày trước để mô phỏng 14 ngày.
"""
from __future__ import annotations

import argparse
import os
import random
import sys
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import create_engine, delete, select, update  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core import limits as limits_module  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.models import ChatMessageRow, ChatSession, ErrorEvent, Exercise, ExerciseAttempt, LearnerProfile, LlmUsage, PlacementResult, ReviewItem, TopicMastery, User  # noqa: E402,E501

WARNING = "DỮ LIỆU GIẢ LẬP — không dùng làm số liệu thật (users.is_synthetic = true)."
RULE_TYPES = ("mcq", "cloze", "reorder")


def cleanup(db: Session, email: str) -> int:
    user = db.scalar(select(User).where(User.email == email.lower()))
    if user is None:
        return 0
    if not user.is_synthetic:
        raise SystemExit(f"TỪ CHỐI: {email} không phải tài khoản giả lập (is_synthetic=false) — không xóa.")
    uid = user.user_id
    for model in (ErrorEvent, ReviewItem, TopicMastery, ExerciseAttempt, PlacementResult):
        db.execute(delete(model).where(model.user_id == uid))
    # llm_usage là sổ hạn mức/ngân sách: KHÔNG xóa, chỉ bỏ liên kết người dùng (giống ON DELETE SET NULL).
    db.execute(update(LlmUsage).where(LlmUsage.user_id == uid).values(user_id=None))
    sessions = select(ChatSession.session_id).where(ChatSession.user_id == uid)
    db.execute(delete(ChatMessageRow).where(ChatMessageRow.session_id.in_(sessions)))
    db.execute(delete(ChatSession).where(ChatSession.user_id == uid))
    db.execute(delete(LearnerProfile).where(LearnerProfile.user_id == uid))
    db.execute(delete(User).where(User.user_id == uid))
    db.commit()
    return 1


def seed(db: Session, email: str, password: str, days: int = 14, seed_value: int = 20261130) -> dict:
    from app.schemas.auth import RegisterRequest
    from app.services import exercises as ex_service
    from app.services.auth import register_user

    if db.scalar(select(User).where(User.email == email.lower())) is not None:
        raise SystemExit(f"{email} đã tồn tại — chạy --cleanup trước.")
    register_user(db, RegisterRequest(email=email, password=password, age_group="adult"))
    user = db.scalar(select(User).where(User.email == email.lower()))
    user.is_synthetic = True
    db.commit()
    rng = random.Random(seed_value)
    pool = list(db.scalars(select(Exercise).where(Exercise.validation_status == "validated", Exercise.exercise_type.in_(RULE_TYPES))
                           .order_by(Exercise.exercise_id)))
    if not pool:
        raise SystemExit("Chưa có bài tập validated (chạy scripts/generate_exercises.py trước).")
    now = limits_module.utcnow()
    made = 0
    for day in range(days, 0, -1):
        if rng.random() < 0.2:  # vài ngày nghỉ để chuỗi ngày không hoàn hảo
            continue
        for _ in range(rng.randint(2, 8)):
            ex = rng.choice(pool)
            key = ex.answer_key or {}
            right = key.get("answer") or (key.get("accepted") or [""])[0]
            answer = right if rng.random() < 0.65 else "sai " + right[:10]
            attempt, _ = ex_service.submit_attempt(db, None, user, ex.exercise_id, {"text": answer}, None)
            attempt.created_at = now - timedelta(days=day, minutes=rng.randint(0, 600))  # dời về quá khứ
            made += 1
        db.commit()
    return {"email": email, "attempts": made, "days": days, "synthetic": True}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--target", choices=["test", "main"], default="test")
    parser.add_argument("--cleanup", action="store_true")
    args = parser.parse_args()
    email = os.environ.get("SEED_DEMO_EMAIL", "").strip()
    password = os.environ.get("SEED_DEMO_PASSWORD", "")
    if not email or (not args.cleanup and not password):
        print("Cần đặt SEED_DEMO_EMAIL và SEED_DEMO_PASSWORD (không hardcode trong mã).", file=sys.stderr)
        return 2
    print(WARNING)
    engine = create_engine(get_settings().database_url(test=args.target == "test"))
    with Session(engine) as db:
        if args.cleanup:
            print(f"Đã xóa {cleanup(db, email)} tài khoản giả lập trên DB {args.target}.")
        else:
            print(seed(db, email, password), f"(DB {args.target})")
    print(WARNING)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
