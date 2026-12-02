"""Tuần 11B (Phần B): Kiểm thử ẩn nội dung soạn sẵn chưa duyệt (SHOW_UNREVIEWED_CONTENT mặc định false)."""
from __future__ import annotations

from app.core.config import get_settings
from app.models.exercise import Exercise


def _patch_show_unreviewed(monkeypatch, value: bool) -> None:
    base = get_settings()
    patched = base.model_copy(update={"show_unreviewed_content": value})
    monkeypatch.setattr("app.services.week10.get_settings", lambda: patched)
    monkeypatch.setattr("app.services.exercises.get_settings", lambda: patched)


def test_unreviewed_content_hidden_by_default_and_shown_when_flag_true(client, register_and_login, monkeypatch):
    headers = register_and_login("unrev_flag@example.com")

    # Mặc định SHOW_UNREVIEWED_CONTENT=False
    assert get_settings().show_unreviewed_content is False
    _patch_show_unreviewed(monkeypatch, False)

    assert client.get("/api/v1/vocab/new?limit=3", headers=headers).json() == []
    assert client.get("/api/v1/dictation/next", headers=headers).status_code == 404
    assert client.get("/api/v1/packs", headers=headers).json() == []
    assert client.get("/api/v1/packs/pack-a2-02", headers=headers).status_code == 404

    # Bài hôm nay tự bỏ các bước rỗng, không báo lỗi
    today = client.get("/api/v1/today", headers=headers)
    assert today.status_code == 200
    steps = today.json()["steps"]
    assert all(s["kind"] not in ("vocab", "dictation") for s in steps)

    # Bật SHOW_UNREVIEWED_CONTENT=True (chỉ máy dev) → trả đủ nội dung
    _patch_show_unreviewed(monkeypatch, True)
    cards = client.get("/api/v1/vocab/new?limit=3", headers=headers).json()
    assert len(cards) == 3
    assert all(len(c["examples"]) >= 1 for c in cards)
    assert client.get("/api/v1/dictation/next", headers=headers).status_code == 200
    packs = client.get("/api/v1/packs", headers=headers).json()
    assert len(packs) >= 1
    assert all("chưa duyệt" not in (p.get("label") or "").lower() and "ai soạn" not in (p.get("label") or "").lower() for p in packs)


def test_unreviewed_exercise_not_served_when_flag_false(client, register_and_login, db_session, monkeypatch):
    headers = register_and_login("unrev_ex@example.com")
    _patch_show_unreviewed(monkeypatch, False)

    unrev = Exercise(
        language_code="en",
        level_code="A1",
        exercise_type="mcq",
        document_id="en-a1-be",
        topic="Verb to be",
        error_type="verb_form",
        prompt_payload={"question": "She ___ happy.", "options": ["is", "are", "am", "be"]},
        answer_key={"accepted": ["is"], "explanation": "She đi với is."},
        content_hash="test-hash-unrev-1",
        validation_status="validated",
        review_status="unreviewed",
    )
    db_session.add(unrev)
    db_session.commit()

    # Bài unreviewed → GET /exercises/{id} trả 404 và không được phục vụ cho người học
    r_none = client.get(f"/api/v1/exercises/{unrev.exercise_id}", headers=headers)
    assert r_none.status_code == 404

    # Duyệt bài → được phục vụ ngay
    unrev.review_status = "approved"
    db_session.commit()
    r_ok = client.get(f"/api/v1/exercises/{unrev.exercise_id}", headers=headers)
    assert r_ok.status_code == 200
    assert r_ok.json()["exercise_id"] == str(unrev.exercise_id)
