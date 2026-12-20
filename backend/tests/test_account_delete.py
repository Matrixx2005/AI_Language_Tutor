"""Tuần 8: POST /account/delete — xóa tài khoản và toàn bộ dữ liệu của CHÍNH người dùng, giữ sổ llm_usage (bỏ liên kết)."""
import logging

import pytest
from sqlalchemy import func, select

from app.api.deps import get_llm
from app.core.languages import get_language_config
from app.exercises.validators import content_hash
from app.llm.fake import FakeLLM, Reply
from app.llm.service import LLMService
from app.llm.usage import record_usage
from app.models import (
    ChatMessageRow,
    ChatSession,
    ErrorEvent,
    Exercise,
    ExerciseAttempt,
    Feedback,
    LearnerProfile,
    LlmUsage,
    PlacementResult,
    ReviewItem,
    TopicMastery,
    User,
)

API = "/api/v1"
CFG = get_language_config("en")
PASSWORD = "mat-khau-an-toan"
USER_TABLES = (ErrorEvent, ReviewItem, TopicMastery, ExerciseAttempt, PlacementResult, Feedback, ChatSession, LearnerProfile)


@pytest.fixture
def mcq(client, db_session):
    payload = {"question": "I have ___ apple.", "options": ["a", "an"]}
    ex = Exercise(language_code="en", level_code="A1", exercise_type="mcq", document_id="gram-en-a1-articles-003", topic="articles",
                  error_type="article", prompt_payload=payload, answer_key={"answer": "an"}, explanation="e",
                  content_hash=content_hash("en", "mcq", payload, CFG), validation_status="validated")
    db_session.add(ex)
    db_session.flush()
    service = LLMService(FakeLLM(default=Reply("Dùng an [1].")), model="fake-model", max_retries=0, sleep=lambda _: None)
    client.app.dependency_overrides[get_llm] = lambda: service
    return ex


def _user_id(db, email):
    return db.scalar(select(User.user_id).where(User.email == email))


def _fill_learning_data(client, db, headers, exercise, email):
    """Tạo dữ liệu ở mọi bảng thuộc người dùng: bài làm sai (lỗi, ôn tập, thành thạo), chat, phản hồi, placement, llm_usage."""
    attempt = client.post(f"{API}/exercises/{exercise.exercise_id}/attempts", headers=headers, json={"answer": {"text": "a"}}).json()
    sid = client.post(f"{API}/chat/sessions", headers=headers).json()["session_id"]
    client.post(f"{API}/chat/sessions/{sid}/messages", headers=headers, json={"content": "a hay an?"})
    assert client.post(f"{API}/feedback", headers=headers, json={"target_type": "exercise_attempt", "target_id": attempt["attempt_id"],
                                                                 "rating": "down"}).status_code == 200
    uid = _user_id(db, email)
    db.add(PlacementResult(user_id=uid, question_set="test", question_ids=[]))
    record_usage(db, purpose="chat", status="ok", model_id="m-account-test", user_id=uid, language_code="en")
    db.flush()
    return uid


def _rows(db, uid):
    counts = {m.__tablename__: db.scalar(select(func.count()).select_from(m).where(m.user_id == uid)) for m in USER_TABLES}
    counts["chat_messages"] = db.scalar(select(func.count()).select_from(ChatMessageRow).join(ChatSession).where(ChatSession.user_id == uid))
    counts["users"] = db.scalar(select(func.count()).select_from(User).where(User.user_id == uid))
    return counts


def test_delete_account_removes_all_own_data_and_keeps_others(client, db_session, register_and_login, mcq):
    alice, bob = register_and_login("alice8@example.com"), register_and_login("bob8@example.com")
    alice_id = _fill_learning_data(client, db_session, alice, mcq, "alice8@example.com")
    bob_id = _fill_learning_data(client, db_session, bob, mcq, "bob8@example.com")
    before = _rows(db_session, alice_id)
    assert all(before[t] >= 1 for t in before), before  # dữ liệu có ở mọi bảng thì test mới có ý nghĩa

    r = client.post(f"{API}/account/delete", headers=alice, json={"password": PASSWORD})
    assert r.status_code == 204 and r.content == b""

    assert all(v == 0 for v in _rows(db_session, alice_id).values())
    # Sổ hạn mức giữ nguyên, chỉ bỏ liên kết người dùng.
    usage = db_session.scalars(select(LlmUsage).where(LlmUsage.model_id == "m-account-test")).all()
    assert len(usage) == 2 and {u.user_id for u in usage} == {None, bob_id}
    # Bài tập dùng chung không bị xóa; dữ liệu của Bob còn nguyên.
    assert db_session.get(Exercise, mcq.exercise_id) is not None
    assert _rows(db_session, bob_id) == before
    assert len(client.get(f"{API}/exercises/history", headers=bob).json()) == 1
    # Token cũ hết hiệu lực; không đăng nhập lại được; email đăng ký lại được (tài khoản mới, trống).
    assert client.get(f"{API}/profile/me", headers=alice).status_code == 401
    assert client.post(f"{API}/auth/login", json={"email": "alice8@example.com", "password": PASSWORD}).status_code == 401
    fresh = register_and_login("alice8@example.com")
    assert client.get(f"{API}/exercises/history", headers=fresh).json() == []


def test_delete_account_removes_ai_labels_of_own_attempts_only(client, db_session, register_and_login, mcq):
    """Bước 7 (sau đăng ký): nhãn Jev gắn với bài làm là dữ liệu của người học → xóa theo tài khoản.
    Nhãn của bài tập dùng chung và của người khác giữ nguyên."""
    from app.services import ai_labels

    def label(kind, target_id, value):
        return ai_labels.record(db_session, target_kind=kind, target_id=target_id, kind="error_type" if kind == "attempt" else "level",
                                value=value, probability=0.5, model="jev-1.16.0").label_id

    alice, bob = register_and_login("alice9@example.com"), register_and_login("bob9@example.com")
    ids = {}
    for name, headers in (("alice", alice), ("bob", bob)):
        attempt = client.post(f"{API}/exercises/{mcq.exercise_id}/attempts", headers=headers, json={"answer": {"text": "a"}}).json()
        ids[name] = label("attempt", attempt["attempt_id"], "article")
    ids["exercise"] = label("exercise", mcq.exercise_id, "A1")

    assert client.post(f"{API}/account/delete", headers=alice, json={"password": PASSWORD}).status_code == 204
    from app.models import AiLabel
    left = set(db_session.scalars(select(AiLabel.label_id).where(AiLabel.label_id.in_(ids.values()))))
    assert left == {ids["bob"], ids["exercise"]}


def test_wrong_password_is_403_and_deletes_nothing(client, db_session, register_and_login, mcq):
    h = register_and_login("wrong8@example.com")
    uid = _fill_learning_data(client, db_session, h, mcq, "wrong8@example.com")
    before = _rows(db_session, uid)
    r = client.post(f"{API}/account/delete", headers=h, json={"password": "khong-dung-mat-khau"})
    # 403 chứ không phải 401: giao diện không tự đăng xuất khi người dùng gõ nhầm.
    assert r.status_code == 403 and r.json()["error"]["code"] == "password_incorrect"
    assert _rows(db_session, uid) == before
    assert client.get(f"{API}/profile/me", headers=h).status_code == 200


def test_wrong_passwords_share_login_lockout(client, register_and_login, limited):
    limited(auth_login_fails_per_email=2)
    h = register_and_login("lock8@example.com")
    for _ in range(2):
        assert client.post(f"{API}/account/delete", headers=h, json={"password": "sai-mat-khau"}).status_code == 403
    r = client.post(f"{API}/account/delete", headers=h, json={"password": PASSWORD})  # đúng nhưng đã bị khóa
    assert r.status_code == 429 and r.json()["error"]["code"] == "auth_rate_limited" and r.headers["Retry-After"]
    # Bộ đếm dùng chung với đăng nhập: đăng nhập cũng đang bị khóa.
    assert client.post(f"{API}/auth/login", json={"email": "lock8@example.com", "password": PASSWORD}).status_code == 429


@pytest.mark.parametrize("body", [{}, {"password": ""}, {"password": "x" * 129}, {"password": PASSWORD, "email": "a@b.vn"}])
def test_invalid_body_is_422(client, register_and_login, body):
    h = register_and_login("body8@example.com")
    assert client.post(f"{API}/account/delete", headers=h, json=body).status_code == 422


def test_requires_login(client):
    assert client.post(f"{API}/account/delete", json={"password": PASSWORD}).status_code == 401


def test_delete_commits_the_transaction(client, db_session, register_and_login, monkeypatch):
    """get_db không tự commit: thiếu session.commit() thì lệnh xóa bị rollback ở môi trường thật.
    DB test dùng savepoint nên đọc lại vẫn thấy 'đã xóa' — phải kiểm tra trực tiếp là có commit."""
    h = register_and_login("commit8@example.com")
    calls = []
    original = db_session.commit
    monkeypatch.setattr(db_session, "commit", lambda: (calls.append(1), original())[1])
    assert client.post(f"{API}/account/delete", headers=h, json={"password": PASSWORD}).status_code == 204
    assert calls, "delete_account phải commit"


def test_logs_do_not_contain_email_or_password(client, register_and_login, caplog):
    h = register_and_login("log8@example.com")
    with caplog.at_level(logging.DEBUG):
        client.post(f"{API}/account/delete", headers=h, json={"password": "sai-mat-khau"})
        assert client.post(f"{API}/account/delete", headers=h, json={"password": PASSWORD}).status_code == 204
    assert "account_deleted" in caplog.text
    assert "log8@example.com" not in caplog.text and PASSWORD not in caplog.text and "sai-mat-khau" not in caplog.text
