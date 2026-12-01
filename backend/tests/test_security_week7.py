"""Tuần 7B — B5/B6: truy cập chéo tài khoản cho MỌI route Tuần 5–7, chưa đăng nhập → 401, tiêu đề bảo mật,
log không chứa nội dung người học, phản hồi 👍/👎 (owner check, giới hạn tốc độ, che dữ liệu cá nhân)."""
import json
import logging
import uuid

import pytest

from app.api.deps import get_llm
from app.api.routes.exercises import get_grader_llm
from app.core.languages import get_language_config
from app.exercises.validators import content_hash
from app.llm.errors import LLMTimeoutError
from app.llm.fake import Fail, FakeLLM, Reply
from app.llm.service import LLMService
from app.models import Exercise
from app.services.feedback import redact

API = "/api/v1"
CFG = get_language_config("en")
SECRET_TEXT = "Bí-mật-nội-dung-người-học-7731"


@pytest.fixture
def setup(client, db_session):
    def add(t, payload, key):
        ex = Exercise(language_code="en", level_code="A1", exercise_type=t, document_id="gram-en-a1-articles-003", topic="t", error_type="article",
                      prompt_payload=payload, answer_key=key, explanation="e", content_hash=content_hash("en", t, payload, CFG),
                      validation_status="validated")
        db_session.add(ex)
        db_session.flush()
        return ex
    mcq = add("mcq", {"question": "I have ___ apple.", "options": ["a", "an"]}, {"answer": "an"})
    tr = add("translate_vi_en", {"source_vi": "Tôi có một quả táo."}, {"reference": "I have an apple.", "rubric": ["an"]})
    provider = FakeLLM(default=Reply("Dùng an [1]."))
    service = LLMService(provider, model="fake-model", max_retries=0, sleep=lambda _: None)
    client.app.dependency_overrides[get_llm] = lambda: service
    client.app.dependency_overrides[get_grader_llm] = lambda: service
    return mcq, tr, provider


def test_every_week5_to_7_route_is_owner_scoped(client, register_and_login, setup):
    mcq, tr, provider = setup
    alice, bob = register_and_login("alice7@example.com"), register_and_login("bob7@example.com")
    wrong = client.post(f"{API}/exercises/{mcq.exercise_id}/attempts", headers=alice, json={"answer": {"text": "a"}}).json()
    provider.queue(Fail(LLMTimeoutError()))
    pending_id = client.post(f"{API}/exercises/{tr.exercise_id}/attempts", headers=alice,
                             json={"answer": {"text": "I has apple"}}).json()["error"]["details"][0]["attempt_id"]
    sid = client.post(f"{API}/chat/sessions", headers=alice).json()["session_id"]
    msg = client.post(f"{API}/chat/sessions/{sid}/messages", headers=alice, json={"content": "a hay an?"}).json()["assistant_message"]

    # Bob không thấy/không chạm được gì của Alice.
    assert client.get(f"{API}/exercises/history", headers=bob).json() == []
    assert client.post(f"{API}/exercises/attempts/{pending_id}/regrade", headers=bob).status_code == 404
    assert client.get(f"{API}/review/due", headers=bob).json() == []
    assert client.get(f"{API}/review/summary", headers=bob).json()["active"] == 0
    dash = client.get(f"{API}/dashboard", headers=bob).json()
    assert dash["total_attempts"] == 0 and dash["recent_attempts"] == [] and dash["top_errors"] == []
    assert client.get(f"{API}/errors/summary", headers=bob).json()["attempts"] == 0
    assert client.post(f"{API}/learning/level-up", headers=bob).status_code == 409
    other_chat = client.post(f"{API}/chat/sessions", headers=bob).json()["session_id"]
    assert client.post(f"{API}/chat/sessions/{other_chat}/messages", headers=bob,
                       json={"content": "x", "attempt_id": wrong["attempt_id"]}).status_code == 404
    for target_type, target_id in (("chat_message", msg["message_id"]), ("exercise_attempt", wrong["attempt_id"])):
        r = client.post(f"{API}/feedback", headers=bob, json={"target_type": target_type, "target_id": target_id, "rating": "down"})
        assert r.status_code == 404
    assert client.get(f"{API}/exercises/admin/queue", headers=bob).status_code == 404
    # Alice vẫn thấy dữ liệu của mình.
    assert len(client.get(f"{API}/exercises/history", headers=alice).json()) == 2


@pytest.mark.parametrize("method,path", [
    ("GET", "/exercises/next"), ("GET", "/exercises/history"), ("POST", f"/exercises/{uuid.uuid4()}/attempts"),
    ("POST", f"/exercises/attempts/{uuid.uuid4()}/regrade"), ("GET", "/review/due"), ("GET", "/review/summary"), ("GET", "/dashboard"),
    ("GET", "/errors/summary"), ("POST", "/learning/level-up"), ("POST", "/feedback"), ("GET", "/chat/sessions"),
])
def test_routes_require_login(client, method, path):
    assert client.request(method, f"{API}{path}", json={}).status_code == 401


def test_security_headers(client):
    r = client.get(f"{API}/languages/en")
    assert r.headers["X-Content-Type-Options"] == "nosniff" and r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["Referrer-Policy"] == "no-referrer" and "default-src 'none'" in r.headers["Content-Security-Policy"]
    assert r.headers["Cache-Control"] == "no-store"
    assert "Content-Security-Policy" not in client.get("/docs").headers  # Swagger cần script CDN


def test_logs_never_contain_learner_content(client, register_and_login, setup, caplog):
    mcq, tr, provider = setup
    h = register_and_login("logs7@example.com")
    with caplog.at_level(logging.DEBUG):
        client.post(f"{API}/exercises/{mcq.exercise_id}/attempts", headers=h, json={"answer": {"text": SECRET_TEXT}})
        provider.queue(Reply(json.dumps({"verdict": "incorrect", "score": 0, "errors": [], "feedback_vi": SECRET_TEXT})))
        att = client.post(f"{API}/exercises/{tr.exercise_id}/attempts", headers=h, json={"answer": {"text": SECRET_TEXT}}).json()
        sid = client.post(f"{API}/chat/sessions", headers=h).json()["session_id"]
        client.post(f"{API}/chat/sessions/{sid}/messages", headers=h, json={"content": SECRET_TEXT})
        client.post(f"{API}/feedback", headers=h, json={"target_type": "exercise_attempt", "target_id": att["attempt_id"],
                                                        "rating": "down", "comment": SECRET_TEXT})
    assert SECRET_TEXT not in caplog.text
    assert "logs7@example.com" not in caplog.text


def test_feedback_upsert_redaction_and_rate_limit(client, register_and_login, setup, limited):
    mcq, _, _ = setup
    limited(feedback_per_minute=2)
    h = register_and_login("fb7@example.com")
    att = client.post(f"{API}/exercises/{mcq.exercise_id}/attempts", headers=h, json={"answer": {"text": "an"}}).json()
    body = {"target_type": "exercise_attempt", "target_id": att["attempt_id"], "rating": "up",
            "comment": "Hay! Liên hệ mình qua a.b@gmail.com hoặc 0912 345 678"}
    first = client.post(f"{API}/feedback", headers=h, json=body).json()
    assert first["exercise_type"] == "mcq" and "gmail" not in first["comment"] and "0912" not in first["comment"]
    second = client.post(f"{API}/feedback", headers=h, json={**body, "rating": "down", "comment": None}).json()
    assert second["feedback_id"] == first["feedback_id"] and second["rating"] == "down"  # cập nhật, không tạo bản mới
    third = client.post(f"{API}/feedback", headers=h, json=body)
    assert third.status_code == 429 and third.json()["error"]["code"] == "feedback_rate_limited" and third.headers["Retry-After"]
    bad = client.post(f"{API}/feedback", headers=h, json={**body, "rating": "meh"})
    assert bad.status_code == 422
    assert client.post(f"{API}/feedback", headers=h, json={**body, "comment": "x" * 301}).status_code == 422


def test_chat_feedback_records_rag_mode(client, register_and_login, setup):
    h = register_and_login("fbchat7@example.com")
    sid = client.post(f"{API}/chat/sessions", headers=h).json()["session_id"]
    turn = client.post(f"{API}/chat/sessions/{sid}/messages", headers=h, json={"content": "a/an?", "rag_mode": "llm_only"}).json()
    r = client.post(f"{API}/feedback", headers=h, json={"target_type": "chat_message", "target_id": turn["assistant_message"]["message_id"],
                                                        "rating": "up"}).json()
    assert r["rag_mode"] == "llm_only"
    # Tin của chính người dùng (role=user) không nhận phản hồi
    assert client.post(f"{API}/feedback", headers=h, json={"target_type": "chat_message", "target_id": turn["user_message"]["message_id"],
                                                           "rating": "up"}).status_code == 404


def test_redact_pure():
    assert redact(None) is None and redact("   ") is None
    assert redact("mail x@y.vn, sđt +84 912-345-678") == "mail [email đã ẩn], sđt [số đã ẩn]"
    assert redact("Lớp 3A có 25 bạn") == "Lớp 3A có 25 bạn"  # số ngắn giữ nguyên
    assert len(redact("a" * 500)) == 300
