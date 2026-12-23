"""Đề luyện do admin tải lên. Tách khỏi `exercises`: đề không lẫn vào bài luyện hằng ngày hay số liệu thí nghiệm."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

CODE = 16


class ExamPaper(Base):
    __tablename__ = "exam_papers"
    __table_args__ = (
        CheckConstraint("status IN ('draft', 'approved', 'published', 'hidden')", name="exam_paper_status_valid"),
        CheckConstraint("duration_minutes IS NULL OR duration_minutes BETWEEN 1 AND 300", name="exam_paper_duration_range"),
        UniqueConstraint("family_id", "version", name="uq_exam_papers_family_version"),
        Index("ix_exam_papers_list", "language_code", "status", "level_code"),
    )

    paper_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    family_id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4)  # các phiên bản của cùng một đề
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    language_code: Mapped[str] = mapped_column(String(CODE), server_default="en")
    level_code: Mapped[str] = mapped_column(String(CODE))
    title: Mapped[str] = mapped_column(String(200))
    source: Mapped[str] = mapped_column(String(300), default="", server_default="")
    duration_minutes: Mapped[int | None] = mapped_column(Integer)  # NULL = không tính giờ; có số phút thì học viên chọn được "Thi thử có giờ"
    status: Mapped[str] = mapped_column(String(16), default="draft", server_default="draft")
    created_by: Mapped[str] = mapped_column(String(120))
    reviewer: Mapped[str | None] = mapped_column(String(120))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())


class ExamQuestion(Base):
    __tablename__ = "exam_questions"
    __table_args__ = (
        CheckConstraint("question_type IN ('mcq', 'fill')", name="exam_question_type_valid"),
        UniqueConstraint("paper_id", "position", name="uq_exam_questions_paper_position"),
    )

    question_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    paper_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("exam_papers.paper_id", ondelete="CASCADE"))
    position: Mapped[int] = mapped_column(Integer)
    question_type: Mapped[str] = mapped_column(String(8))
    prompt: Mapped[str] = mapped_column(Text)
    options: Mapped[Any] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    answers: Mapped[Any] = mapped_column(JSONB)  # mọi đáp án được chấp nhận; KHÔNG trả cho người học trước khi nộp
    explanation: Mapped[str] = mapped_column(Text, default="", server_default="")
    topic: Mapped[str] = mapped_column(String(120), default="", server_default="")

    def __repr__(self) -> str:  # không in đáp án
        return f"ExamQuestion(question_id={self.question_id}, position={self.position})"


class ExamAttempt(Base):
    __tablename__ = "exam_attempts"
    __table_args__ = (
        CheckConstraint("status IN ('in_progress', 'completed')", name="exam_attempt_status_valid"),
        CheckConstraint("status = 'in_progress' OR (completed_at IS NOT NULL AND score IS NOT NULL AND max_score IS NOT NULL)",
                        name="exam_attempt_completed_has_score"),
        CheckConstraint("question_ids IS NULL OR deadline_at IS NULL", name="exam_attempt_review_untimed"),
        Index("ix_exam_attempts_user_started", "user_id", "started_at"),
        Index("uq_exam_attempts_one_in_progress", "user_id", "paper_id", unique=True, postgresql_where=text("status = 'in_progress'")),
    )

    attempt_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id", ondelete="RESTRICT"))
    paper_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("exam_papers.paper_id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(16), default="in_progress", server_default="in_progress")
    answers: Mapped[Any] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))  # {question_id: câu trả lời}
    correct_ids: Mapped[Any] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    score: Mapped[int | None] = mapped_column(Integer)
    max_score: Mapped[int | None] = mapped_column(Integer)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # chỉ lượt "Thi thử có giờ"; NULL = luyện tự do
    question_ids: Mapped[Any | None] = mapped_column(JSONB(none_as_null=True))  # lượt làm lại các câu chưa đúng: chỉ các câu này; NULL = cả đề
