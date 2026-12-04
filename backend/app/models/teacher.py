"""Tuần 13 (B — sau đăng ký, sản phẩm, KHÔNG thuộc thí nghiệm): phiên giáo viên ảo (hội thoại nhiều lượt, bản chữ).

Tách khỏi chat_sessions/chat_messages để không trộn với lịch sử và hạn mức của chế độ hỏi đáp.
`teacher_turns.content` của người học CHỈ lưu bản ĐÃ che PII. Khóa ngoại RESTRICT như các bảng khác
(xóa tài khoản xóa tường minh trong services/account.py).
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

CODE = 16


class TeacherSession(Base):
    __tablename__ = "teacher_sessions"
    __table_args__ = (
        CheckConstraint("status IN ('open', 'ended', 'expired')", name="teacher_session_status_valid"),
        Index("ix_teacher_sessions_user_created", "user_id", "created_at"),
    )

    session_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id", ondelete="RESTRICT"))
    language_code: Mapped[str] = mapped_column(String(CODE), server_default="en")
    scenario_id: Mapped[str] = mapped_column(String(32))
    level_code: Mapped[str] = mapped_column(String(CODE))
    age_group: Mapped[str] = mapped_column(String(16))
    goals: Mapped[Any] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    status: Mapped[str] = mapped_column(String(16), default="open", server_default="open")
    turn_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    error_events_added: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())
    last_activity_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    summary: Mapped[Any | None] = mapped_column(JSONB)

    def __repr__(self) -> str:
        return f"TeacherSession(session_id={self.session_id}, status={self.status!r})"


class TeacherTurn(Base):
    __tablename__ = "teacher_turns"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'teacher')", name="teacher_turn_role_valid"),
        Index("ix_teacher_turns_session_turn", "session_id", "turn_index"),
    )

    turn_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("teacher_sessions.session_id", ondelete="RESTRICT"))
    turn_index: Mapped[int] = mapped_column(Integer)
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text, server_default="")
    corrections: Mapped[Any | None] = mapped_column(JSONB)
    model_id: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(16), default="ok", server_default="ok")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())

    def __repr__(self) -> str:  # không in nội dung
        return f"TeacherTurn(turn_id={self.turn_id}, role={self.role!r})"
