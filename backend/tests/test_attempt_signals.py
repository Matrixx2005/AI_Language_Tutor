"""Tuần 15 (Phần B — sau đăng ký): tín hiệu làm bài — thời gian tính PHÍA MÁY CHỦ, mức gợi ý suy từ attempt_index. 0 LLM."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core import limits as limits_module
from app.models import ExerciseAttempt, SelectionEvent
from app.services import selection_log
from tests.test_selection_log import API, _events, _setup


def test_elapsed_signal_pure():
    t0 = datetime(2026, 12, 21, 8, 0, tzinfo=timezone.utc)
    assert selection_log.elapsed_signal(t0, t0 + timedelta(seconds=42)) == (42_000, False)
    assert selection_log.elapsed_signal(t0, t0 + timedelta(minutes=10)) == (600_000, False)
    assert selection_log.elapsed_signal(t0, t0 + timedelta(minutes=10, milliseconds=1)) == (600_000, True)
    assert selection_log.elapsed_signal(t0, t0 + timedelta(hours=3)) == (600_000, True)
    assert selection_log.elapsed_signal(t0, t0 - timedelta(seconds=5)) == (0, False)  # đồng hồ lệch → không âm


def test_hint_level_shown_from_attempt_index():
    assert [selection_log.hint_level_shown(i) for i in (None, 1, 2, 3, 9)] == [0, 0, 1, 2, 2]


def _pick_and_age(client, db_session, headers, uid, age: timedelta) -> str:
    ex_id = client.get(f"{API}/exercises/next", headers=headers).json()["exercise_id"]
    (ev,) = _events(db_session, uid)
    ev.created_at = limits_module.utcnow() - age
    db_session.flush()
    return ex_id


def _attempt(db_session, attempt_id: str) -> ExerciseAttempt:
    db_session.expire_all()
    return db_session.scalar(select(ExerciseAttempt).where(ExerciseAttempt.attempt_id == attempt_id))


def test_elapsed_is_computed_server_side(client, register_and_login, db_session, monkeypatch):
    headers, _, uid = _setup(client, register_and_login, db_session, monkeypatch, "sig-elapsed@example.com", n=1)
    ex_id = _pick_and_age(client, db_session, headers, uid, timedelta(seconds=30))
    r = client.post(f"{API}/exercises/{ex_id}/attempts", headers=headers, json={"answer": {"text": "is"}})
    a = _attempt(db_session, r.json()["attempt_id"])
    assert 30_000 <= a.elapsed_ms < 40_000 and a.elapsed_capped is False


def test_elapsed_is_capped_at_ten_minutes(client, register_and_login, db_session, monkeypatch):
    headers, _, uid = _setup(client, register_and_login, db_session, monkeypatch, "sig-cap@example.com", n=1)
    ex_id = _pick_and_age(client, db_session, headers, uid, timedelta(minutes=45))
    r = client.post(f"{API}/exercises/{ex_id}/attempts", headers=headers, json={"answer": {"text": "is"}})
    a = _attempt(db_session, r.json()["attempt_id"])
    assert a.elapsed_ms == 600_000 and a.elapsed_capped is True


def test_elapsed_is_null_without_matching_pick(client, register_and_login, db_session, monkeypatch):
    headers, rows, _ = _setup(client, register_and_login, db_session, monkeypatch, "sig-null@example.com", n=1)
    r = client.post(f"{API}/exercises/{rows[0].exercise_id}/attempts", headers=headers, json={"answer": {"text": "is"}})
    a = _attempt(db_session, r.json()["attempt_id"])
    assert a.elapsed_ms is None and a.elapsed_capped is False


def test_browser_supplied_time_is_rejected_not_trusted(client, register_and_login, db_session, monkeypatch):
    headers, _, uid = _setup(client, register_and_login, db_session, monkeypatch, "sig-browser@example.com", n=1)
    ex_id = _pick_and_age(client, db_session, headers, uid, timedelta(seconds=20))
    for path, extra in ((f"{API}/exercises/{ex_id}/attempts", {}), (f"{API}/exercises/{ex_id}/retry-attempt", {"attempt_index": 1})):
        r = client.post(path, headers=headers, json={"answer": {"text": "is"}, "elapsed_ms": 1, **extra})
        assert r.status_code == 422  # extra=forbid: trình duyệt không gửi được thời gian
    r = client.post(f"{API}/exercises/{ex_id}/attempts", headers=headers, json={"answer": {"text": "is", "elapsed_ms": 1}})
    assert r.status_code == 422  # AnswerIn cũng extra=forbid
    r = client.post(f"{API}/exercises/{ex_id}/attempts", headers=headers, json={"answer": {"text": "is"}})
    assert r.status_code == 201 and _attempt(db_session, r.json()["attempt_id"]).elapsed_ms >= 20_000  # máy chủ tự tính


def test_elapsed_belongs_to_the_submitting_user_only(client, register_and_login, db_session, monkeypatch):
    headers_a, _, uid_a = _setup(client, register_and_login, db_session, monkeypatch, "sig-a@example.com", n=1)
    ex_id = _pick_and_age(client, db_session, headers_a, uid_a, timedelta(seconds=50))
    headers_b = register_and_login("sig-b@example.com", "mat-khau-an-toan")
    r = client.post(f"{API}/exercises/{ex_id}/attempts", headers=headers_b, json={"answer": {"text": "is"}})
    assert _attempt(db_session, r.json()["attempt_id"]).elapsed_ms is None
    assert db_session.scalar(select(SelectionEvent.attempt_id).where(SelectionEvent.user_id == uid_a)) is None
