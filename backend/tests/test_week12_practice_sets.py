"""Tuần 12 (Mục 6): Test bộ luyện tập 5 câu (chống lặp 24h, thu ngắn trung thực, CSRF, extra=forbid, rate limit 20/h)."""
from __future__ import annotations

import uuid

from sqlalchemy import select

from app.learning.practice_sets import PracticeCandidate, build_practice_set
from app.models import Exercise, ExerciseAttempt, User


def _seed_exercises(db_session, *, error_type: str, doc_id: str, count: int) -> list[Exercise]:
    types = ("mcq", "cloze", "reorder", "error_correction", "translate_vi_en", "mcq", "cloze")
    created: list[Exercise] = []
    for i in range(count):
        etype = types[i % len(types)]
        ex = Exercise(
            exercise_id=uuid.uuid4(),
            language_code="en",
            level_code="A1",
            document_id=doc_id,
            topic="Articles",
            exercise_type=etype,
            error_type=error_type,
            prompt_payload={"question": f"Q{i}", "options": ["a", "b", "c", "d"]},
            answer_key={"answer": "a"},
            explanation="Giải thích ngắn.",
            content_hash=f"w12-ps-{error_type}-{doc_id}-{i}-{uuid.uuid4().hex[:8]}",
            validation_status="validated",
            review_status="approved",
        )
        db_session.add(ex)
        created.append(ex)
    db_session.commit()
    return created


def test_build_practice_set_composition_anti_repeat_and_short_pool() -> None:
    candidates = [
        PracticeCandidate(f"e{i}", "gram-en-a1-present-simple-001", t, "verb_tense")
        for i, t in enumerate(["mcq", "true_false", "cloze", "reorder", "error_correction", "translate_vi_en", "mcq"])
    ]

    # 1) Anti-repeat 24h: e0 and e1 must never appear
    res = build_practice_set(
        candidates,
        target_error_type="verb_tense",
        missed_exercise_type="mcq",
        recent_24h_ids={"e0", "e1"},
        size=5,
        seed=42,
    )
    ids = [i.exercise_id for i in res.items]
    assert len(ids) == 5
    assert len(set(ids)) == 5
    assert "e0" not in ids and "e1" not in ids
    assert res.notice_vi is None
    assert len({i.exercise_type for i in res.items}) >= 3

    # 2) Short pool (< 5) shrinks honestly and returns exact Vietnamese notice
    short_res = build_practice_set(
        candidates[:3],
        target_error_type="verb_tense",
        recent_24h_ids={"e0"},
        size=5,
        seed=42,
    )
    assert len(short_res.items) == 2
    assert short_res.notice_vi is not None
    assert "2 câu" in short_res.notice_vi


def test_practice_set_api_anti_repeat_csrf_extra_forbid_and_rate_limit(client, register_and_login, db_session) -> None:
    doc_id = "gram-en-a1-articles-003"
    error_type = "article"
    seeded = _seed_exercises(db_session, error_type=error_type, doc_id=doc_id, count=7)

    # User A
    headers_a = register_and_login("w12_ps_a@example.com")
    user_a = db_session.scalar(select(User).where(User.email == "w12_ps_a@example.com"))
    assert user_a is not None

    # Extra field -> 422 (extra="forbid")
    r_extra = client.post(
        "/api/v1/practice/sets",
        headers=headers_a,
        json={"target_error_type": error_type, "unknown_field": 123},
    )
    assert r_extra.status_code == 422

    # Record 3 attempts for User A within last 24h
    recent_ids = {str(ex.exercise_id) for ex in seeded[:3]}
    for ex in seeded[:3]:
        db_session.add(
            ExerciseAttempt(
                user_id=user_a.user_id,
                exercise_id=ex.exercise_id,
                language_code="en",
                answer={"selected_index": 0},
                is_correct=True,
                score=1.0,
                graded_by="rule",
                grading_status="graded",
                feedback={},
                error_types=[],
                attempt_index=1,
            )
        )
    db_session.commit()

    # Request 5 exercises for User A -> only 4 remaining outside 24h -> honest notice_vi
    r_ok = client.post(
        "/api/v1/practice/sets",
        headers=headers_a,
        json={"target_error_type": error_type, "target_lesson_id": doc_id, "size": 5},
    )
    assert r_ok.status_code == 201
    data = r_ok.json()
    assert data["total"] == 4
    assert data["requested"] == 5
    assert "4 câu" in (data["notice_vi"] or "")
    returned_ids = {e["exercise_id"] for e in data["exercises"]}
    assert returned_ids.isdisjoint(recent_ids)
    # Must never leak answer_key
    for e in data["exercises"]:
        assert "answer_key" not in e

    # User B (owner isolation): User A's 24h attempts must NOT restrict User B!
    headers_b = register_and_login("w12_ps_b@example.com")
    r_b = client.post(
        "/api/v1/practice/sets",
        headers=headers_b,
        json={"target_error_type": error_type, "target_lesson_id": doc_id, "size": 5},
    )
    assert r_b.status_code == 201
    assert r_b.json()["total"] == 5

    # Cookie auth without CSRF header -> 403
    token_b = headers_b["Authorization"].split(" ", 1)[1]
    client.cookies.set("access_token", token_b)
    client.cookies.set("csrf_token", "valid-csrf-token")
    r_no_csrf = client.post(
        "/api/v1/practice/sets",
        json={"target_error_type": error_type, "size": 5},
    )
    assert r_no_csrf.status_code == 403
    client.cookies.clear()

    # Rate limit: 20/hour/user -> 21st call returns 429
    for _ in range(19):  # User A already made 1 successful call above
        resp = client.post(
            "/api/v1/practice/sets",
            headers=headers_a,
            json={"target_error_type": error_type, "size": 5},
        )
        assert resp.status_code == 201
    r_429 = client.post(
        "/api/v1/practice/sets",
        headers=headers_a,
        json={"target_error_type": error_type, "size": 5},
    )
    assert r_429.status_code == 429
    assert r_429.json()["error"]["code"] == "practice_set_rate_limited"
