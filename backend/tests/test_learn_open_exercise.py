"""Vá nút "Mở" của Bài hôm nay: bước bài tập trỏ đúng bài, làm đúng bài đó mới được tích, không mở được bài bị ẩn (0 LLM)."""
from __future__ import annotations

import uuid

import pytest
from app.core.config import get_settings
from app.learning.daily_plan import build_daily_plan, exercise_target_path
from app.models import Exercise

FORBIDDEN = {"answer_key", "accepted", "answer", "reference", "rubric", "explanation", "correct_answers"}


def _keys(value) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in _keys(v)}
    if isinstance(value, list):
        return {k for v in value for k in _keys(v)}
    return set()


def _patch_flags(monkeypatch, *, exercises: bool) -> None:
    patched = get_settings().model_copy(update={"show_unreviewed_exercises": exercises})
    for mod in ("app.services.week10", "app.services.exercises", "app.services.learning"):
        monkeypatch.setattr(f"{mod}.get_settings", lambda: patched)


def _make_ex(tag: str, *, rev: str = "approved", val: str = "validated", doc: str = "gram-en-a1-be-001") -> Exercise:
    return Exercise(
        language_code="en", level_code="A1", exercise_type="mcq", document_id=doc, topic="Verb to be",
        error_type="verb_form",
        prompt_payload={"question": f"She ___ happy ({tag}).", "options": ["is", "are", "am", "be"]},
        answer_key={"answer": "is"}, explanation="She đi với is.",
        content_hash=f"open-{tag}-{uuid.uuid4().hex[:8]}", validation_status=val, review_status=rev,
    )


def _exercise_steps(client, headers) -> dict[str, dict]:
    plan = client.get("/api/v1/today", headers=headers).json()
    return {s["ref_id"]: s for s in plan["steps"] if s["kind"] == "exercise"}


# ---------- target_path ----------

def test_exercise_target_path_carries_the_exact_id():
    eid = "db99443f-fa24-41f3-b6df-fa5241406f46"
    assert exercise_target_path(eid) == f"/learn?exercise={eid}"
    assert exercise_target_path("a b&c") == "/learn?exercise=a%20b%26c"  # không phá chuỗi truy vấn


@pytest.mark.parametrize("seed", range(4))
def test_every_exercise_step_points_to_its_own_exercise(seed):
    pool = [{"id": f"ex-{i}", "title": f"Bài {i}", "target_key": f"t{i}", "level": "A1", "priority": i} for i in range(3)]
    # Bước chính (error_exercises) và bước bổ sung khi thiếu phút (fallback ở extra_pools).
    for kw in ({"error_exercises": pool, "fallback_exercises": []}, {"error_exercises": [], "fallback_exercises": pool}):
        plan = build_daily_plan(seed=seed, due_reviews=[], dictation_pool=[], new_vocab_pool=[], current_level="A1",
                                min_minutes=5, max_minutes=10, **kw)
        steps = [s for s in plan.steps if s.kind == "exercise"]
        assert len(steps) >= 2
        for s in steps:
            assert s.target_path == f"/learn?exercise={s.ref_id}"


# ---------- API: mở đúng bài, làm đúng bài mới tích ----------

def test_plan_step_opens_its_exercise_and_only_that_exercise_ticks_the_step(client, register_and_login, db_session, monkeypatch):
    _patch_flags(monkeypatch, exercises=False)
    headers = register_and_login("open-step@example.com")
    rows = [_make_ex("ok0", doc="gram-en-a1-be-001"), _make_ex("ok1", doc="gram-en-a1-articles-003")]  # khác bài: kế hoạch bỏ bước trùng chủ đề
    db_session.add_all(rows)
    db_session.flush()
    ids = {str(r.exercise_id) for r in rows}

    steps = _exercise_steps(client, headers)
    assert ids <= set(steps), "kế hoạch phải chọn bài đã duyệt vừa thêm"
    target_id, other_id = sorted(ids)
    assert steps[target_id]["target_path"] == f"/learn?exercise={target_id}"
    assert not steps[target_id]["completed"]

    opened = client.get(f"/api/v1/exercises/{target_id}", headers=headers)
    assert opened.status_code == 200 and opened.json()["exercise_id"] == target_id
    assert not (_keys(opened.json()) & FORBIDDEN)

    # Làm bài KHÁC: bước của target vẫn chưa tích.
    assert client.post(f"/api/v1/exercises/{other_id}/attempts", headers=headers, json={"answer": {"text": "are"}}).status_code == 201
    steps = _exercise_steps(client, headers)
    assert steps[other_id]["completed"] and not steps[target_id]["completed"]

    # Làm đúng bài mở từ bước: bước được tích.
    assert client.post(f"/api/v1/exercises/{target_id}/attempts", headers=headers, json={"answer": {"text": "is"}}).status_code == 201
    assert _exercise_steps(client, headers)[target_id]["completed"]


@pytest.mark.parametrize("rev,val", [("unreviewed", "validated"), ("rejected_by_human", "validated"), ("approved", "rejected")])
def test_hidden_exercise_cannot_be_opened_nor_planned(client, register_and_login, db_session, monkeypatch, rev, val):
    _patch_flags(monkeypatch, exercises=False)
    headers = register_and_login(f"open-hidden-{rev}-{val}@example.com".lower())
    hidden = _make_ex(f"hidden-{rev}", rev=rev, val=val)
    db_session.add(hidden)
    db_session.flush()
    hid = str(hidden.exercise_id)
    r = client.get(f"/api/v1/exercises/{hid}", headers=headers)
    assert r.status_code == 404 and r.json()["error"]["code"] == "exercise_not_found"
    assert hid not in _exercise_steps(client, headers)


def test_kids_topic_exercise_unreviewed_is_not_planned(client, register_and_login, db_session, monkeypatch):
    _patch_flags(monkeypatch, exercises=True)
    headers = register_and_login("open-kids@example.com")
    kid = _make_ex("kids", rev="unreviewed")
    kid.prompt_payload = {**kid.prompt_payload, "source_kind": "kids_topics"}
    db_session.add(kid)
    db_session.flush()
    assert client.get(f"/api/v1/exercises/{kid.exercise_id}", headers=headers).status_code == 404
    assert str(kid.exercise_id) not in _exercise_steps(client, headers)
