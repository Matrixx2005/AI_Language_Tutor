"""Tuần 13 – Lượt 2 (C1, C2, C3 — sau đăng ký, sản phẩm, KHÔNG thuộc thí nghiệm):
Routes cho Báo cáo điểm cần luyện, Thư bạn đồng hành hằng tuần và Bài học nhỏ từ lỗi.
"""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession, Limits
from app.core.limits import log_rejection, rate_limit_error
from app.services import reports as svc

router = APIRouter(tags=["reports"])


def _enforce_rate(limits: Limits, user: CurrentUser) -> None:
    decision = limits.report_minute.hit(str(user.user_id))
    if not decision.allowed:
        log_rejection("report_minute", user_id=user.user_id, retry_after=decision.retry_after)
        raise rate_limit_error(
            429,
            "report_rate_limited",
            "Bạn mở báo cáo hơi nhanh. Đợi một chút rồi thử lại nhé.",
            decision.retry_after,
        )


@router.get("/learn/weakness-report")
def read_weakness_report(user: CurrentUser, db: DbSession, limits: Limits) -> dict:
    """C1: Báo cáo điểm cần luyện của CHÍNH người dùng đang đăng nhập (0 LLM)."""
    _enforce_rate(limits, user)
    return svc.get_weakness_report(db, user)


@router.get("/learn/weekly-letter")
def read_weekly_letter(user: CurrentUser, db: DbSession, limits: Limits) -> dict:
    """C2: Thư hằng tuần từ bạn đồng hành của CHÍNH người dùng đang đăng nhập (0 LLM)."""
    _enforce_rate(limits, user)
    return svc.get_weekly_letter(db, user)


@router.get("/learn/error-minilesson")
def read_error_minilesson(
    user: CurrentUser,
    limits: Limits,
    error: Annotated[str, Query(min_length=1, max_length=64)],
) -> dict:
    """C3: Bài học nhỏ từ mã lỗi taxonomy (0 LLM). Mã lạ -> 404 sạch."""
    _enforce_rate(limits, user)
    return svc.get_minilesson(user, error)
