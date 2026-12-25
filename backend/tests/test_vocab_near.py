"""Tự đánh giá "gần nhớ" ở thẻ từ vựng: giữ hộp, mai ôn lại, không tính là quên; gửi lặp không đổi thêm."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

from app.core import limits as limits_module
from app.core.config import get_settings
from app.learning import scheduler
from app.models import User, VocabProgress


def test_near_keeps_box_and_comes_back_tomorrow(client, register_and_login, db_session):
    email = "vocab-near@example.com"
    headers = register_and_login(email)
    user = db_session.scalar(select(User).where(User.email == email))
    word = client.get("/api/v1/vocab/new?limit=1", headers=headers).json()[0]["word"]
    db_session.add(VocabProgress(user_id=user.user_id, language_code="en", word=word, box=3,
                                 due_at=limits_module.utcnow() - timedelta(hours=1), lapses=0))
    db_session.flush()

    body = {"word": word, "remembered": False, "near": True, "submission_key": "near-1"}
    first = client.post("/api/v1/vocab/review", headers=headers, json=body).json()
    assert (first["box"], first["lapses"], first["idempotent_replay"]) == (3, 0, False)
    row = db_session.scalar(select(VocabProgress).where(VocabProgress.user_id == user.user_id, VocabProgress.word == word))
    assert scheduler.is_due_tomorrow(row.due_at, limits_module.utcnow(), get_settings().user_timezone)

    again = client.post("/api/v1/vocab/review", headers=headers, json=body).json()
    assert again["idempotent_replay"] is True and again["due_at"] == first["due_at"]

    # Không gửi `near` thì giữ hành vi cũ: chưa nhớ → về hộp 1, tính một lần quên.
    forgot = client.post("/api/v1/vocab/review", headers=headers, json={"word": word, "remembered": False}).json()
    assert (forgot["box"], forgot["lapses"]) == (1, 1)
