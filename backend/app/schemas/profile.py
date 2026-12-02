from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.schemas.auth import DisplayName

BUDDY_KINDS = ("dino", "turtle", "bunny")
BUDDY_COLORS = ("cam", "xanh_la", "xanh_duong", "hong", "tim", "vang")
BUDDY_DEFAULT_NAMES: dict[str, str] = {
    "dino": "Bé Mèo",
    "turtle": "Rùa Bảo",
    "bunny": "Thỏ Bông",
}
BUDDY_NAME_MAX_LENGTH = 14

BuddyKind = Literal["dino", "turtle", "bunny"]
BuddyColor = Literal["cam", "xanh_la", "xanh_duong", "hong", "tim", "vang"]
AgeGroup = Literal["child", "teen", "adult"]

LEARNING_GOAL_MAX_LENGTH = 1000
LearningGoal = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=LEARNING_GOAL_MAX_LENGTH)
]
LevelCode = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=16)]


class ProfileRead(BaseModel):
    """Hồ sơ của chính người dùng (gộp thông tin tài khoản cần hiển thị)."""

    user_id: uuid.UUID
    email: str
    display_name: str | None
    language_code: str
    current_level_code: str
    native_language_code: str
    learning_goal: str | None
    daily_goal: int = 10
    vocab_daily_new_limit: int = 5
    buddy_kind: BuddyKind = "dino"
    buddy_color: BuddyColor = "cam"
    buddy_name: str = "Bé Mèo"
    age_group: AgeGroup = "child"
    created_at: datetime
    updated_at: datetime


class BuddyUpdate(BaseModel):
    """PATCH /me/buddy: chọn nhân vật (3) × màu (6) × tên (1–14 ký tự). extra="forbid"."""

    model_config = ConfigDict(extra="forbid")

    buddy_kind: BuddyKind
    buddy_color: BuddyColor
    buddy_name: str | None = None


class ProfileUpdate(BaseModel):
    """PATCH: chỉ trường được gửi mới được cập nhật. Gửi null để xóa display_name/learning_goal.

    Không cho sửa email, language_code, native_language_code ở Tuần 2 (extra="forbid").
    Trình độ hợp lệ được kiểm tra theo languages/<language_code>.yaml ở tầng service.
    """

    model_config = ConfigDict(extra="forbid")

    display_name: DisplayName | None = None
    learning_goal: LearningGoal | None = None
    current_level_code: LevelCode | None = None
    daily_goal: int | None = Field(default=None, ge=1, le=50)
    vocab_daily_new_limit: int | None = Field(default=None, ge=1, le=20)
    age_group: AgeGroup | None = None

    @field_validator("current_level_code")
    @classmethod
    def _level_not_null(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Trình độ hiện tại không được để trống")
        return value
