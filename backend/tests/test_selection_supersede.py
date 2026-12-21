"""Tuần 17 (Phần A — sau đăng ký): chống nhân đôi log chọn bài khi tải lại trang. 0 LLM, DB test, rollback sau mỗi test."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

from app.core import limits as limits_module
from app.models import ExerciseAttempt, SelectionEvent
from app.services import selection_log
from scripts import export_selection_log as xs
from tests.test_selection_log import API, _events, _setup


def _event(db, uid, ex, *, source="exercises_next", ago=timedelta(minutes=1), superseded=False, answered=False):
    now = limits_module.utcnow()
    ev = SelectionEvent(user_id=uid, language_code="en", created_at=now - ago, source=source, reason_code="practice",
                        exercise_id=ex.exercise_id if ex is not None else None, document_id=ex.document_id if ex is not None else None,
                        candidate_count=1, seed=0, superseded_at=now - ago / 2 if superseded else None,
                        answered_at=now - ago / 2 if answered else None)
    db.add(ev)
    db.flush()
    return ev


def _pick(db, uid, ex, source="exercises_next") -> bool:
    return selection_log.record_pick(db, user_id=uid, language_code="en", source=source, reason_code="practice",
                                     exercise_id=ex.exercise_id, document_id=ex.document_id, exercise_type="mcq", level_code="A1",
                                     mastery_at_pick=None, candidate_count=1, seed=1)


def test_five_reloads_leave_one_live_row_and_done_rate_is_honest(client, register_and_login, db_session, monkeypatch):
    headers, _, uid = _setup(client, register_and_login, db_session, monkeypatch, "sup-reload@example.com")
    ids = {client.get(f"{API}/exercises/next", headers=headers).json()["exercise_id"] for _ in range(5)}
    assert len(ids) == 1  # tải lại = cùng bài
    events = _events(db_session, uid)
    assert len(events) == 5
    assert [e.superseded_at is None for e in events] == [False, False, False, False, True]
    (ex_id,) = ids
    assert client.post(f"{API}/exercises/{ex_id}/attempts", headers=headers, json={"answer": {"text": "is"}}).status_code == 201
    events = _events(db_session, uid)
    linked = [e for e in events if e.attempt_id is not None]
    assert len(linked) == 1 and linked[0].superseded_at is None  # gắn vào dòng còn sống, không vào bản sao
    mine = [r for r in xs.collect(db_session, b"m") if r.user_hash == xs.hash_user(uid, b"m")]
    s = xs.summarize(mine)
    assert s["superseded_share"] == 0.8
    assert all(v["answered_rate"] == 1.0 for v in s["by_reason"].values())  # trước Tuần 17: 1/5


def test_other_users_rows_are_never_marked(client, register_and_login, db_session, monkeypatch):
    _, rows, uid_a = _setup(client, register_and_login, db_session, monkeypatch, "sup-a@example.com")
    _, _, uid_b = _setup(client, register_and_login, db_session, monkeypatch, "sup-b@example.com")
    theirs = _event(db_session, uid_b, rows[0])
    assert _pick(db_session, uid_a, rows[0])
    db_session.expire_all()
    assert db_session.get(SelectionEvent, theirs.event_id).superseded_at is None


def test_answered_and_already_submitted_rows_are_not_marked(client, register_and_login, db_session, monkeypatch):
    _, rows, uid = _setup(client, register_and_login, db_session, monkeypatch, "sup-done@example.com")
    answered = _event(db_session, uid, rows[0], answered=True)
    # Dòng chưa gắn được (ví dụ gắn lỗi) nhưng người học ĐÃ nộp bài đó sau lúc chọn → không phải bản sao do tải lại.
    submitted = _event(db_session, uid, rows[1], ago=timedelta(minutes=5))
    db_session.add(ExerciseAttempt(user_id=uid, exercise_id=rows[1].exercise_id, language_code="en", answer={"text": "is"},
                                   grading_status="graded", is_correct=True))
    db_session.flush()
    assert _pick(db_session, uid, rows[2])
    db_session.expire_all()
    assert db_session.get(SelectionEvent, answered.event_id).superseded_at is None
    assert db_session.get(SelectionEvent, submitted.event_id).superseded_at is None


def test_only_same_source_and_last_24h_are_marked(client, register_and_login, db_session, monkeypatch):
    _, rows, uid = _setup(client, register_and_login, db_session, monkeypatch, "sup-scope@example.com")
    other_source = _event(db_session, uid, rows[0], source="daily_plan")
    old = _event(db_session, uid, rows[0], ago=timedelta(hours=25))
    recent = _event(db_session, uid, rows[0])
    assert _pick(db_session, uid, rows[1])
    db_session.expire_all()
    assert db_session.get(SelectionEvent, other_source.event_id).superseded_at is None
    assert db_session.get(SelectionEvent, old.event_id).superseded_at is None
    assert db_session.get(SelectionEvent, recent.event_id).superseded_at is not None
    newest = _events(db_session, uid)[-1]
    assert newest.exercise_id == rows[1].exercise_id and newest.superseded_at is None


def test_link_prefers_live_row_but_uses_superseded_row_if_it_is_the_only_match(client, register_and_login, db_session,
                                                                               monkeypatch):
    headers, rows, uid = _setup(client, register_and_login, db_session, monkeypatch, "sup-link@example.com")
    live = _event(db_session, uid, rows[0], ago=timedelta(minutes=3))
    newer_but_replaced = _event(db_session, uid, rows[0], ago=timedelta(minutes=1), superseded=True)
    only_replaced = _event(db_session, uid, rows[1], superseded=True)
    for ex in rows[:2]:
        r = client.post(f"{API}/exercises/{ex.exercise_id}/attempts", headers=headers, json={"answer": {"text": "is"}})
        assert r.status_code == 201
    db_session.expire_all()
    assert db_session.get(SelectionEvent, live.event_id).attempt_id is not None
    assert db_session.get(SelectionEvent, newer_but_replaced.event_id).attempt_id is None
    got = db_session.get(SelectionEvent, only_replaced.event_id)
    assert got.attempt_id is not None and got.superseded_at is not None  # vẫn giữ dấu; báo cáo tính là "được làm"


def test_supersede_failure_does_not_break_pick(client, register_and_login, db_session, monkeypatch):
    headers, _, uid = _setup(client, register_and_login, db_session, monkeypatch, "sup-fail@example.com")

    def boom(*a, **k):
        raise RuntimeError("hỏng")

    monkeypatch.setattr(selection_log, "supersede_older", boom)
    r = client.get(f"{API}/exercises/next", headers=headers)
    assert r.status_code == 200 and r.json()["exercise_id"]
    assert _events(db_session, uid) == []  # cả dòng mới cũng không ghi (cùng SAVEPOINT), nhưng chọn bài vẫn chạy
