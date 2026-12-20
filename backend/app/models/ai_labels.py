"""Nhãn do AI (Jev) gán, CHỈ là gợi ý cho người duyệt (sau đăng ký) — docs/JEV_BUOC_7_KE_HOACH.md.

Luôn tạo ở trạng thái `unreviewed`; API người học KHÔNG BAO GIỜ đọc bảng này. Nhãn không sửa trường nào của bài tập/bài làm.
target_id không có khóa ngoại (trỏ tới exercise hoặc attempt); xóa tài khoản thì xóa nhãn của bài làm đó (services/account.py).
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Float, Index, String, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

TARGET_KINDS = ("exercise", "attempt")
LABEL_KINDS = ("lesson", "level", "error_type")
STATUSES = ("unreviewed", "approved", "rejected_by_human")


class AiLabel(Base):
    __tablename__ = "ai_labels"
    __table_args__ = (
        UniqueConstraint("target_kind", "target_id", "kind", "model", name="uq_ai_labels_target_kind_model"),
        CheckConstraint("target_kind IN ('exercise', 'attempt')", name="target_kind_valid"),
        CheckConstraint("kind IN ('lesson', 'level', 'error_type')", name="kind_valid"),
        CheckConstraint("status IN ('unreviewed', 'approved', 'rejected_by_human')", name="status_valid"),
        CheckConstraint("probability >= 0 AND probability <= 1", name="probability_range"),
        Index("ix_ai_labels_target", "target_kind", "target_id"),
    )

    label_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    target_kind: Mapped[str] = mapped_column(String(16))
    target_id: Mapped[uuid.UUID]
    kind: Mapped[str] = mapped_column(String(16))
    value: Mapped[str] = mapped_column(String(80))
    probability: Mapped[float] = mapped_column(Float)
    model: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(24), default="unreviewed", server_default="unreviewed")
    reviewer: Mapped[str | None] = mapped_column(String(120))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())

    def __repr__(self) -> str:
        return f"AiLabel(label_id={self.label_id}, kind={self.kind!r}, status={self.status!r})"
