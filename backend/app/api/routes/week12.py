"""Tuần 12 (sau đăng ký): API gợi ý bài học, thẻ học nhanh, bộ luyện tập và gia sư nâng cao."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Request, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import CurrentUser, DbSession
from app.core.errors import AppError
from app.core.limits import get_limits, log_rejection, rate_limit_error
from app.learning.lesson_cards import build_quick_lesson_card
from app.llm import tutor_week12 as tutor_w12
from app.services import week12 as svc

router = APIRouter(tags=["week12"])


class RetryAttemptIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer: dict
    attempt_index: int = Field(default=1, ge=1, le=3)


class PracticeSetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_error_type: str | None = Field(default=None, max_length=64)
    target_lesson_id: str | None = Field(default=None, max_length=64)
    missed_exercise_type: str | None = Field(default=None, max_length=64)
    size: int = Field(default=5, ge=1, le=10)


class NotUnderstoodIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tier: int = Field(default=1, ge=1, le=3)
    lesson_id: str | None = Field(default=None, max_length=64)
    error_type: str | None = Field(default=None, max_length=64)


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
    request: Request,
    user: CurrentUser,
    db: DbSession,
) -> dict:
    """Nộp bài theo luồng sửa lỗi 2 lần thử lại (attempt_index 1..3), che PII trước khi lưu."""
    limits = get_limits(request)
    decision = limits.exercise_submit_minute.hit(str(user.user_id))
    if not decision.allowed:
        log_rejection("exercise_submit_minute", user_id=user.user_id, retry_after=decision.retry_after)
        raise rate_limit_error(
            429,
            "exercise_rate_limited",
            "Bạn nộp bài hơi nhanh quá rồi. Nghỉ một chút rồi thử lại nhé.",
            decision.retry_after,
        )
    return svc.submit_retry_attempt(db, user, exercise_id, answer=body.answer, attempt_index=body.attempt_index)


@router.post("/practice/sets", status_code=status.HTTP_201_CREATED)
def post_practice_set(
    body: PracticeSetIn,
    request: Request,
    user: CurrentUser,
    db: DbSession,
) -> dict:
    """Tạo bộ luyện tập tập trung 5 câu (0 LLM), giới hạn 20 lần/giờ/người, chống lặp 24h."""
    limits = get_limits(request)
    decision = limits.practice_set_hour.hit(str(user.user_id))
    if not decision.allowed:
        log_rejection("practice_set_hour", user_id=user.user_id, retry_after=decision.retry_after)
        raise rate_limit_error(
            429,
            "practice_set_rate_limited",
            "Bạn đã tạo quá nhiều bộ luyện tập trong giờ này. Nghỉ một chút rồi thử lại nhé.",
            decision.retry_after,
        )
    return svc.create_practice_set(
        db,
        user,
        target_error_type=body.target_error_type,
        target_lesson_id=body.target_lesson_id,
        missed_exercise_type=body.missed_exercise_type,
        size=body.size,
    )


@router.get("/chat/quick-replies")
def get_chat_quick_replies(user: CurrentUser, tutor_mode: str = "free_chat") -> dict:
    """2–3 nút trả lời nhanh tất định (0 LLM), không bao giờ chèn chữ người dùng."""
    return {
        "tutor_mode": tutor_mode,
        "quick_replies": tutor_w12.build_quick_replies(tutor_mode),
    }


@router.post("/chat/not-understood")
def post_chat_not_understood(body: NotUnderstoodIn, user: CurrentUser) -> dict:
    """Nút 'Chưa hiểu' 3 tầng — luôn có phương án rơi về thẻ học nhanh tất định (0 LLM)."""
    lang = user.profile.language_code if user.profile else "en"
    return tutor_w12.explain_not_understood(
        body.tier,
        lesson_id=body.lesson_id,
        error_type=body.error_type,
        llm_available=False,
        lang=lang,
    )


@router.get("/kids-topics")
def get_kids_topics(user: CurrentUser) -> dict:
    """Tuần 12B (Mục 4): Chỉ trả chủ đề trẻ em đã approved (hoặc khi SHOW_UNREVIEWED_CONTENT=true ở dev)."""
    return svc.list_kids_topics()
