"""Tuần 12 (Mục 5 & 7): Kiểm thử 19 gợi ý lỗi, luồng thử lại (2 lần), ErrorEvent không nhân đôi, giới hạn 10 thẻ lỗi/ngày và che PII."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select

from app.core.languages import get_language_config
from app.learning.error_hints import (
    ERROR_REVIEW_DAILY_CAP,
    FORBIDDEN_WORDS,
    MAX_RETRIES,
    evaluate_retry_step,
    load_error_hints,
    next_error_review_due,
)
from app.models import ErrorEvent, Exercise, ExerciseAttempt, TopicMastery


def test_all_19_taxonomy_error_types_have_gentle_hints():
    cfg = get_language_config("en")
    hints = load_error_hints()
    assert len(cfg.error_taxonomy) == 19
    for err in cfg.error_taxonomy:
        code = getattr(err, "id", None) or getattr(err, "error_type", str(err))
        assert code in hints, f"Missing hint for {code}"
        entry = hints[code]
        for field_val in (entry.hint_l1_vi, entry.hint_l2_vi, entry.explain_vi):
            assert field_val.strip(), f"Empty hint field for {code}"
            assert len(field_val.split()) <= 25, f"Hint > 25 words for {code}: {field_val}"
            low = field_val.lower()
            import re
            for bad in FORBIDDEN_WORDS:
                assert not re.search(rf"(?<!\w){re.escape(bad)}(?!\w)", low), f"Forbidden word {bad!r} in {code}"


def test_retry_state_machine_and_short_leitner_cap():
    assert MAX_RETRIES == 2
    r1 = evaluate_retry_step(1, False, "article")
    assert r1.can_retry is True and r1.reveal_solution is False and r1.record_mastery is False and r1.record_error_event is False and r1.hint_level == 1
    r2 = evaluate_retry_step(2, False, "article")
    assert r2.can_retry is True and r2.reveal_solution is False and r2.record_mastery is False and r2.record_error_event is False and r2.hint_level == 2
    r3 = evaluate_retry_step(3, False, "article")
    assert r3.can_retry is False and r3.is_final is True and r3.reveal_solution is True and r3.record_mastery is True and r3.record_error_event is True

    # Đúng ở lần 2 → chốt ngay, không ghi ErrorEvent
    r2_ok = evaluate_retry_step(2, True, "article")
    assert r2_ok.is_final is True and r2_ok.reveal_solution is True and r2_ok.record_mastery is True and r2_ok.record_error_event is False

    # Hàng ôn lỗi ngắn (10 phút -> 1 -> 3 -> 7 ngày), tối đa 10 thẻ lỗi/ngày
    now = datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc)
    due0 = next_error_review_due(0, now, error_cards_created_today=0)
    assert due0 is not None and int((due0 - now).total_seconds()) == 600
    assert next_error_review_due(0, now, error_cards_created_today=ERROR_REVIEW_DAILY_CAP) is None
    assert (next_error_review_due(1, now, error_cards_created_today=0) - now).days == 1
    assert (next_error_review_due(2, now, error_cards_created_today=0) - now).days == 3
    assert (next_error_review_due(3, now, error_cards_created_today=0) - now).days == 7


def test_retry_api_records_attempt_index_single_error_event_and_redacts_pii(client, register_and_login, db_session):
    headers = register_and_login("retry_flow@example.com")
    ex = Exercise(
        language_code="en",
        level_code="A1",
        exercise_type="mcq",
        document_id="gram-en-a1-articles-003",
        topic="Articles",
        error_type="article",
        prompt_payload={"question": "I see ___ apple.", "options": ["a", "an", "the", "x"]},
        answer_key={"answer": "an"},
        explanation="Dùng an trước âm nguyên âm.",
        content_hash=f"hash-retry-{uuid.uuid4().hex[:8]}",
        validation_status="validated",
        review_status="approved",
    )
    db_session.add(ex)
    db_session.commit()

    # Lần 1 sai (kèm PII email trong câu gõ) → gợi ý cấp 1, chưa lộ đáp án, 0 ErrorEvent, 0 TopicMastery
    r1 = client.post(
        f"/api/v1/exercises/{ex.exercise_id}/retry-attempt",
        headers=headers,
        json={"answer": {"text": "test@example.com"}, "attempt_index": 1},
    )
    assert r1.status_code == 201
    b1 = r1.json()
    assert b1["attempt_index"] == 1 and b1["can_retry"] is True and b1["solution"] is None and b1["hint_level"] == 1
    assert db_session.scalar(select(func.count()).select_from(ErrorEvent)) == 0
    assert db_session.scalar(select(func.count()).select_from(TopicMastery)) == 0
    # PII đã bị che trước khi lưu DB
    saved1 = db_session.scalar(select(ExerciseAttempt).where(ExerciseAttempt.exercise_id == ex.exercise_id, ExerciseAttempt.attempt_index == 1))
    assert "test@example.com" not in str(saved1.answer)

    # Lần 2 sai → gợi ý cấp 2, chưa lộ đáp án, vẫn 0 ErrorEvent
    r2 = client.post(
        f"/api/v1/exercises/{ex.exercise_id}/retry-attempt",
        headers=headers,
        json={"answer": {"text": "a"}, "attempt_index": 2},
    )
    assert r2.status_code == 201
    b2 = r2.json()
    assert b2["attempt_index"] == 2 and b2["can_retry"] is True and b2["solution"] is None and b2["hint_level"] == 2
    assert db_session.scalar(select(func.count()).select_from(ErrorEvent)) == 0

    # Lần 3 sai (cuối cùng) → lộ đáp án + giải thích, ghi đúng 1 ErrorEvent, cập nhật TopicMastery
    r3 = client.post(
        f"/api/v1/exercises/{ex.exercise_id}/retry-attempt",
        headers=headers,
        json={"answer": {"text": "the"}, "attempt_index": 3},
    )
    assert r3.status_code == 201
    b3 = r3.json()
    assert b3["attempt_index"] == 3 and b3["can_retry"] is False and b3["is_final"] is True and b3["solution"] is not None
    assert db_session.scalar(select(func.count()).select_from(ErrorEvent)) == 1
    assert db_session.scalar(select(func.count()).select_from(TopicMastery)) == 1

    # Lần 4 vượt quá giới hạn 2 lần thử lại → 422
    r4 = client.post(
        f"/api/v1/exercises/{ex.exercise_id}/retry-attempt",
        headers=headers,
        json={"answer": {"text": "an"}, "attempt_index": 4},
    )
    assert r4.status_code == 422
