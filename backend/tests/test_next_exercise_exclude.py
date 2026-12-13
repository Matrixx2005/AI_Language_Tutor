"""/exercises/next?exclude=…: lượt học /lesson không bao giờ nhận lại bài đã làm (kể cả bài vừa sai, đang đến hạn ôn). 0 LLM."""
from __future__ import annotations

import uuid

from app.core.config import get_settings
from app.models import Exercise


def _only_approved(monkeypatch) -> None:
    patched = get_settings().model_copy(update={"show_unreviewed_exercises": False})
    for mod in ("app.services.learning", "app.services.exercises"):
        monkeypatch.setattr(f"{mod}.get_settings", lambda: patched)


def _ex(tag: str, doc: str = "gram-en-a1-be-001") -> Exercise:
    return Exercise(
        language_code="en", level_code="A1", exercise_type="mcq", document_id=doc, topic="Verb to be", error_type="verb_form",
        prompt_payload={"question": f"She ___ happy ({tag}).", "options": ["is", "are", "am", "be"]},
        answer_key={"answer": "is"}, explanation="She đi với is.",
        content_hash=f"excl-{tag}-{uuid.uuid4().hex[:8]}", validation_status="validated", review_status="approved",
    )


def test_wrong_answer_returns_same_exercise_unless_excluded(client, register_and_login, db_session, monkeypatch):
    _only_approved(monkeypatch)
    headers = register_and_login("exclude-wrong@example.com")
    rows = [_ex(f"w{i}") for i in range(3)]
    db_session.add_all(rows)
    db_session.flush()
    first = client.get("/api/v1/exercises/next", headers=headers).json()["exercise_id"]
    assert client.post(f"/api/v1/exercises/{first}/attempts", headers=headers, json={"answer": {"text": "are"}}).status_code == 201

    seen = [first]
    for _ in range(2):
        r = client.get("/api/v1/exercises/next", headers=headers, params=[("exclude", s) for s in seen])
        assert r.status_code == 200
        nxt = r.json()["exercise_id"]
        assert nxt not in seen
        seen.append(nxt)
    assert set(seen) == {str(r.exercise_id) for r in rows}

    # Đã loại hết → 404 như khi hết bài (màn /lesson dừng sớm và nói rõ).
    r = client.get("/api/v1/exercises/next", headers=headers, params=[("exclude", s) for s in seen])
    assert r.status_code == 404 and r.json()["error"]["code"] == "exercise_not_available"


def test_exclude_is_validated(client, register_and_login, monkeypatch):
    _only_approved(monkeypatch)
    headers = register_and_login("exclude-valid@example.com")
    assert client.get("/api/v1/exercises/next", headers=headers, params={"exclude": "khong-phai-uuid"}).status_code == 422
    many = [("exclude", str(uuid.uuid4())) for _ in range(21)]
    r = client.get("/api/v1/exercises/next", headers=headers, params=many)
    assert r.status_code == 422 and r.json()["error"]["code"] == "too_many_excluded"


def test_without_exclude_behaviour_unchanged(client, register_and_login, db_session, monkeypatch):
    _only_approved(monkeypatch)
    headers = register_and_login("exclude-none@example.com")
    db_session.add(_ex("solo"))
    db_session.flush()
    a = client.get("/api/v1/exercises/next", headers=headers).json()["exercise_id"]
    b = client.get("/api/v1/exercises/next", headers=headers, params={"topic": "gram-en-a1-be-001"}).json()["exercise_id"]
    assert a == b
