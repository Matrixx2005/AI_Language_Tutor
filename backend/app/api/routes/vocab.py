"""Trang Từ vựng: bộ theo chủ đề, từ của tôi, lượt ôn. (Thẻ lật và tóm tắt: xem routes/week10.py.)"""
from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Body, Path, status

from app.api.deps import CurrentUser, DbSession, Limits
from app.api.routes.week10 import _enforce_rate
from app.schemas.vocab import VocabAnswerIn, VocabQuizIn, VocabWordIn
from app.services import vocab as svc

router = APIRouter(prefix="/vocab", tags=["vocab"])


@router.get("/home")
def vocab_home(user: CurrentUser, db: DbSession) -> dict:
    """Số từ cần ôn hôm nay và danh sách bộ từ kèm tiến độ."""
    return svc.vocab_home(db, user)


@router.get("/sets/{set_id}")
def vocab_set(set_id: Annotated[str, Path(max_length=40)], user: CurrentUser, db: DbSession) -> dict:
    return svc.vocab_set(db, user, set_id)


@router.get("/words")
def my_words(user: CurrentUser, db: DbSession) -> list[dict]:
    """Từ đã học và từ tự lưu của chính người dùng."""
    return svc.my_words(db, user)


@router.post("/words", status_code=status.HTTP_201_CREATED)
def add_word(data: Annotated[VocabWordIn, Body()], user: CurrentUser, db: DbSession, limits: Limits) -> dict:
    _enforce_rate(limits, user)
    return svc.add_word(db, user, word=data.word, meaning_vi=data.meaning_vi, example_en=data.example_en)


@router.delete("/words/{word}", status_code=status.HTTP_204_NO_CONTENT)
def remove_word(word: Annotated[str, Path(max_length=64)], user: CurrentUser, db: DbSession, limits: Limits) -> None:
    _enforce_rate(limits, user)
    svc.remove_word(db, user, word)


@router.post("/quiz", status_code=status.HTTP_201_CREATED)
def start_quiz(data: Annotated[VocabQuizIn, Body()], user: CurrentUser, db: DbSession, limits: Limits) -> dict:
    """Tạo lượt ôn; đáp án của các câu tính lịch ôn không gửi kèm."""
    _enforce_rate(limits, user)
    return svc.start_quiz(db, user, kind=data.kind, set_id=data.set_id, words=data.words)


@router.post("/quiz/{quiz_id}/answer")
def answer_quiz(quiz_id: uuid.UUID, data: Annotated[VocabAnswerIn, Body()], user: CurrentUser, db: DbSession, limits: Limits) -> dict:
    _enforce_rate(limits, user)
    return svc.answer_quiz(db, user, quiz_id, question_id=data.question_id, answer=data.answer)
