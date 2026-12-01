"""Tuần 7B (B6): phản hồi 👍/👎 của người học cho câu trả lời gia sư và bài tập — chuẩn bị pilot (CHƯA bật cho người thật).

Một người chỉ có MỘT phản hồi cho mỗi mục (gửi lại = cập nhật). Bình luận ngắn (≤ 300 ký tự), đã che email/số điện thoại trước
khi lưu; không bao giờ ghi bình luận vào log.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Feedback(Base):
    __tablename__ = "feedback"
    __table_args__ = (
        CheckConstraint("target_type IN ('chat_message', 'exercise_attempt')", name="target_type_valid"),
        CheckConstraint("rating IN ('up', 'down')", name="rating_valid"),
        UniqueConstraint("user_id", "target_type", "target_id", name="uq_feedback_user_target"),
        Index("ix_feedback_created_at", "created_at"),
    )

    feedback_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"))
    language_code: Mapped[str] = mapped_column(String(16))
    target_type: Mapped[str] = mapped_column(String(24))
    target_id: Mapped[uuid.UUID]
    rating: Mapped[str] = mapped_column(String(8))
    comment: Mapped[str | None] = mapped_column(String(300))
    # Ngữ cảnh để phân tích: chế độ RAG của câu trả lời / dạng bài của bài tập (không chứa nội dung người học).
    rag_mode: Mapped[str | None] = mapped_column(String(16))
    exercise_type: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())
