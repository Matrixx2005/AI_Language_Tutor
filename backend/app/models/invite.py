"""Tuần 9 (vá 1): lưu số lượt sử dụng mã mời theo mã băm SHA-256 (không lưu mã dạng rõ)."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class InviteCodeUsage(Base):
    __tablename__ = "invite_code_usage"
    __table_args__ = (
        CheckConstraint("uses_count >= 0", name="invite_uses_non_negative"),
        CheckConstraint("max_uses >= 1", name="invite_max_uses_positive"),
    )

    code_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    uses_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    max_uses: Mapped[int] = mapped_column(Integer, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )

    def __repr__(self) -> str:
        return f"InviteCodeUsage(hash={self.code_hash[:8]}, uses={self.uses_count}/{self.max_uses})"
