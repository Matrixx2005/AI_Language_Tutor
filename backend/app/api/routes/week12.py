"""Tuần 12 (sau đăng ký): API gợi ý bài học, thẻ học nhanh, bộ luyện tập và gia sư nâng cao."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import CurrentUser, DbSession
from app.core.errors import AppError
from app.learning.lesson_cards import build_quick_lesson_card
from app.services import week12 as svc

router = APIRouter(tags=["week12"])


class RetryAttemptIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer: dict
    attempt_index: int = Field(default=1, ge=1, le=3)


@router.get("/learn/recommendations")
def learn_recommendations(user: CurrentUser, db: DbSession) -> dict:
    """Tối đa 3 gợi ý bài học tất định (0 LLM) + trạng thái Đường xếp khối 33 bài."""
    return svc.get_lesson_recommendations(db, user)


@router.get("/lessons/{lesson_id}/card")
def get_lesson_card(lesson_id: str, user: CurrentUser) -> dict:
    """Thẻ học nhanh (2–3 phút) rút gọn tất định từ corpus ngữ pháp (0 LLM)."""
    lang = user.profile.language_code if user.profile else "en"
    card = build_quick_lesson_card(lesson_id, lang=lang)
    if card is None:
        raise AppError(404, "lesson_not_found", "Không tìm thấy bài học này.")
    return card


@router.post("/exercises/{exercise_id}/retry-attempt", status_code=status.HTTP_201_CREATED)
def retry_exercise_attempt(
    exercise_id: uuid.UUID,
    body: RetryAttemptIn,
    user: CurrentUser,
    db: DbSession,
) -> dict:
    """Nộp bài theo luồng sửa lỗi 2 lần thử lại (attempt_index 1..3), che PII trước khi lưu."""
    return svc.submit_retry_attempt(db, user, exercise_id, answer=body.answer, attempt_index=body.attempt_index)
