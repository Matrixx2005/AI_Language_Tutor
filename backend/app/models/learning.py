"""Tuần 6A: sử dụng LLM, mô hình người học (thành thạo theo chủ đề), ôn tập ngắt quãng. Mọi bảng có language_code."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

CODE = 16


class LlmUsage(Base):
    """Một dòng cho MỖI lời gọi LLM thật (không ghi fake). `calls` = số request thật tới nhà cung cấp (gồm thử lại)."""

    __tablename__ = "llm_usage"
    __table_args__ = (
        CheckConstraint("purpose IN ('chat', 'grading', 'generation', 'rewrite', 'other')", name="purpose_valid"),
        CheckConstraint("status IN ('ok', 'error')", name="status_valid"),
        Index("ix_llm_usage_ts", "ts"),
    )

    usage_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())
    language_code: Mapped[str | None] = mapped_column(String(CODE))
    purpose: Mapped[str] = mapped_column(String(16))
    model_id: Mapped[str | None] = mapped_column(String(100))
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.user_id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(8))
    error_code: Mapped[str | None] = mapped_column(String(64))
    calls: Mapped[int] = mapped_column(Integer, server_default="1")
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)


class TopicMastery(Base):
    __tablename__ = "topic_mastery"
    __table_args__ = (
        UniqueConstraint("user_id", "language_code", "document_id", name="uq_topic_mastery_user_lang_doc"),
        CheckConstraint("mastery >= 0 AND mastery <= 1", name="mastery_range"),
    )

    mastery_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id", ondelete="RESTRICT"))
    language_code: Mapped[str] = mapped_column(String(CODE))
    document_id: Mapped[str] = mapped_column(String(80))
    mastery: Mapped[float] = mapped_column(Float)
    attempts: Mapped[int] = mapped_column(Integer, server_default="0")
    correct: Mapped[int] = mapped_column(Integer, server_default="0")
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_correct_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp(), onupdate=func.clock_timestamp())


class ReviewItem(Base):
    """Hộp Leitner 1–5. due_at NULL = đã hoàn tất (đúng ở hộp cao nhất)."""

    __tablename__ = "review_items"
    __table_args__ = (
        UniqueConstraint("user_id", "exercise_id", name="uq_review_items_user_exercise"),
        CheckConstraint("box >= 1 AND box <= 5", name="box_range"),
        Index("ix_review_items_user_due", "user_id", "due_at"),
    )

    review_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id", ondelete="RESTRICT"))
    language_code: Mapped[str] = mapped_column(String(CODE))
    exercise_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("exercises.exercise_id", ondelete="RESTRICT"))
    document_id: Mapped[str] = mapped_column(String(80))
    error_type: Mapped[str] = mapped_column(String(64))
    box: Mapped[int] = mapped_column(Integer, server_default="1")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_result: Mapped[str | None] = mapped_column(String(16))
    lapses: Mapped[int] = mapped_column(Integer, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp(), onupdate=func.clock_timestamp())
