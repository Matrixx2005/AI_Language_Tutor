"""Tuần 12C (Mục 5): 6 test tối thiểu — chất lượng listen_choose, chống rò đáp án công khai,
chống cặp cùng nguồn câu (source_key), --rebuild an toàn và CSV duyệt đủ cột/trống quyet_dinh.
"""
from __future__ import annotations

import csv
import sys
import uuid
from pathlib import Path

from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import build_kids_exercises as bke  # noqa: E402
import review_exercises_csv as recsv  # noqa: E402
from app.exercises.kids_types import (  # noqa: E402
    arrange_diverse_session,
    is_complete_sentence,
    sentence_word_tokens,
    validate_kids_exercise,
)
from app.learning.practice_sets import PracticeCandidate, build_practice_set  # noqa: E402
from app.models import Exercise, ExerciseAttempt, User  # noqa: E402
from app.services.exercises import FORBIDDEN_PUBLIC_PROMPT_KEYS  # noqa: E402


def _find_forbidden_keys(obj: object, path: str = "") -> list[str]:
    found: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            cur = f"{path}.{k}" if path else str(k)
            if k in FORBIDDEN_PUBLIC_PROMPT_KEYS:
                found.append(cur)
            found.extend(_find_forbidden_keys(v, cur))
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            found.extend(_find_forbidden_keys(item, f"{path}[{i}]"))
    return found


def test_1_listen_choose_rejects_phrases_and_mismatched_distractors() -> None:
    # Cụm từ rời phải bị từ chối
    for phrase in (
        "two children",
        "easier",
        "the tallest",
        "much information or a lot of information",
        "book/books",
        "Red apple",
    ):
        assert is_complete_sentence(phrase) is False, f"Phải từ chối cụm từ: {phrase}"

    errs_phrase = validate_kids_exercise(
        "listen_choose",
        {"speak_text": "two children", "options": ["two children", "easier", "the tallest"]},
        {"answer": "two children"},
    )
    assert "listen_choose_not_complete_sentence" in errs_phrase

    # Câu quá lệch độ dài (> ±2 từ) bị từ chối
    errs_len = validate_kids_exercise(
        "listen_choose",
        {
            "speak_text": "She is happy.",
            "options": [
                "She is happy.",
                "He is tired.",
                "We are ready.",
                "She is studying English at the library every single evening with her friends.",
            ],
        },
        {"answer": "She is happy."},
    )
    assert "listen_choose_option_length_mismatch" in errs_len

    # Lệch loại câu (câu hỏi vs câu trần thuật) bị từ chối
    errs_kind = validate_kids_exercise(
        "listen_choose",
        {
            "speak_text": "She is happy.",
            "options": ["She is happy.", "He is tired.", "Are you ready?"],
        },
        {"answer": "She is happy."},
    )
    assert "listen_choose_option_kind_mismatch" in errs_kind


def test_2_all_built_listen_choose_options_are_complete_sentences_and_no_wrong_index_leaked() -> None:
    specs, _stats = bke.build_candidate_specs_with_stats(include_kids_topics=False)
    lc_specs = [s for s in specs if s["exercise_type"] == "listen_choose"]
    assert len(lc_specs) >= 8

    for s in lc_specs:
        speak = s["prompt_payload"]["speak_text"]
        ans = s["answer_key"]["answer"]
        opts = s["prompt_payload"]["options"]
        assert is_complete_sentence(speak)
        assert is_complete_sentence(ans)
        ans_len = len(sentence_word_tokens(ans))
        for o in opts:
            assert is_complete_sentence(o)
            assert abs(len(sentence_word_tokens(o)) - ans_len) <= 2

    # fix_the_sentence: wrong_index chỉ nằm ở answer_key, KHÔNG nằm trong prompt_payload
    fx_specs = [s for s in specs if s["exercise_type"] == "fix_the_sentence"]
    assert len(fx_specs) >= 5
    for s in fx_specs:
        assert "wrong_index" not in s["prompt_payload"]
        assert isinstance(s["answer_key"].get("wrong_index"), int)
        assert s["generation_meta"].get("source_key")


def test_3_public_api_never_leaks_answer_keys_across_all_types(client, register_and_login, db_session) -> None:
    headers = register_and_login("w12c_noleak@example.com")
    types_to_seed = (
        ("mcq", {"question": "Pick one", "options": ["a", "b"], "answer": "a"}, {"answer": "a"}),
        ("cloze", {"sentence": "She ___ happy.", "accepted": ["is"]}, {"accepted": ["is"]}),
        ("reorder", {"tokens": ["She", "is", "happy"], "accepted": ["She is happy"]}, {"accepted": ["She is happy"]}),
        ("true_false", {"statement": "She is happy.", "answer": "true", "explanation": "secret"}, {"answer": "true"}),
        ("word_order_kids", {"tokens": ["She", "is", "happy"], "accepted": ["She is happy"]}, {"accepted": ["She is happy"]}),
        ("fix_the_sentence", {"tokens": ["She", "are", "happy"], "wrong_index": 1, "accepted_replacements": ["is"]}, {"wrong_index": 1, "accepted_replacements": ["is"]}),
        ("listen_choose", {"speak_text": "She is happy.", "options": ["She is happy.", "He is tired.", "We are ready."], "answer": "She is happy."}, {"answer": "She is happy."}),
    )
    for etype, payload, key in types_to_seed:
        db_session.add(
            Exercise(
                language_code="en",
                level_code="A1",
                exercise_type=etype,
                document_id="gram-en-a1-be-001",
                topic="verb be",
                error_type="verb_tense",
                prompt_payload=payload,
                answer_key=key,
                explanation="Giải thích bí mật.",
                content_hash=f"w12c-leak-{etype}-{uuid.uuid4().hex[:8]}",
                validation_status="validated",
                review_status="approved",
            )
        )
    db_session.commit()

    # 1) Kiểm tra GET /api/v1/exercises/next cho từng dạng
    for etype, _, _ in types_to_seed:
        r = client.get(f"/api/v1/exercises/next?type={etype}", headers=headers)
        assert r.status_code == 200
        leaks = _find_forbidden_keys(r.json())
        assert leaks == [], f"Lộ khóa đáp án ở /exercises/next ({etype}): {leaks}"

    # 2) Kiểm tra POST /api/v1/practice/sets
    r_ps = client.post("/api/v1/practice/sets", headers=headers, json={"target_error_type": "verb_tense", "size": 7})
    assert r_ps.status_code == 201
    assert r_ps.json()["total"] > 0
    leaks_ps = _find_forbidden_keys(r_ps.json())
    assert leaks_ps == [], f"Lộ khóa đáp án ở /practice/sets: {leaks_ps}"


def test_4_no_same_source_sentence_pair_in_session_or_24h(client, register_and_login, db_session) -> None:
    # Unit: arrange_diverse_session và build_practice_set không bao giờ lấy 2 bài cùng source_key
    cands_dict = [
        {"id": "1", "exercise_type": "true_false", "source_key": "src-A"},
        {"id": "2", "exercise_type": "word_order_kids", "source_key": "src-A"},
        {"id": "3", "exercise_type": "fix_the_sentence", "source_key": "src-A"},
        {"id": "4", "exercise_type": "true_false", "source_key": "src-B"},
        {"id": "5", "exercise_type": "word_order_kids", "source_key": "src-C"},
    ]
    arranged = arrange_diverse_session(cands_dict, size=5, seed=1)
    sks = [x["source_key"] for x in arranged]
    assert len(sks) == len(set(sks))

    ps_cands = [
        PracticeCandidate("e1", "d1", "true_false", "verb_tense", source_key="src-A"),
        PracticeCandidate("e2", "d1", "word_order_kids", "verb_tense", source_key="src-A"),
        PracticeCandidate("e3", "d1", "fix_the_sentence", "verb_tense", source_key="src-B"),
    ]
    ps_res = build_practice_set(ps_cands, target_error_type="verb_tense", size=5, seed=1)
    ps_sks = [i.source_key for i in ps_res.items]
    assert len(ps_sks) == len(set(ps_sks)) == 2

    # API 24h: đã làm 1 bài nguồn src-X -> bài cùng nguồn src-X không xuất hiện trong /practice/sets
    headers = register_and_login("w12c_src24h@example.com")
    user = db_session.scalar(select(User).where(User.email == "w12c_src24h@example.com"))
    assert user is not None

    ex1 = Exercise(
        language_code="en", level_code="A1", exercise_type="true_false",
        document_id="gram-en-a1-be-001", topic="verb be", error_type="verb_tense",
        prompt_payload={"statement": "She is happy."}, answer_key={"answer": "true"},
        explanation="OK", content_hash=f"w12c-s1-{uuid.uuid4().hex[:8]}",
        validation_status="validated", review_status="approved",
        generation_meta={"generator": "template_v1", "source_key": "src-X"},
    )
    ex2 = Exercise(
        language_code="en", level_code="A1", exercise_type="word_order_kids",
        document_id="gram-en-a1-be-001", topic="verb be", error_type="verb_tense",
        prompt_payload={"tokens": ["happy", "is", "She"]}, answer_key={"accepted": ["She is happy"]},
        explanation="OK", content_hash=f"w12c-s2-{uuid.uuid4().hex[:8]}",
        validation_status="validated", review_status="approved",
        generation_meta={"generator": "template_v1", "source_key": "src-X"},
    )
    db_session.add_all([ex1, ex2])
    db_session.flush()
    db_session.add(
        ExerciseAttempt(
            user_id=user.user_id, exercise_id=ex1.exercise_id, language_code="en",
            answer={"text": "true"}, is_correct=True, score=1.0,
            graded_by="rule", grading_status="graded", feedback={}, error_types=[], attempt_index=1,
        )
    )
    db_session.commit()

    r = client.post("/api/v1/practice/sets", headers=headers, json={"target_error_type": "verb_tense", "size": 5})
    assert r.status_code == 201
    returned_ids = {e["exercise_id"] for e in r.json()["exercises"]}
    assert str(ex2.exercise_id) not in returned_ids


def test_5_rebuild_never_touches_gemini_approved_or_attempted(client, register_and_login, db_session) -> None:
    register_and_login("w12c_rebuild@example.com")
    user = db_session.scalar(select(User).where(User.email == "w12c_rebuild@example.com"))
    assert user is not None

    ex_gemini = Exercise(
        language_code="en", level_code="A1", exercise_type="mcq", document_id="gram-en-a1-be-001",
        topic="verb be", error_type="verb_tense", prompt_payload={"question": "Q", "options": ["a", "b"]},
        answer_key={"answer": "a"}, explanation="G", content_hash=f"w12c-gem-{uuid.uuid4().hex[:8]}",
        validation_status="validated", review_status="unreviewed",
        generation_meta={"model_id": "gemini-3.5-flash-lite"},
    )
    ex_approved = Exercise(
        language_code="en", level_code="A1", exercise_type="true_false", document_id="gram-en-a1-be-001",
        topic="verb be", error_type="verb_tense", prompt_payload={"statement": "Approved."},
        answer_key={"answer": "true"}, explanation="A", content_hash=f"w12c-app-{uuid.uuid4().hex[:8]}",
        validation_status="validated", review_status="approved",
        generation_meta={"generator": "template_v1"},
    )
    ex_attempted = Exercise(
        language_code="en", level_code="A1", exercise_type="true_false", document_id="gram-en-a1-be-001",
        topic="verb be", error_type="verb_tense", prompt_payload={"statement": "Attempted."},
        answer_key={"answer": "true"}, explanation="AT", content_hash=f"w12c-att-{uuid.uuid4().hex[:8]}",
        validation_status="validated", review_status="unreviewed",
        generation_meta={"generator": "template_v1"},
    )
    ex_retire = Exercise(
        language_code="en", level_code="A1", exercise_type="listen_choose", document_id="gram-en-a1-be-001",
        topic="verb be", error_type="verb_tense", prompt_payload={"speak_text": "two children", "options": ["two children", "a", "b"]},
        answer_key={"answer": "two children"}, explanation="OLD", content_hash=f"w12c-old-{uuid.uuid4().hex[:8]}",
        validation_status="validated", review_status="unreviewed",
        generation_meta={"generator": "template_v1"},
    )
    db_session.add_all([ex_gemini, ex_approved, ex_attempted, ex_retire])
    db_session.flush()
    db_session.add(
        ExerciseAttempt(
            user_id=user.user_id, exercise_id=ex_attempted.exercise_id, language_code="en",
            answer={"text": "true"}, is_correct=True, score=1.0,
            graded_by="rule", grading_status="graded", feedback={}, error_types=[], attempt_index=1,
        )
    )
    db_session.commit()

    specs = bke.build_candidate_specs(include_kids_topics=False)[:3]
    dry = bke.rebuild_template_exercises(db_session, specs, dry_run=True)
    assert dry["eligible_old_template_v1_to_retire"] == 1
    db_session.refresh(ex_retire)
    assert ex_retire.review_status == "unreviewed"  # dry_run không sửa DB

    real = bke.rebuild_template_exercises(db_session, specs, dry_run=False)
    assert real["eligible_old_template_v1_to_retire"] == 1
    retire_id = ex_retire.exercise_id
    gem_id = ex_gemini.exercise_id
    app_id = ex_approved.exercise_id
    att_id = ex_attempted.exercise_id

    # Đọc lại từ DB thật sau expire_all để chắc chắn cột reviewer và reviewed_at được ghi xuống PostgreSQL
    db_session.expire_all()
    gem_db = db_session.get(Exercise, gem_id)
    app_db = db_session.get(Exercise, app_id)
    att_db = db_session.get(Exercise, att_id)
    retire_db = db_session.get(Exercise, retire_id)
    assert gem_db is not None and gem_db.review_status == "unreviewed"
    assert app_db is not None and app_db.review_status == "approved"
    assert att_db is not None and att_db.review_status == "unreviewed"
    assert retire_db is not None
    assert retire_db.review_status == "rejected_by_human"
    assert retire_db.reviewer == "rebuild_template_v1"
    assert retire_db.reviewed_at is not None


def test_6_csv_export_columns_and_empty_quyet_dinh(db_session, tmp_path: Path) -> None:
    specs = bke.build_candidate_specs(include_kids_topics=False)[:4]
    bke.insert_specs(db_session, specs, dry_run=False)
    out_csv = tmp_path / "review_w12c.csv"
    count = recsv.export_unreviewed_csv(db_session, out_csv)
    assert count >= 4

    with out_csv.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        assert reader.fieldnames == recsv.CSV_COLUMNS
        rows = list(reader)
        assert len(rows) == count
        assert any(r["nguon_goc"] == "template_v1" for r in rows)
        assert all(r["quyet_dinh"] == "" for r in rows)

    # Nếu dòng cũ đã có quyet_dinh và bài còn hiệu lực -> xuất lại phải giữ nguyên quyet_dinh đó
    kept_id = rows[0]["exercise_id"]
    rows[0]["quyet_dinh"] = "Giữ"
    with out_csv.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=recsv.CSV_COLUMNS)
        w.writeheader()
        w.writerows(rows)

    recsv.export_unreviewed_csv(db_session, out_csv)
    with out_csv.open("r", encoding="utf-8-sig", newline="") as fh:
        rows2 = list(csv.DictReader(fh))
    by_id = {r["exercise_id"]: r["quyet_dinh"] for r in rows2}
    assert by_id[kept_id] == "Giữ"
    assert all(v == "" for k, v in by_id.items() if k != kept_id)
