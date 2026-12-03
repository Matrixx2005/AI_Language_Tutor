"""Tuần 12D (Mục 2): Test toàn diện cho scripts/apply_reviewed_xlsx.py."""
from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path

import pytest
from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import apply_reviewed_xlsx as arx  # noqa: E402
from app.models import Exercise, ExerciseAttempt, User  # noqa: E402


def test_round_trip_parse_all_9_types() -> None:
    samples = [
        ("mcq", {"question": "She ___ happy.", "options": ["am", "is", "are", "be"]}, {"answer": "is"}),
        ("cloze", {"sentence": "I ___ to school."}, {"accepted": ["go", "walk"]}),
        ("reorder", {"tokens": ["is", "She", "happy."]}, {"accepted": ["She is happy."]}),
        ("error_correction", {"sentence": "He are tall."}, {"accepted": ["He is tall."], "wrong_span": "are", "correction": "is"}),
        ("translate_vi_en", {"source_vi": "Cô ấy vui."}, {"reference": "She is happy.", "rubric": ["Dùng is", "Đúng nghĩa"]}),
        ("true_false", {"statement": 'Câu "She is happy." viết đúng.', "sentence": "She is happy."}, {"answer": "true"}),
        ("word_order_kids", {"tokens": ["happy", "is", "She"]}, {"accepted": ["She is happy."]}),
        ("listen_choose", {"speak_text": "She is happy.", "options": ["She is happy.", "He is tired.", "We are ready."]}, {"answer": "She is happy."}),
        ("fix_the_sentence", {"tokens": ["She", "are", "happy"], "choices": ["is", "are"], "wrong_index": 1}, {"accepted_replacements": ["is"]}),
    ]
    for etype, payload, key in samples:
        de, da = arx.render_display_fields(etype, payload, key)
        parsed = arx.parse_display_to_structured(etype, de, da, "Giải thích ngắn.", payload, key)
        assert parsed.explanation == "Giải thích ngắn."
        assert "wrong_index" not in parsed.prompt_payload
        if etype == "fix_the_sentence":
            assert parsed.answer_key["wrong_index"] == 1
            assert parsed.answer_key["accepted_replacements"] == ["is"]
        else:
            assert parsed.answer_key == key


def test_refuse_ambiguous_and_structural_changes() -> None:
    # 1) MCQ đổi chữ đáp án không khớp option
    with pytest.raises(arx.ParseRefusal, match="mcq_answer_text_mismatch_option"):
        arx.parse_display_to_structured(
            "mcq", "Q?\nA. a\nB. b\nC. c\nD. d", "A. b", "GT",
            {"question": "Q?", "options": ["a", "b", "c", "d"]}, {"answer": "a"},
        )

    # 2) Reorder đổi tập tokens
    with pytest.raises(arx.ParseRefusal, match="reorder_tokens_structure_changed"):
        arx.parse_display_to_structured(
            "reorder", "Sắp xếp thành câu đúng:\nHe / is / tall", "He is tall", "GT",
            {"tokens": ["She", "is", "tall"]}, {"accepted": ["She is tall"]},
        )

    # 3) True/False đảo cực đáp án
    with pytest.raises(arx.ParseRefusal, match="true_false_answer_polarity_changed"):
        arx.parse_display_to_structured(
            "true_false", 'Câu "She is happy." viết đúng.', "SAI", "GT",
            {"statement": 'Câu "She is happy." viết đúng.'}, {"answer": "true"},
        )

    # 4) fix_the_sentence đổi tokens
    with pytest.raises(arx.ParseRefusal, match="fix_sentence_tokens_structure_changed"):
        arx.parse_display_to_structured(
            "fix_the_sentence", "Bấm vào từ sai rồi chọn từ đúng:\nHe are happy\nLựa chọn: is / are", "is", "GT",
            {"tokens": ["She", "are", "happy"], "choices": ["is", "are"], "wrong_index": 1}, {"accepted_replacements": ["is"]},
        )


def test_atomic_abort_skip_refused_dry_run_hash_conflict_and_attempt_guard(
    client, register_and_login, db_session, tmp_path: Path
) -> None:
    register_and_login("w12d_apply@example.com")
    user = db_session.scalar(select(User).where(User.email == "w12d_apply@example.com"))
    assert user is not None

    # 1) Bài hợp lệ sẽ sửa & approve
    ex_ok = Exercise(
        language_code="en", level_code="A1", exercise_type="mcq", document_id="gram-en-a1-be-001",
        topic="verb be", error_type="subject_verb_agreement",
        prompt_payload={"question": "She ___ a student.", "options": ["am", "is", "are", "be"]},
        answer_key={"answer": "is"}, explanation="Cũ (Bài: gram-en-a1-be-001)",
        content_hash=f"w12d-ok-{uuid.uuid4().hex[:8]}", validation_status="validated", review_status="unreviewed",
    )
    # 2) Bài sẽ đánh dấu Bỏ -> rejected_by_human
    ex_rej = Exercise(
        language_code="en", level_code="A1", exercise_type="true_false", document_id="gram-en-a1-be-001",
        topic="verb be", error_type="subject_verb_agreement",
        prompt_payload={"statement": 'Câu "two children." viết đúng.'},
        answer_key={"answer": "true"}, explanation="Cũ",
        content_hash=f"w12d-rej-{uuid.uuid4().hex[:8]}", validation_status="validated", review_status="unreviewed",
    )
    # 3) Bài đã có attempt và bị đổi đáp án -> REFUSE
    ex_att = Exercise(
        language_code="en", level_code="A1", exercise_type="cloze", document_id="gram-en-a1-be-001",
        topic="verb be", error_type="subject_verb_agreement",
        prompt_payload={"sentence": "They ___ ready."},
        answer_key={"accepted": ["are"]}, explanation="Cũ",
        content_hash=f"w12d-att-{uuid.uuid4().hex[:8]}", validation_status="validated", review_status="unreviewed",
    )
    # 4) Bài đã approved trước đó -> KHÔNG bị đụng
    ex_already_app = Exercise(
        language_code="en", level_code="A1", exercise_type="mcq", document_id="gram-en-a1-be-001",
        topic="verb be", error_type="subject_verb_agreement",
        prompt_payload={"question": "I ___ happy.", "options": ["am", "is", "are", "be"]},
        answer_key={"answer": "am"}, explanation="Đã duyệt từ trước.",
        content_hash=f"w12d-app-{uuid.uuid4().hex[:8]}", validation_status="validated", review_status="approved",
        reviewer="original_teacher",
    )
    # 5) Bài ngoài danh sách -> KHÔNG bị đụng
    ex_unlisted = Exercise(
        language_code="en", level_code="A1", exercise_type="mcq", document_id="gram-en-a1-be-001",
        topic="verb be", error_type="subject_verb_agreement",
        prompt_payload={"question": "He ___ tall.", "options": ["am", "is", "are", "be"]},
        answer_key={"answer": "is"}, explanation="Ngoài danh sách.",
        content_hash=f"w12d-unl-{uuid.uuid4().hex[:8]}", validation_status="validated", review_status="unreviewed",
    )
    db_session.add_all([ex_ok, ex_rej, ex_att, ex_already_app, ex_unlisted])
    db_session.flush()
    db_session.add(
        ExerciseAttempt(
            user_id=user.user_id, exercise_id=ex_att.exercise_id, language_code="en",
            answer={"text": "are"}, is_correct=True, score=1.0,
            graded_by="rule", grading_status="graded", feedback={}, error_types=[], attempt_index=1,
        )
    )
    db_session.commit()

    rows = [
        {
            "STT": 1, "exercise_id": str(ex_ok.exercise_id), "quyet_dinh": "Giữ",
            "Đề bài (bé nhìn thấy)": "She ___ a happy student.\nA. am\nB. is\nC. are\nD. be",
            "Đáp án đúng": "B. is", "Giải thích": "Dùng 'is' với chủ ngữ số ít 'she'.",
        },
        {
            "STT": 2, "exercise_id": str(ex_rej.exercise_id), "quyet_dinh": "Bỏ",
            "Đề bài (bé nhìn thấy)": 'Câu "two children." viết đúng.', "Đáp án đúng": "ĐÚNG", "Giải thích": "Cụm từ",
        },
        {
            "STT": 3, "exercise_id": str(ex_att.exercise_id), "quyet_dinh": "Giữ",
            "Đề bài (bé nhìn thấy)": "They ___ ready.", "Đáp án đúng": "were\n(các đáp án được chấp nhận)",
            "Giải thích": "Đổi đáp án khi đã có attempt.",
        },
        {
            "STT": 4, "exercise_id": str(ex_already_app.exercise_id), "quyet_dinh": "Giữ",
            "Đề bài (bé nhìn thấy)": "I ___ sad.\nA. am\nB. is\nC. are\nD. be",
            "Đáp án đúng": "A. am", "Giải thích": "Không được ghi đè.",
        },
    ]

    # A) dry_run=True -> không ghi gì, báo blocked_atomic=True vì ex_att bị refuse
    res_dry = arx.apply_reviewed_rows(db_session, rows, dry_run=True)
    assert res_dry["blocked_atomic"] is True
    assert res_dry["refused_count"] == 1
    assert res_dry["refused_details"][0]["reason"] == "attempted_answer_key_changed"
    assert res_dry["applied_approve"] == 0

    # B) dry_run=False nhưng skip_refused=False -> DỪNG NGUYÊN TỬ, không ghi gì
    res_atomic = arx.apply_reviewed_rows(db_session, rows, dry_run=False, skip_refused=False)
    assert res_atomic["blocked_atomic"] is True and res_atomic["applied_approve"] == 0
    db_session.expire_all()
    assert db_session.get(Exercise, ex_ok.exercise_id).review_status == "unreviewed"

    # C) dry_run=False + skip_refused=True -> ghi các dòng hợp lệ, giữ nguyên ex_att (unreviewed), ex_already_app, ex_unlisted
    audit_file = tmp_path / "audit.jsonl"
    res_apply = arx.apply_reviewed_rows(
        db_session, rows, dry_run=False, skip_refused=True, audit_log_path=audit_file
    )
    assert res_apply["applied_approve"] == 1 and res_apply["applied_reject"] == 1

    db_session.expire_all()
    ok_db = db_session.get(Exercise, ex_ok.exercise_id)
    rej_db = db_session.get(Exercise, ex_rej.exercise_id)
    att_db = db_session.get(Exercise, ex_att.exercise_id)
    app_db = db_session.get(Exercise, ex_already_app.exercise_id)
    unl_db = db_session.get(Exercise, ex_unlisted.exercise_id)

    assert ok_db.review_status == "approved"
    assert ok_db.explanation == "Dùng 'is' với chủ ngữ số ít 'she'."
    assert ok_db.reviewer == arx.DEFAULT_REVIEWER and ok_db.reviewed_at is not None
    assert rej_db.review_status == "rejected_by_human"
    assert att_db.review_status == "unreviewed"  # bị refuse nên không đổi
    assert app_db.explanation == "Đã duyệt từ trước." and app_db.reviewer == "original_teacher"
    assert unl_db.review_status == "unreviewed"

    # Kiểm tra audit log JSONL
    log_lines = [json.loads(ln) for ln in audit_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(log_lines) == 2
    assert {e["new_status"] for e in log_lines} == {"approved", "rejected_by_human"}


def test_content_hash_conflict_refused(db_session) -> None:
    ex1 = Exercise(
        language_code="en", level_code="A1", exercise_type="cloze", document_id="gram-en-a1-be-001",
        topic="verb be", error_type="subject_verb_agreement", prompt_payload={"sentence": "She ___ happy."},
        answer_key={"accepted": ["is"]}, explanation="A",
        content_hash=f"w12d-h1-{uuid.uuid4().hex[:8]}", validation_status="validated", review_status="unreviewed",
    )
    ex2 = Exercise(
        language_code="en", level_code="A1", exercise_type="cloze", document_id="gram-en-a1-be-001",
        topic="verb be", error_type="subject_verb_agreement", prompt_payload={"sentence": "He ___ happy."},
        answer_key={"accepted": ["is"]}, explanation="B",
        content_hash=f"w12d-h2-{uuid.uuid4().hex[:8]}", validation_status="validated", review_status="unreviewed",
    )
    db_session.add_all([ex1, ex2])
    db_session.commit()

    # Sửa cả 2 thành cùng 1 đề giống nhau -> bài thứ 2 bị refuse do content_hash_conflict_in_batch
    rows = [
        {"STT": 1, "exercise_id": str(ex1.exercise_id), "quyet_dinh": "Giữ", "Đề bài (bé nhìn thấy)": "She ___ happy.", "Đáp án đúng": "is", "Giải thích": "OK"},
        {"STT": 2, "exercise_id": str(ex2.exercise_id), "quyet_dinh": "Giữ", "Đề bài (bé nhìn thấy)": "She ___ happy.", "Đáp án đúng": "is", "Giải thích": "OK"},
    ]
    res = arx.apply_reviewed_rows(db_session, rows, dry_run=True)
    assert res["refused_count"] == 1
    assert "content_hash_conflict_in_batch" in res["refused_details"][0]["reason"]
