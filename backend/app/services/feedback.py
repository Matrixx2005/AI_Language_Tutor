"""Tuần 7B (B6): lưu phản hồi 👍/👎. Owner check → 404; giới hạn tốc độ theo người dùng; che dữ liệu cá nhân trong bình luận."""
from __future__ import annotations

import logging
import re
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.limits import AppLimits, log_rejection, rate_limit_error, utcnow
from app.models import ChatMessageRow, ChatSession, Exercise, ExerciseAttempt, User
from app.models.feedback import Feedback

logger = logging.getLogger(__name__)
MAX_COMMENT = 300
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
_PHONE = re.compile(r"(?<!\d)(\+?\d[\d .-]{7,}\d)(?!\d)")


def redact(comment: str | None) -> str | None:
    """Bỏ khoảng trắng thừa, che email và dãy số dài (số điện thoại/CCCD), cắt ≤ 300 ký tự. Rỗng → None."""
    if comment is None:
        return None
    text_ = " ".join(comment.split())
    text_ = _EMAIL.sub("[email đã ẩn]", text_)
    text_ = _PHONE.sub("[số đã ẩn]", text_)
    return text_[:MAX_COMMENT] or None


def _target(db: Session, user: User, target_type: str, target_id: uuid.UUID) -> tuple[str, str | None, str | None]:
    """(language_code, rag_mode, exercise_type) của mục được phản hồi — chỉ khi mục thuộc về CHÍNH người dùng; ngược lại 404."""
    if target_type == "chat_message":
        row = db.execute(select(ChatMessageRow, ChatSession).join(ChatSession, ChatSession.session_id == ChatMessageRow.session_id)
                         .where(ChatMessageRow.message_id == target_id, ChatSession.user_id == user.user_id,
                                ChatMessageRow.role == "assistant")).first()
        if row is None:
            raise AppError(404, "feedback_target_not_found", "Không tìm thấy câu trả lời để phản hồi.")
        return row[0].language_code, row[0].rag_mode, None
    row = db.execute(select(ExerciseAttempt, Exercise).join(Exercise, Exercise.exercise_id == ExerciseAttempt.exercise_id)
                     .where(ExerciseAttempt.attempt_id == target_id, ExerciseAttempt.user_id == user.user_id)).first()
    if row is None:
        raise AppError(404, "feedback_target_not_found", "Không tìm thấy bài làm để phản hồi.")
    return row[1].language_code, None, row[1].exercise_type


def submit_feedback(db: Session, user: User, target_type: str, target_id: uuid.UUID, rating: str, comment: str | None,
                    limits: AppLimits | None) -> Feedback:
    language_code, rag_mode, exercise_type = _target(db, user, target_type, target_id)
    if limits is not None:
        decision = limits.feedback_minute.hit(str(user.user_id))
        if not decision.allowed:
            log_rejection("feedback_minute", user_id=user.user_id, retry_after=decision.retry_after)
            raise rate_limit_error(429, "feedback_rate_limited", "Bạn gửi phản hồi hơi nhanh. Vui lòng đợi một chút.", decision.retry_after)
    item = db.scalar(select(Feedback).where(Feedback.user_id == user.user_id, Feedback.target_type == target_type,
                                            Feedback.target_id == target_id))
    if item is None:
        item = Feedback(user_id=user.user_id, target_type=target_type, target_id=target_id)
        db.add(item)
    item.language_code, item.rag_mode, item.exercise_type = language_code, rag_mode, exercise_type
    item.rating, item.comment = rating, redact(comment)
    item.updated_at = utcnow()
    db.commit()
    db.refresh(item)
    # Chỉ metadata — KHÔNG ghi bình luận.
    logger.info("feedback saved target_type=%s rating=%s has_comment=%s rag_mode=%s", target_type, rating, item.comment is not None, rag_mode)
    return item
