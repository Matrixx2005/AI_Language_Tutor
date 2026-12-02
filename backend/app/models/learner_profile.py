from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.user import User

# Mã ngôn ngữ/trình độ là chuỗi mở, không phải enum. Giá trị hợp lệ được kiểm tra ở tầng
# ứng dụng theo languages/<code>.yaml. Default dưới đây theo ERD đã duyệt.
CODE_LENGTH = 16


class LearnerProfile(Base):
    __tablename__ = "learner_profiles"
    __table_args__ = (
        CheckConstraint(
            "vocab_daily_new_limit >= 1 AND vocab_daily_new_limit <= 20",
            name="vocab_daily_new_limit_range",
        ),
        CheckConstraint(
            "buddy_kind IN ('dino', 'turtle', 'bunny')",
            name="buddy_kind_valid",
        ),
        CheckConstraint(
            "buddy_color IN ('cam', 'xanh_la', 'xanh_duong', 'hong', 'tim', 'vang')",
            name="buddy_color_valid",
        ),
        CheckConstraint(
            "char_length(buddy_name) >= 1 AND char_length(buddy_name) <= 14",
            name="buddy_name_length",
        ),
        CheckConstraint(
            "age_group IN ('child', 'teen', 'adult')",
            name="age_group_valid",
        ),
    )

    # 1:1 với users. Không cascade khi xóa user: chính sách xóa tài khoản chưa được chốt
    # (docs/DATABASE_DESIGN.md), nên DB chặn xóa user còn hồ sơ thay vì âm thầm xóa dữ liệu.
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.user_id", ondelete="RESTRICT"), primary_key=True
    )
    language_code: Mapped[str] = mapped_column(String(CODE_LENGTH), server_default="en")
    current_level_code: Mapped[str] = mapped_column(String(CODE_LENGTH), server_default="A1")
    native_language_code: Mapped[str] = mapped_column(String(CODE_LENGTH), server_default="vi")
    learning_goal: Mapped[str | None] = mapped_column(Text)
    # Tuần 6A: mục tiêu số bài mỗi ngày (1–50) cho dashboard.
    daily_goal: Mapped[int] = mapped_column(Integer, server_default="10")
    # Tuần 10 (C5): giới hạn số thẻ từ vựng mới mỗi ngày (1–20) trong khu vực phụ huynh.
    vocab_daily_new_limit: Mapped[int] = mapped_column(Integer, default=5, server_default="5")
    # Tuần 11: bạn đồng hành (chỉ dùng để hiển thị giao diện, KHÔNG gửi vào prompt LLM).
    buddy_kind: Mapped[str] = mapped_column(String(16), default="dino", server_default="dino")
    buddy_color: Mapped[str] = mapped_column(String(16), default="cam", server_default="cam")
    buddy_name: Mapped[str] = mapped_column(String(14), default="Bé Mèo", server_default="Bé Mèo")
    # Tuần 12 (Mục 4): nhóm tuổi tự chọn (child | teen | adult), KHÔNG thu thập ngày sinh.
    age_group: Mapped[str] = mapped_column(String(16), default="child", server_default="child")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    user: Mapped[User] = relationship(back_populates="profile")

    def __repr__(self) -> str:
        return f"LearnerProfile(user_id={self.user_id}, language_code={self.language_code!r})"
