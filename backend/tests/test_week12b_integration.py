"""Tuần 12B (Mục 5): Test tích hợp đầy đủ cho build_kids_exercises, 5 dạng mới, retry-attempt, practice/sets và kids_topics."""
from __future__ import annotations

import sys
import uuid
from pathlib import Path

from sqlalchemy import func, select

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import build_kids_exercises as bke  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.languages import get_language_config  # noqa: E402
from app.exercises.grading import grade_rule  # noqa: E402
from app.models import ErrorEvent, Exercise, TopicMastery  # noqa: E402
from app.services import exercises as ex_svc  # noqa: E402


def test_build_kids_exercises_dry_run_idempotent_and_child_safety(db_session) -> None:
    # Bộ lọc an toàn trẻ em chặn từ nhạy cảm & PII
    assert bke.is_child_safe_text("The brown dog runs fast.") is True
    assert bke.is_child_safe_text("You are stupid and idiot.") is False
    assert bke.is_child_safe_text("Contact me at kid@example.com") is False
    assert bke.is_child_safe_text("Call 0912345678 now") is False

    # include_kids_topics=False không sinh match_pairs từ kids_topics_v1.json
    specs_no_topics = bke.build_candidate_specs(include_kids_topics=False)
    assert len(specs_no_topics) > 20
    assert all(s["prompt_payload"].get("source_kind") != "kids_topics" for s in specs_no_topics)

    # include_kids_topics=True có thêm match_pairs
    specs_with_topics = bke.build_candidate_specs(include_kids_topics=True)
    assert any(s["exercise_type"] == "match_pairs" for s in specs_with_topics)

    # dry_run không ghi DB
    before = db_session.scalar(select(func.count()).select_from(Exercise)) or 0
    dry = bke.insert_specs(db_session, specs_no_topics[:5], dry_run=True)
    assert dry["dry_run"] is True and dry["inserted"] == 5
    assert (db_session.scalar(select(func.count()).select_from(Exercise)) or 0) == before

    # ghi thật lần 1 -> inserted=5, review_status="unreviewed", generator="template_v1"
    real1 = bke.insert_specs(db_session, specs_no_topics[:5], dry_run=False)
    assert real1["inserted"] == 5 and real1["skipped_existing"] == 0
    rows = list(db_session.scalars(select(Exercise).where(Exercise.content_hash.in_([s["content_hash"] for s in specs_no_topics[:5]]))))
    assert len(rows) == 5
    assert all(r.review_status == "unreviewed" and r.validation_status == "validated" for r in rows)
    assert all((r.generation_meta or {}).get("generator") == "template_v1" for r in rows)

    # ghi thật lần 2 -> idempotent (inserted=0, skipped=5)
    real2 = bke.insert_specs(db_session, specs_no_topics[:5], dry_run=False)
    assert real2["inserted"] == 0 and real2["skipped_existing"] == 5


def test_five_kids_types_grade_correct_wrong_edge_and_solution() -> None:
    cfg = get_language_config("en")

    # 1) true_false: đúng / sai / biên
    tf_p, tf_k = {"statement": "She is happy."}, {"answer": "true"}
    assert grade_rule("true_false", tf_p, tf_k, {"text": "true"}, cfg).is_correct is True
    assert grade_rule("true_false", tf_p, tf_k, {"text": "false"}, cfg).is_correct is False
    assert grade_rule("true_false", tf_p, tf_k, {"text": "maybe"}, cfg).is_correct is False

    # 2) match_pairs: đúng / một phần / rỗng
    mp_p = {"left": ["cat", "dog", "bird", "fish"], "right": ["mèo", "chó", "chim", "cá"]}
    mp_k = {"pairs": {"cat": "mèo", "dog": "chó", "bird": "chim", "fish": "cá"}}
    assert grade_rule("match_pairs", mp_p, mp_k, {"pairs": mp_k["pairs"]}, cfg).is_correct is True
    part = grade_rule("match_pairs", mp_p, mp_k, {"pairs": {"cat": "mèo", "dog": "cá"}}, cfg)
    assert part.is_correct is False and 0 < part.score < 1
    assert grade_rule("match_pairs", mp_p, mp_k, {}, cfg).score == 0.0

    # 3) listen_choose: đúng / sai / rỗng
    lc_p, lc_k = {"speak_text": "apple", "options": ["apple", "book", "car"]}, {"answer": "apple"}
    assert grade_rule("listen_choose", lc_p, lc_k, {"text": "Apple"}, cfg).is_correct is True
    assert grade_rule("listen_choose", lc_p, lc_k, {"text": "book"}, cfg).is_correct is False
    assert grade_rule("listen_choose", lc_p, lc_k, {"text": ""}, cfg).is_correct is False

    # 4) word_order_kids: đúng / sai / rỗng
    wo_p, wo_k = {"tokens": ["is", "She", "happy"]}, {"accepted": ["She is happy"]}
    assert grade_rule("word_order_kids", wo_p, wo_k, {"text": "She is happy"}, cfg).is_correct is True
    assert grade_rule("word_order_kids", wo_p, wo_k, {"text": "is She happy"}, cfg).is_correct is False
    assert grade_rule("word_order_kids", wo_p, wo_k, {"text": ""}, cfg).is_correct is False

    # 5) fix_the_sentence: đúng / đúng vị trí sai từ (0.5) / sai vị trí (0.0)
    fx_p, fx_k = {"tokens": ["She", "are", "happy"], "wrong_index": 1}, {"accepted_replacements": ["is"]}
    assert grade_rule("fix_the_sentence", fx_p, fx_k, {"selected_index": 1, "replacement": "is"}, cfg).is_correct is True
    half = grade_rule("fix_the_sentence", fx_p, fx_k, {"selected_index": 1, "replacement": "am"}, cfg)
    assert half.is_correct is False and half.score == 0.5
    assert grade_rule("fix_the_sentence", fx_p, fx_k, {"selected_index": 0, "replacement": "is"}, cfg).score == 0.0

    # solution(ex) trả đáp án rõ cho dạng mới
    ex_tf = Exercise(
        language_code="en", level_code="A1", exercise_type="true_false", document_id="gram-en-a1-be-001",
        topic="verb be", error_type="verb_tense", prompt_payload=tf_p, answer_key=tf_k, explanation="OK",
        content_hash="sol-tf", validation_status="validated", review_status="approved",
    )
    assert ex_svc.solution(ex_tf)["correct_answers"] == ["Đúng"]


def test_retry_attempt_all_branches_csrf_and_rate_limit(client, register_and_login, db_session, monkeypatch) -> None:
    headers_a = register_and_login("w12b_retry_a@example.com")
    headers_b = register_and_login("w12b_retry_b@example.com")

    ex = Exercise(
        language_code="en", level_code="A1", exercise_type="true_false",
        document_id="gram-en-a1-be-001", topic="verb be", error_type="verb_tense",
        prompt_payload={"statement": "She is a teacher."},
        answer_key={"answer": "true"}, explanation="Dùng is với She.",
        content_hash=f"w12b-tf-{uuid.uuid4().hex[:8]}",
        validation_status="validated", review_status="approved",
    )
    db_session.add(ex)
    db_session.commit()

    # Nhánh 1: lần 1 sai -> gợi ý cấp 1, retries_left=2, chưa lộ đáp án
    r1 = client.post(f"/api/v1/exercises/{ex.exercise_id}/retry-attempt", headers=headers_a, json={"answer": {"text": "false"}, "attempt_index": 1})
    assert r1.status_code == 201
    b1 = r1.json()
    assert b1["can_retry"] is True and b1["retries_left"] == 2 and b1["hint_level"] == 1 and b1["solution"] is None

    # Nhánh 2: lần 2 đúng -> chốt sớm, 0 ErrorEvent, lộ đáp án
    r2_ok = client.post(f"/api/v1/exercises/{ex.exercise_id}/retry-attempt", headers=headers_a, json={"answer": {"text": "true"}, "attempt_index": 2})
    assert r2_ok.status_code == 201
    b2 = r2_ok.json()
    assert b2["is_correct"] is True and b2["is_final"] is True and b2["retries_left"] == 0 and b2["solution"] is not None
    assert db_session.scalar(select(func.count()).select_from(ErrorEvent)) == 0

    # Nhánh 3: người khác (User B) đi hết 3 lần sai -> chỉ ghi đúng 1 ErrorEvent
    client.post(f"/api/v1/exercises/{ex.exercise_id}/retry-attempt", headers=headers_b, json={"answer": {"text": "false"}, "attempt_index": 1})
    r_b2 = client.post(f"/api/v1/exercises/{ex.exercise_id}/retry-attempt", headers=headers_b, json={"answer": {"text": "false"}, "attempt_index": 2})
    assert r_b2.json()["hint_level"] == 2 and r_b2.json()["retries_left"] == 1
    r_b3 = client.post(f"/api/v1/exercises/{ex.exercise_id}/retry-attempt", headers=headers_b, json={"answer": {"text": "false"}, "attempt_index": 3})
    assert r_b3.json()["is_final"] is True and r_b3.json()["solution"] is not None
    assert db_session.scalar(select(func.count()).select_from(ErrorEvent)) == 1
    assert db_session.scalar(select(func.count()).select_from(TopicMastery)) == 2

    # Nhánh 4: Cookie auth thiếu CSRF header -> 403
    token_b = headers_b["Authorization"].split(" ", 1)[1]
    client.cookies.set("access_token", token_b)
    client.cookies.set("csrf_token", "valid-csrf")
    r_csrf = client.post(f"/api/v1/exercises/{ex.exercise_id}/retry-attempt", json={"answer": {"text": "true"}, "attempt_index": 1})
    assert r_csrf.status_code == 403
    client.cookies.clear()

    # Nhánh 5: Quá giới hạn tốc độ -> 429
    from app.core.rate_limit import Decision
    monkeypatch.setattr(client.app.state.limits.exercise_submit_minute, "hit", lambda _k: Decision(False, 12.0))
    r_429 = client.post(f"/api/v1/exercises/{ex.exercise_id}/retry-attempt", headers=headers_a, json={"answer": {"text": "true"}, "attempt_index": 1})
    assert r_429.status_code == 429
    assert r_429.json()["error"]["code"] == "exercise_rate_limited"


def test_kids_topics_flag_and_next_exercise_diversity(client, register_and_login, db_session, monkeypatch) -> None:
    headers = register_and_login("w12b_flags@example.com")
    settings = get_settings()

    # 1) SHOW_UNREVIEWED_CONTENT=false -> /kids-topics trả rỗng, không 500
    monkeypatch.setattr(settings, "show_unreviewed_content", False)
    r_off = client.get("/api/v1/kids-topics", headers=headers)
    assert r_off.status_code == 200 and r_off.json()["items"] == []

    # 2) SHOW_UNREVIEWED_CONTENT=true -> trả 8 chủ đề
    monkeypatch.setattr(settings, "show_unreviewed_content", True)
    r_on = client.get("/api/v1/kids-topics", headers=headers)
    assert r_on.status_code == 200 and len(r_on.json()["items"]) == 8

    # 3) /exercises/next lọc bài kids_topics unreviewed khi cờ false & chạy arrange_diverse_session
    monkeypatch.setattr(settings, "show_unreviewed_content", False)
    kt_ex = Exercise(
        language_code="en", level_code="A1", exercise_type="match_pairs",
        document_id="gram-en-a1-articles-003", topic="Animals", error_type="vocabulary",
        prompt_payload={"left": ["cat", "dog", "bird", "fish"], "right": ["mèo", "chó", "chim", "cá"], "source_kind": "kids_topics", "source_review_status": "unreviewed"},
        answer_key={"pairs": {"cat": "mèo", "dog": "chó", "bird": "chim", "fish": "cá"}},
        explanation="Nối cặp.", content_hash=f"kt-hidden-{uuid.uuid4().hex[:8]}",
        validation_status="validated", review_status="approved",
    )
    ok_ex = Exercise(
        language_code="en", level_code="A1", exercise_type="true_false",
        document_id="gram-en-a1-be-001", topic="verb be", error_type="verb_tense",
        prompt_payload={"statement": "She is happy.", "source_kind": "grammar_lessons"},
        answer_key={"answer": "true"}, explanation="Đúng.",
        content_hash=f"kt-ok-{uuid.uuid4().hex[:8]}",
        validation_status="validated", review_status="approved",
    )
    db_session.add_all([kt_ex, ok_ex])
    db_session.commit()

    r_next = client.get("/api/v1/exercises/next", headers=headers)
    assert r_next.status_code == 200
    assert r_next.json()["exercise_id"] == str(ok_ex.exercise_id)

    # Khi lọc đích danh dạng match_pairs (từ kids_topics unreviewed): cờ false -> 404, cờ true -> 200
    r_mp_hidden = client.get("/api/v1/exercises/next?type=match_pairs", headers=headers)
    assert r_mp_hidden.status_code == 404
    monkeypatch.setattr(settings, "show_unreviewed_content", True)
    r_mp_shown = client.get("/api/v1/exercises/next?type=match_pairs", headers=headers)
    assert r_mp_shown.status_code == 200 and r_mp_shown.json()["exercise_id"] == str(kt_ex.exercise_id)
    monkeypatch.setattr(settings, "show_unreviewed_content", False)

    # 4) /practice/sets khi kho rỗng -> total=0 + notice_vi trung thực
    r_empty = client.post("/api/v1/practice/sets", headers=headers, json={"target_error_type": "nonexistent_err", "size": 5})
    assert r_empty.status_code == 201
    assert r_empty.json()["total"] == 0 and r_empty.json()["notice_vi"]
