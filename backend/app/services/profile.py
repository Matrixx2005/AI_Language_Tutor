from __future__ import annotations

import re

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.languages import get_language_config
from app.learning.dictation import CHILD_UNSAFE_WORDS
from app.llm.safety import redact_pii_checked
from app.models import User
from app.schemas.profile import (
    BUDDY_DEFAULT_NAMES,
    BUDDY_NAME_MAX_LENGTH,
    BuddyUpdate,
    ProfileRead,
    ProfileUpdate,
)

_CTRL_RE = re.compile(r"[\x00-\x1f\x7f]")
_WORD_RE = re.compile(r"[A-Za-z]+")


def _profile_of(user: User):
    if user.profile is None:  # không xảy ra với tài khoản tạo qua API (đăng ký tạo cả hồ sơ)
        raise AppError(404, "profile_not_found", "Không tìm thấy hồ sơ học tập.")
    return user.profile


def to_profile_read(user: User) -> ProfileRead:
    profile = _profile_of(user)
    return ProfileRead(
        user_id=user.user_id,
        email=user.email,
        display_name=user.display_name,
        language_code=profile.language_code,
        current_level_code=profile.current_level_code,
        native_language_code=profile.native_language_code,
        learning_goal=profile.learning_goal,
        daily_goal=profile.daily_goal or 10,
        vocab_daily_new_limit=getattr(profile, "vocab_daily_new_limit", None) or 5,
        buddy_kind=getattr(profile, "buddy_kind", None) or "dino",
        buddy_color=getattr(profile, "buddy_color", None) or "cam",
        buddy_name=getattr(profile, "buddy_name", None) or BUDDY_DEFAULT_NAMES.get(getattr(profile, "buddy_kind", "dino"), "Bé Mèo"),
        age_group=getattr(profile, "age_group", None) or "child",
        created_at=user.created_at,
        updated_at=max(user.updated_at, profile.updated_at),
    )


def sanitize_buddy_name(raw_name: str | None, buddy_kind: str) -> str:
    """Làm sạch tên bạn đồng hành: loại ký tự điều khiển, cắt khoảng trắng, 1–14 ký tự, lọc PII & từ nhạy cảm."""
    if raw_name is None:
        return BUDDY_DEFAULT_NAMES[buddy_kind]
    cleaned = _CTRL_RE.sub("", raw_name).strip()
    if not cleaned:
        return BUDDY_DEFAULT_NAMES[buddy_kind]
    if len(cleaned) > BUDDY_NAME_MAX_LENGTH:
        raise AppError(
            422,
            "buddy_name_too_long",
            f"Tên bạn đồng hành tối đa {BUDDY_NAME_MAX_LENGTH} ký tự thôi nhé.",
        )
    _, has_pii = redact_pii_checked(cleaned)
    words = {w.lower() for w in _WORD_RE.findall(cleaned)}
    if has_pii or (words & CHILD_UNSAFE_WORDS):
        raise AppError(
            422,
            "buddy_name_blocked",
            "Tên bạn đồng hành không được chứa thông tin cá nhân (số điện thoại, email) hoặc từ không phù hợp.",
        )
    return cleaned


def update_buddy(session: Session, user: User, data: BuddyUpdate) -> ProfileRead:
    profile = _profile_of(user)
    name = sanitize_buddy_name(data.buddy_name, data.buddy_kind)
    profile.buddy_kind = data.buddy_kind
    profile.buddy_color = data.buddy_color
    profile.buddy_name = name
    session.commit()
    session.refresh(user)
    session.refresh(profile)
    return to_profile_read(user)


def update_profile(session: Session, user: User, data: ProfileUpdate) -> ProfileRead:
    profile = _profile_of(user)
    changes = data.model_dump(exclude_unset=True)  # PATCH: chỉ trường được gửi

    if "current_level_code" in changes:
        language = get_language_config(profile.language_code)
        if not language.is_valid_level(changes["current_level_code"]):
            raise AppError(
                422,
                "invalid_level_code",
                f"Trình độ không hợp lệ. Chọn một trong: {', '.join(language.level_codes)}.",
            )
        profile.current_level_code = changes["current_level_code"]
    if "display_name" in changes:
        user.display_name = changes["display_name"]
    if "learning_goal" in changes:
        profile.learning_goal = changes["learning_goal"]
    if changes.get("daily_goal") is not None:
        profile.daily_goal = changes["daily_goal"]
    if changes.get("vocab_daily_new_limit") is not None:
        profile.vocab_daily_new_limit = changes["vocab_daily_new_limit"]
    if changes.get("age_group") is not None:
        profile.age_group = changes["age_group"]

    session.commit()
    session.refresh(user)
    session.refresh(profile)
    return to_profile_read(user)
