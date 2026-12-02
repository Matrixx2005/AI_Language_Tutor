"""Tuần 11B (Hướng 2): Kiểm thử tách cờ SHOW_UNREVIEWED_CONTENT (Tuần 10) và SHOW_UNREVIEWED_EXERCISES (bài tập cốt lõi) + công cụ CSV."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.config import get_settings
from app.models import Exercise, ReviewItem, User
from scripts import review_exercises_csv as csv_tool


def _patch_flags(monkeypatch, *, content: bool, exercises: bool) -> None:
    base = get_settings()
    patched = base.model_copy(update={"show_unreviewed_content": content, "show_unreviewed_exercises": exercises})
    monkeypatch.setattr("app.services.week10.get_settings", lambda: patched)
    monkeypatch.setattr("app.services.exercises.get_settings", lambda: patched)
    monkeypatch.setattr("app.services.learning.get_settings", lambda: patched)


def _make_ex(tag: str, *, val: str, rev: str) -> Exercise:
    return Exercise(
        language_code="en",
        level_code="A1",
        exercise_type="mcq",
        document_id="en-a1-be",
        topic="Verb to be",
        error_type="verb_form",
        prompt_payload={"question": f"She ___ happy ({tag}).", "options": ["is", "are", "am", "be"]},
        answer_key={"accepted": ["is"], "explanation": "She đi với is."},
        content_hash=f"hash-{tag}-{uuid.uuid4().hex[:8]}",
        validation_status=val,
        review_status=rev,
    )


def test_week10_content_hidden_by_default_and_shown_when_flag_true(client, register_and_login, monkeypatch):
    headers = register_and_login("unrev_flag@example.com")

    assert get_settings().show_unreviewed_content is False
    assert get_settings().show_unreviewed_exercises is True
    _patch_flags(monkeypatch, content=False, exercises=True)

    assert client.get("/api/v1/vocab/new?limit=3", headers=headers).json() == []
    assert client.get("/api/v1/dictation/next", headers=headers).status_code == 404
    assert client.get("/api/v1/packs", headers=headers).json() == []
    assert client.get("/api/v1/packs/pack-a2-02", headers=headers).status_code == 404

    today = client.get("/api/v1/today", headers=headers)
    assert today.status_code == 200
    assert all(s["kind"] not in ("vocab", "dictation") for s in today.json()["steps"])

    _patch_flags(monkeypatch, content=True, exercises=True)
    cards = client.get("/api/v1/vocab/new?limit=3", headers=headers).json()
    assert len(cards) == 3
    assert all(len(c["examples"]) >= 1 for c in cards)
    assert client.get("/api/v1/dictation/next", headers=headers).status_code == 200
    packs = client.get("/api/v1/packs", headers=headers).json()
    assert len(packs) >= 1
    assert all("chưa duyệt" not in (p.get("label") or "").lower() and "ai soạn" not in (p.get("label") or "").lower() for p in packs)


def test_exercise_flag_four_states_and_endpoints(client, register_and_login, db_session, monkeypatch):
    headers = register_and_login("unrev_ex4@example.com")
    user = db_session.scalar(select(User).where(User.email == "unrev_ex4@example.com"))

    ex_approved = _make_ex("approved", val="validated", rev="approved")
    ex_unrev_ok = _make_ex("unrev_ok", val="validated", rev="unreviewed")
    ex_unrev_rej = _make_ex("unrev_rej", val="rejected", rev="unreviewed")
    ex_human_rej = _make_ex("human_rej", val="validated", rev="rejected_by_human")
    db_session.add_all([ex_approved, ex_unrev_ok, ex_unrev_rej, ex_human_rej])
    db_session.commit()

    # Cờ SHOW_UNREVIEWED_EXERCISES=True: phục vụ approved + unreviewed(validated), KHÔNG phục vụ rejected/rejected_by_human
    _patch_flags(monkeypatch, content=False, exercises=True)
    assert client.get(f"/api/v1/exercises/{ex_approved.exercise_id}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/exercises/{ex_unrev_ok.exercise_id}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/exercises/{ex_unrev_rej.exercise_id}", headers=headers).status_code == 404
    assert client.get(f"/api/v1/exercises/{ex_human_rej.exercise_id}", headers=headers).status_code == 404

    # Cờ SHOW_UNREVIEWED_EXERCISES=False: CHỈ phục vụ approved
    _patch_flags(monkeypatch, content=False, exercises=False)
    assert client.get(f"/api/v1/exercises/{ex_approved.exercise_id}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/exercises/{ex_unrev_ok.exercise_id}", headers=headers).status_code == 404
    assert client.get(f"/api/v1/exercises/{ex_unrev_rej.exercise_id}", headers=headers).status_code == 404
    assert client.get(f"/api/v1/exercises/{ex_human_rej.exercise_id}", headers=headers).status_code == 404

    # Khi chỉ có bài unreviewed(validated) và cờ True → /exercises/next, /review/due, /today đều trả bài
    db_session.delete(ex_approved)
    db_session.add(
        ReviewItem(
            user_id=user.user_id,
            language_code="en",
            exercise_id=ex_unrev_ok.exercise_id,
            document_id="en-a1-be",
            error_type="verb_form",
            box=1,
            due_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )
    )
    db_session.commit()

    _patch_flags(monkeypatch, content=False, exercises=True)
    assert client.get("/api/v1/exercises/next", headers=headers).status_code == 200
    due = client.get("/api/v1/review/due", headers=headers)
    assert due.status_code == 200 and len(due.json()) >= 1
    today = client.get("/api/v1/today", headers=headers)
    assert today.status_code == 200 and len(today.json()["steps"]) >= 1

    # Khi kho không còn bài hợp lệ (cờ False) → trạng thái rỗng thân thiện, không 500
    _patch_flags(monkeypatch, content=False, exercises=False)
    r_empty = client.get("/api/v1/exercises/next", headers=headers)
    assert r_empty.status_code == 404
    assert client.get("/api/v1/review/due", headers=headers).status_code == 200
    assert client.get("/api/v1/today", headers=headers).status_code == 200


def test_csv_review_tool_dry_run_validation_and_no_bulk_approve(db_session):
    ex1 = _make_ex("csv1", val="validated", rev="unreviewed")
    ex2 = _make_ex("csv2", val="validated", rev="unreviewed")
    ex3 = _make_ex("csv3", val="validated", rev="unreviewed")
    db_session.add_all([ex1, ex2, ex3])
    db_session.commit()

    rows = [
        {"exercise_id": str(ex1.exercise_id), "quyet_dinh": "Giữ"},
        {"exercise_id": str(ex2.exercise_id), "quyet_dinh": "Bỏ"},
        {"exercise_id": str(ex3.exercise_id), "quyet_dinh": "Sửa"},
        {"exercise_id": str(uuid.uuid4()), "quyet_dinh": "Giữ"},  # ID lạ -> báo lỗi
        {"exercise_id": "not-a-uuid", "quyet_dinh": "Giữ"},       # UUID sai -> báo lỗi
    ]

    # 1) --dry-run KHÔNG ghi vào DB
    dry = csv_tool.apply_review_rows(db_session, rows, reviewer="owner@example.com", dry_run=True)
    assert dry["dry_run"] is True
    assert dry["approved"] == 1 and dry["rejected"] == 1 and dry["skipped"] == 1
    assert len(dry["errors"]) == 2
    db_session.refresh(ex1)
    db_session.refresh(ex2)
    assert ex1.review_status == "unreviewed"
    assert ex2.review_status == "unreviewed"

    # 2) Ghi thật: chỉ đổi ex1->approved, ex2->rejected_by_human; ex3 giữ nguyên unreviewed
    real = csv_tool.apply_review_rows(db_session, rows, reviewer="owner@example.com", dry_run=False)
    assert real["approved"] == 1 and real["rejected"] == 1 and real["skipped"] == 1
    assert len(real["errors"]) == 2
    db_session.refresh(ex1)
    db_session.refresh(ex2)
    db_session.refresh(ex3)
    assert ex1.review_status == "approved" and ex1.reviewer == "owner@example.com"
    assert ex2.review_status == "rejected_by_human" and ex2.reviewer == "owner@example.com"
    assert ex3.review_status == "unreviewed"

    # 3) Không có cờ/lệnh duyệt tất cả trong script
    src = (csv_tool.ROOT / "scripts" / "review_exercises_csv.py").read_text(encoding="utf-8").lower()
    assert "--approve-all" not in src and "approve_all" not in src
