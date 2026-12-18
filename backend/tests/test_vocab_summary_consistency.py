"""Số "Đến hạn hôm nay" của tab Từ vựng phải khớp số thẻ thật sự hiện ra (từ chưa duyệt bị ẩn thì không được đếm)."""
from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core import limits as limits_module
from app.core.config import get_settings
from app.models import User, VocabProgress
from app.services import week10

GLOSSES = {
    "water": {"pos": "n", "meaning_vi": "nước", "review_status": "approved"},
    "menu": {"pos": "n", "meaning_vi": "thực đơn", "review_status": "unreviewed"},
    # "family": không có nghĩa trong danh mục
}


@pytest.mark.parametrize("show_unreviewed", [False, True])
def test_vocab_due_count_matches_visible_due_cards(client, register_and_login, db_session, monkeypatch, show_unreviewed, topics_unreviewed):
    patched = get_settings().model_copy(update={"show_unreviewed_content": show_unreviewed, "show_unreviewed_content_adults": False})
    monkeypatch.setattr("app.services.week10.get_settings", lambda: patched)
    monkeypatch.setattr(week10, "load_vocab_glosses", lambda *a, **k: GLOSSES)
    email = f"vocab-count-{show_unreviewed}@example.com".lower()
    headers = register_and_login(email)
    user = db_session.scalar(select(User).where(User.email == email))
    past = limits_module.utcnow() - timedelta(hours=1)
    for w in ("water", "menu", "family"):
        db_session.add(VocabProgress(user_id=user.user_id, language_code="en", word=w, box=1, due_at=past))
    db_session.flush()

    due = client.get("/api/v1/vocab/due", headers=headers).json()
    summary = client.get("/api/v1/vocab/summary", headers=headers).json()
    words = sorted(c["word"] for c in (due["items"] if isinstance(due, dict) else due))
    assert summary["due_today"] == len(words)
    assert words == (["family", "menu", "water"] if show_unreviewed else ["water"])
    assert summary["total_started"] == 3  # số từ đã bắt đầu vẫn đếm đủ


def test_summary_reports_new_words_today_matching_daily_cap(client, register_and_login, db_session, monkeypatch):
    """Đủ hạn mức từ mới hôm nay → /vocab/new trống và summary.new_today == daily_new_limit (giao diện báo "đã học đủ")."""
    patched = get_settings().model_copy(update={"show_unreviewed_content": True})
    monkeypatch.setattr("app.services.week10.get_settings", lambda: patched)
    email = "vocab-cap@example.com"
    headers = register_and_login(email)
    user = db_session.scalar(select(User).where(User.email == email))
    user.profile.vocab_daily_new_limit = 2
    db_session.flush()
    assert client.get("/api/v1/vocab/summary", headers=headers).json()["new_today"] == 0
    for c in client.get("/api/v1/vocab/new", headers=headers).json()[:2]:
        assert client.post("/api/v1/vocab/review", headers=headers, json={"word": c["word"], "remembered": True}).status_code == 200
    summary = client.get("/api/v1/vocab/summary", headers=headers).json()
    assert summary["new_today"] == 2 and summary["daily_new_limit"] == 2
    assert client.get("/api/v1/vocab/new", headers=headers).json() == []
