"""Tuần 12 (sau đăng ký): API gợi ý bài học, thẻ học nhanh, bộ luyện tập và gia sư nâng cao."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.services import week12 as svc

router = APIRouter(tags=["week12"])


@router.get("/learn/recommendations")
def learn_recommendations(user: CurrentUser, db: DbSession) -> dict:
    """Tối đa 3 gợi ý bài học tất định (0 LLM) + trạng thái Đường xếp khối 33 bài."""
    return svc.get_lesson_recommendations(db, user)
