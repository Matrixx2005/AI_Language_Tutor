"""Tuần 7B (B6): POST /feedback — 👍/👎 + bình luận ngắn cho câu trả lời gia sư hoặc bài làm của CHÍNH mình."""
from typing import Annotated

from fastapi import APIRouter, Body

from app.api.deps import CurrentUser, DbSession, Limits
from app.schemas.feedback import FeedbackIn, FeedbackRead
from app.services.feedback import submit_feedback

router = APIRouter(tags=["feedback"])


@router.post("/feedback", response_model=FeedbackRead)
def post_feedback(data: Annotated[FeedbackIn, Body()], user: CurrentUser, db: DbSession, limits: Limits) -> FeedbackRead:
    """Gửi lại cho cùng một mục = cập nhật. Mục của người khác → 404. Email/số điện thoại trong bình luận bị che trước khi lưu."""
    item = submit_feedback(db, user, data.target_type, data.target_id, data.rating, data.comment, limits)
    return FeedbackRead.model_validate(item)
