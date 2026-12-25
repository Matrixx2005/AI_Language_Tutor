"""GET /chat/quota: chỉ đọc, chỉ số của chính mình, khớp đúng phép đếm dùng để chặn lượt hỏi."""
from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select

from app.api.deps import get_llm
from app.core import limits as limits_module
from app.llm.errors import LLMContentBlockedError, LLMProviderError
from app.llm.fake import Fail, FakeLLM
from app.llm.service import LLMService
from app.models import ChatMessageRow

QUOTA = "/api/v1/chat/quota"
SESSIONS = "/api/v1/chat/sessions"


@pytest.fixture
def fake_llm(client) -> FakeLLM:
    provider = FakeLLM(consumes_quota=True)
    service = LLMService(provider, model="fake-model", max_retries=0, sleep=lambda _: None)
    client.app.dependency_overrides[get_llm] = lambda: service
    return provider


def ask(client, headers, content="hi"):
    session_id = client.post(SESSIONS, headers=headers).json()["session_id"]
    return client.post(f"{SESSIONS}/{session_id}/messages", headers=headers, json={"content": content})


def quota(client, headers) -> dict:
    response = client.get(QUOTA, headers=headers)
    assert response.status_code == 200
    return response.json()


def test_requires_login_and_accepts_session_cookie(client, register_and_login):
    register_and_login()
    assert client.get(QUOTA).status_code == 200  # chỉ cookie phiên, không gửi header
    client.cookies.clear()
    assert client.get(QUOTA).status_code == 401


def test_remaining_drops_by_one_per_question_until_blocked(client, register_and_login, fake_llm, limited, db_session):
    limited(chat_user_per_day=2, chat_user_per_minute=0)
    headers = register_and_login()
    assert quota(client, headers).items() >= {"used": 0, "limit": 2, "remaining": 2}.items()
    assert ask(client, headers).status_code == 200
    assert quota(client, headers)["remaining"] == 1
    assert ask(client, headers).status_code == 200
    calls, rows = len(fake_llm.calls), db_session.scalar(select(func.count()).select_from(ChatMessageRow))
    assert quota(client, headers).items() >= {"used": 2, "limit": 2, "remaining": 0}.items()
    assert ask(client, headers).json()["error"]["code"] == "chat_daily_limit_reached"  # thẻ báo 0 đúng lúc máy chủ chặn
    # Đọc hạn mức không gọi LLM, không ghi gì.
    assert len(fake_llm.calls) == calls
    assert db_session.scalar(select(func.count()).select_from(ChatMessageRow)) == rows


def test_user_cannot_read_another_users_quota(client, register_and_login, fake_llm, limited):
    limited(chat_user_per_day=5, chat_user_per_minute=0)
    a = register_and_login("a@example.com")
    b = register_and_login("b@example.com")
    ask(client, b)
    ask(client, b)
    assert quota(client, a)["used"] == 0
    assert quota(client, b)["used"] == 2
    user_b = client.get("/api/v1/me", headers=b).json().get("user_id", "b")
    assert client.get(QUOTA, headers=a, params={"user_id": user_b}).status_code == 422  # không nhận tham số chọn người


def test_system_failures_do_not_use_quota_but_blocked_content_does(client, register_and_login, fake_llm, limited):
    limited(chat_user_per_day=5, chat_user_per_minute=0)
    headers = register_and_login()
    fake_llm.queue(Fail(LLMProviderError()), Fail(LLMContentBlockedError()))
    ask(client, headers)
    assert quota(client, headers)["used"] == 0
    ask(client, headers)
    assert quota(client, headers)["used"] == 1


def test_resets_at_vietnam_midnight_and_shape(client, register_and_login, monkeypatch):
    headers = register_and_login()
    monkeypatch.setattr(limits_module, "utcnow", lambda: datetime(2026, 11, 23, 16, 0, tzinfo=UTC))  # 23:00 giờ VN
    body = quota(client, headers)
    assert set(body) == {"used", "limit", "remaining", "resets_at"}
    assert datetime.fromisoformat(body["resets_at"]) == datetime(2026, 11, 23, 17, 0, tzinfo=UTC)


def test_disabled_daily_limit_returns_null(client, register_and_login, limited):
    limited(chat_user_per_day=0)
    body = quota(client, register_and_login())
    assert body["limit"] is None and body["remaining"] is None
