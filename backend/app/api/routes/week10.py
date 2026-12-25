"""Tuần 10 (Phần A): Routes cho Từ vựng, Chép chính tả, Bài hôm nay và Gói bài ngắn.

Mọi endpoint đều yêu cầu đăng nhập (cookie HttpOnly + CSRF hoặc Bearer), áp dụng giới hạn tốc độ
`week10_minute` cho các hành động ghi và trả 404 cho tài nguyên không tồn tại / không thuộc người dùng.
"""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Query, status

from app.api.deps import CurrentUser, DbSession, Limits
from app.core.limits import log_rejection, rate_limit_error
from app.schemas.week10 import DictationFlagIn, DictationSubmitIn, StoryQuizSubmitIn, VocabReviewIn
from app.services import week10 as svc

router = APIRouter(tags=["week10"])


def _enforce_rate(limits: Limits, user: CurrentUser) -> None:
    decision = limits.week10_minute.hit(str(user.user_id))
    if not decision.allowed:
        log_rejection("week10_minute", user_id=user.user_id, retry_after=decision.retry_after)
        raise rate_limit_error(
            429,
            "week10_rate_limited",
            "Bạn thao tác hơi nhanh. Vui lòng đợi một chút rồi thử lại.",
            decision.retry_after,
        )


# ---------- A1: Từ vựng ----------


@router.get("/vocab/new")
def vocab_new(
    user: CurrentUser,
    db: DbSession,
    limit: Annotated[int | None, Query(ge=1, le=20)] = None,
    set_id: Annotated[str | None, Query(max_length=40)] = None,
) -> list[dict]:
    """Lấy từ mới (≤ giới hạn ngày), theo một bộ hoặc từ thông dụng; mỗi từ có nghĩa và ví dụ."""
    return svc.get_new_vocab_cards(db, user, limit=limit, set_id=set_id)


@router.get("/vocab/due")
def vocab_due(
    user: CurrentUser,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> list[dict]:
    """Lấy thẻ từ vựng đến hạn ôn hôm nay theo hộp Leitner 1–5."""
    return svc.get_due_vocab_cards(db, user, limit=limit)


@router.post("/vocab/review")
def vocab_review(
    data: Annotated[VocabReviewIn, Body()],
    user: CurrentUser,
    db: DbSession,
    limits: Limits,
) -> dict:
    """Nộp 'nhớ / gần nhớ / chưa nhớ' cho thẻ từ vựng (idempotent với `submission_key`)."""
    _enforce_rate(limits, user)
    return svc.submit_vocab_review(
        db, user, word=data.word, remembered=data.remembered, near=data.near, submission_key=data.submission_key
    )


@router.get("/vocab/summary")
def vocab_summary(user: CurrentUser, db: DbSession) -> dict:
    return svc.vocab_summary(db, user)


# ---------- A2: Chép chính tả ----------


@router.get("/dictation/next")
def dictation_next(
    user: CurrentUser,
    db: DbSession,
    level: Annotated[str | None, Query(max_length=8)] = None,
) -> dict:
    """Lấy 1 câu chép chính tả an toàn trẻ em (ẩn câu đã bị báo)."""
    return svc.next_dictation_item(db, user, level=level)


@router.post("/dictation/submit", status_code=status.HTTP_201_CREATED)
def dictation_submit(
    data: Annotated[DictationSubmitIn, Body()],
    user: CurrentUser,
    db: DbSession,
    limits: Limits,
) -> dict:
    """Chấm chép chính tả tất định theo từ (không LLM), trả diff + điểm + mã lỗi taxonomy nếu ánh xạ được."""
    _enforce_rate(limits, user)
    return svc.submit_dictation(
        db, user, pair_id=data.pair_id, user_text=data.user_text, listen_count=data.listen_count
    )


@router.post("/dictation/flag", status_code=status.HTTP_201_CREATED)
def dictation_flag(
    data: Annotated[DictationFlagIn, Body()],
    user: CurrentUser,
    db: DbSession,
    limits: Limits,
) -> dict:
    """Báo câu lạ: ẩn ngay với người báo và ẩn toàn hệ thống sau ≥ 2 báo."""
    _enforce_rate(limits, user)
    return svc.flag_dictation(db, user, pair_id=data.pair_id, reason=data.reason)


# ---------- A3: Bài hôm nay ----------


@router.get("/today")
def today_plan(user: CurrentUser, db: DbSession) -> dict:
    """Kế hoạch học 5–10 phút hôm nay (tất định theo hạt giống ngày + user)."""
    return svc.get_today_plan(db, user)


@router.post("/today/complete")
def today_complete(user: CurrentUser, db: DbSession, limits: Limits) -> dict:
    """Đánh dấu hoàn thành Bài hôm nay (chỉ ghi khi máy chủ xác nhận đủ số bước tối thiểu)."""
    _enforce_rate(limits, user)
    return svc.complete_today_plan(db, user)


# ---------- A4: Gói bài ngắn ----------


@router.get("/packs")
def list_packs(
    user: CurrentUser,
    level: Annotated[str | None, Query(max_length=8)] = None,
) -> list[dict]:
    return svc.list_story_packs(level=level, user=user)


@router.get("/packs/{pack_id}")
def get_pack(pack_id: str, user: CurrentUser) -> dict:
    return svc.get_story_pack_public(pack_id, user)


@router.post("/packs/{pack_id}/quiz", status_code=status.HTTP_201_CREATED)
def submit_pack_quiz(
    pack_id: str,
    data: Annotated[StoryQuizSubmitIn, Body()],
    user: CurrentUser,
    db: DbSession,
    limits: Limits,
) -> dict:
    """Nộp bài đố 3 câu (chấm tất định; câu sai chỉ gợi ý nút Lưu lỗi, KHÔNG tự ghi ErrorEvent)."""
    _enforce_rate(limits, user)
    return svc.submit_story_pack_quiz(db, user, pack_id, data.answers)
