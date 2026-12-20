"""Tuần 15 (Phần A — sau đăng ký): log quyết định chọn bài. 0 LLM, DB test (ai_language_tutor_test), rollback sau mỗi test."""
from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import func, select

from app.core import limits as limits_module
from app.core.config import get_settings
from app.models import Exercise, ExerciseAttempt, SelectionEvent, User
from app.services import selection_log

API = "/api/v1"
PASSWORD = "mat-khau-an-toan"


def _only_approved(monkeypatch) -> None:
    patched = get_settings().model_copy(update={"show_unreviewed_exercises": False})
    for mod in ("app.services.learning", "app.services.exercises"):
        monkeypatch.setattr(f"{mod}.get_settings", lambda: patched)


def _ex(tag: str, doc: str = "gram-en-a1-be-001") -> Exercise:
    return Exercise(
        language_code="en", level_code="A1", exercise_type="mcq", document_id=doc, topic="Verb to be", error_type="verb_form",
        prompt_payload={"question": f"She ___ happy ({tag}).", "options": ["is", "are", "am", "be"]},
        answer_key={"answer": "is"}, explanation="She đi với is.",
        content_hash=f"sel-{tag}-{uuid.uuid4().hex[:8]}", validation_status="validated", review_status="approved",
    )


def _uid(db, email: str) -> uuid.UUID:
    return db.scalar(select(User.user_id).where(User.email == email))


def _events(db, uid) -> list[SelectionEvent]:
    db.expire_all()
    return list(db.scalars(select(SelectionEvent).where(SelectionEvent.user_id == uid).order_by(SelectionEvent.created_at)))


def _setup(client, register_and_login, db_session, monkeypatch, email: str, n: int = 3):
    _only_approved(monkeypatch)
    headers = register_and_login(email, PASSWORD)
    rows = [_ex(f"{email[:4]}{i}") for i in range(n)]
    db_session.add_all(rows)
    db_session.flush()
    return headers, rows, _uid(db_session, email)


# ---------- A2: mỗi lần chọn ghi đúng một dòng ----------


def test_each_next_call_writes_exactly_one_event(client, register_and_login, db_session, monkeypatch):
    headers, rows, uid = _setup(client, register_and_login, db_session, monkeypatch, "sel-one@example.com")
    for k in range(1, 4):
        r = client.get(f"{API}/exercises/next", headers=headers)
        assert r.status_code == 200
        events = _events(db_session, uid)
        assert len(events) == k
    ev = events[-1]
    body = r.json()
    assert str(ev.exercise_id) == body["exercise_id"]
    assert ev.source == "exercises_next" and ev.reason_code == body["reason"]["code"]
    assert ev.document_id == "gram-en-a1-be-001" and ev.exercise_type == "mcq" and ev.level_code == "A1"
    assert ev.candidate_count == len(rows) and isinstance(ev.seed, int)
    assert ev.mastery_at_pick is None  # chưa làm chủ đề này → không bịa mastery
    assert ev.attempt_id is None and ev.answered_at is None


def test_mastery_at_pick_is_decayed_topic_mastery(client, register_and_login, db_session, monkeypatch):
    headers, _, uid = _setup(client, register_and_login, db_session, monkeypatch, "sel-mastery@example.com")
    first = client.get(f"{API}/exercises/next", headers=headers).json()["exercise_id"]
    assert client.post(f"{API}/exercises/{first}/attempts", headers=headers, json={"answer": {"text": "is"}}).status_code == 201
    client.get(f"{API}/exercises/next", headers=headers)
    ev = _events(db_session, uid)[-1]
    from app.models import TopicMastery
    tm = db_session.scalar(select(TopicMastery).where(TopicMastery.user_id == uid))
    assert ev.mastery_at_pick is not None and abs(ev.mastery_at_pick - tm.mastery) < 1e-3


def test_no_event_when_nothing_is_picked(client, register_and_login, monkeypatch, db_session):
    _only_approved(monkeypatch)
    headers = register_and_login("sel-none@example.com", PASSWORD)
    assert client.get(f"{API}/exercises/next", headers=headers).status_code == 404
    assert _events(db_session, _uid(db_session, "sel-none@example.com")) == []


# ---------- A4: log hỏng không làm hỏng chọn bài / nộp bài ----------


def test_logging_failure_does_not_break_next(client, register_and_login, db_session, monkeypatch):
    headers, _, uid = _setup(client, register_and_login, db_session, monkeypatch, "sel-fail@example.com")

    def boom(**_kw):
        raise RuntimeError("log hỏng")

    monkeypatch.setattr(selection_log, "SelectionEvent", boom)
    r = client.get(f"{API}/exercises/next", headers=headers)
    assert r.status_code == 200 and r.json()["exercise_id"]
    assert _events(db_session, uid) == []


def test_db_error_inside_log_keeps_session_usable(db_session, register_and_login, client):
    register_and_login("sel-dberr@example.com", PASSWORD)
    uid = _uid(db_session, "sel-dberr@example.com")
    ok = selection_log.record_pick(db_session, user_id=uid, language_code="en", source="exercises_next", reason_code="practice",
                                   exercise_id=None, document_id=None, exercise_type=None, level_code=None,
                                   mastery_at_pick=None, candidate_count=-1, seed=1)  # vi phạm CHECK → lỗi DB thật
    assert ok is False
    assert db_session.scalar(select(func.count()).select_from(User).where(User.user_id == uid)) == 1  # phiên vẫn dùng được


def test_link_failure_does_not_break_submit(client, register_and_login, db_session, monkeypatch):
    headers, _, uid = _setup(client, register_and_login, db_session, monkeypatch, "sel-linkfail@example.com")
    ex_id = client.get(f"{API}/exercises/next", headers=headers).json()["exercise_id"]

    def boom(*_a, **_kw):
        raise RuntimeError("log hỏng")

    monkeypatch.setattr(selection_log, "select", boom)
    r = client.post(f"{API}/exercises/{ex_id}/attempts", headers=headers, json={"answer": {"text": "is"}})
    assert r.status_code == 201 and r.json()["is_correct"] is True
    assert db_session.scalar(select(func.count()).select_from(ExerciseAttempt).where(ExerciseAttempt.user_id == uid)) == 1


# ---------- A3: gắn bài nộp vào lần chọn ----------


def test_submit_links_attempt_to_latest_unanswered_event(client, register_and_login, db_session, monkeypatch):
    headers, _, uid = _setup(client, register_and_login, db_session, monkeypatch, "sel-link@example.com", n=1)
    ex_id = client.get(f"{API}/exercises/next", headers=headers).json()["exercise_id"]
    client.get(f"{API}/exercises/next", headers=headers)  # chọn lại cùng bài (chỉ có 1 bài) → 2 sự kiện chưa trả lời
    r = client.post(f"{API}/exercises/{ex_id}/attempts", headers=headers, json={"answer": {"text": "are"}})
    assert r.status_code == 201
    older, newer = _events(db_session, uid)
    assert str(newer.attempt_id) == r.json()["attempt_id"] and newer.answered_at is not None
    assert older.attempt_id is None  # chỉ gắn vào sự kiện MỚI NHẤT


def test_submit_never_links_to_another_users_event(client, register_and_login, db_session, monkeypatch):
    headers_a, rows, uid_a = _setup(client, register_and_login, db_session, monkeypatch, "sel-alice@example.com", n=1)
    ex_id = client.get(f"{API}/exercises/next", headers=headers_a).json()["exercise_id"]
    headers_b = register_and_login("sel-bob@example.com", PASSWORD)
    uid_b = _uid(db_session, "sel-bob@example.com")
    assert client.post(f"{API}/exercises/{ex_id}/attempts", headers=headers_b, json={"answer": {"text": "is"}}).status_code == 201
    (ev_a,) = _events(db_session, uid_a)
    assert ev_a.attempt_id is None and ev_a.answered_at is None  # bài của Bob không gắn vào log của Alice
    assert _events(db_session, uid_b) == []


def test_event_older_than_24h_is_not_linked(client, register_and_login, db_session, monkeypatch):
    headers, _, uid = _setup(client, register_and_login, db_session, monkeypatch, "sel-old@example.com", n=1)
    ex_id = client.get(f"{API}/exercises/next", headers=headers).json()["exercise_id"]
    (ev,) = _events(db_session, uid)
    ev.created_at = limits_module.utcnow() - timedelta(hours=25)
    db_session.flush()
    assert client.post(f"{API}/exercises/{ex_id}/attempts", headers=headers, json={"answer": {"text": "is"}}).status_code == 201
    (ev,) = _events(db_session, uid)
    assert ev.attempt_id is None


def test_submit_without_any_pick_is_fine(client, register_and_login, db_session, monkeypatch):
    headers, rows, uid = _setup(client, register_and_login, db_session, monkeypatch, "sel-direct@example.com", n=1)
    r = client.post(f"{API}/exercises/{rows[0].exercise_id}/attempts", headers=headers, json={"answer": {"text": "is"}})
    assert r.status_code == 201 and _events(db_session, uid) == []


def test_retry_flow_links_only_first_submission(client, register_and_login, db_session, monkeypatch):
    headers, _, uid = _setup(client, register_and_login, db_session, monkeypatch, "sel-retry@example.com", n=1)
    ex_id = client.get(f"{API}/exercises/next", headers=headers).json()["exercise_id"]
    r1 = client.post(f"{API}/exercises/{ex_id}/retry-attempt", headers=headers, json={"answer": {"text": "are"}, "attempt_index": 1})
    r2 = client.post(f"{API}/exercises/{ex_id}/retry-attempt", headers=headers, json={"answer": {"text": "is"}, "attempt_index": 2})
    assert r1.status_code == r2.status_code == 201
    (ev,) = _events(db_session, uid)
    assert str(ev.attempt_id) == r1.json()["attempt_id"]


# ---------- A5: xóa tài khoản, xuất dữ liệu, quyền sở hữu ----------


def test_export_contains_only_own_selection_events(client, register_and_login, db_session, monkeypatch):
    headers_a, _, _ = _setup(client, register_and_login, db_session, monkeypatch, "sel-exp-a@example.com", n=2)
    headers_b = register_and_login("sel-exp-b@example.com", PASSWORD)
    client.get(f"{API}/exercises/next", headers=headers_a)
    client.get(f"{API}/exercises/next", headers=headers_b)
    client.get(f"{API}/exercises/next", headers=headers_b)
    exp_a = client.get(f"{API}/account/export", headers=headers_a).json()
    exp_b = client.get(f"{API}/account/export", headers=headers_b).json()
    assert len(exp_a["selection_events"]) == 1 and len(exp_b["selection_events"]) == 2
    row = exp_a["selection_events"][0]
    assert row["source"] == "exercises_next" and "user_id" not in row and "seed" not in row


def test_account_delete_removes_selection_events(client, register_and_login, db_session, monkeypatch):
    headers_a, _, uid_a = _setup(client, register_and_login, db_session, monkeypatch, "sel-del-a@example.com", n=1)
    headers_b = register_and_login("sel-del-b@example.com", PASSWORD)
    uid_b = _uid(db_session, "sel-del-b@example.com")
    ex_id = client.get(f"{API}/exercises/next", headers=headers_a).json()["exercise_id"]
    client.post(f"{API}/exercises/{ex_id}/attempts", headers=headers_a, json={"answer": {"text": "is"}})  # có attempt_id gắn kèm
    client.get(f"{API}/exercises/next", headers=headers_a)
    client.get(f"{API}/exercises/next", headers=headers_b)
    assert client.post(f"{API}/account/delete", headers=headers_a, json={"password": PASSWORD}).status_code == 204
    assert _events(db_session, uid_a) == []
    assert len(_events(db_session, uid_b)) == 1  # dữ liệu người khác giữ nguyên
