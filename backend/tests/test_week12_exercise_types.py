"""Tuần 12 (Mục 3 & 5): Kiểm thử 5 dạng bài mới chấm bằng quy tắc và sắp xếp phiên đa dạng."""
from __future__ import annotations

from app.core.languages import get_language_config
from app.exercises.grading import grade_rule
from app.exercises.kids_types import (
    KIDS_RULE_GRADED_TYPES,
    arrange_diverse_session,
    validate_kids_exercise,
)


def test_all_5_kids_types_validate_and_grade_by_rules():
    cfg = get_language_config("en")
    assert len(KIDS_RULE_GRADED_TYPES) == 5

    # 1) match_pairs (4 cặp; đúng hết = 1.0, thiếu/sai = < 1.0, thừa cặp bị trừ)
    mp_key = {"pairs": {"cat": "con mèo", "dog": "con chó", "sun": "mặt trời", "book": "quyển sách"}}
    assert validate_kids_exercise("match_pairs", {}, mp_key) == []
    assert validate_kids_exercise("match_pairs", {}, {"pairs": {"a": "1", "b": "2"}}) != []
    r_ok = grade_rule("match_pairs", {}, mp_key, {"pairs": mp_key["pairs"]}, cfg)
    assert r_ok.is_correct is True and r_ok.score == 1.0 and r_ok.needs_llm is False
    r_part = grade_rule("match_pairs", {}, mp_key, {"pairs": {"cat": "con mèo", "dog": "sai", "extra": "thừa"}}, cfg)
    assert r_part.is_correct is False and 0.0 <= r_part.score < 0.5

    # 2) true_false
    tf_p, tf_k = {"statement": "She is a student."}, {"answer": "true"}
    assert validate_kids_exercise("true_false", tf_p, tf_k) == []
    assert grade_rule("true_false", tf_p, tf_k, {"text": "true"}, cfg).is_correct is True
    assert grade_rule("true_false", tf_p, tf_k, {"text": "false"}, cfg).is_correct is False

    # 3) listen_choose (câu hoàn chỉnh + cùng độ dài ±2 từ)
    lc_p = {
        "speak_text": "I have a blue bag.",
        "options": [
            "I have a blue bag.",
            "She has a red hat.",
            "He has a green pen.",
            "We have a yellow cup.",
        ],
    }
    lc_k = {"answer": "I have a blue bag."}
    assert validate_kids_exercise("listen_choose", lc_p, lc_k) == []
    assert grade_rule("listen_choose", lc_p, lc_k, {"text": "I have a blue bag!"}, cfg).is_correct is True
    assert grade_rule("listen_choose", lc_p, lc_k, {"text": "She has a red hat."}, cfg).is_correct is False

    # 4) word_order_kids
    wo_p = {"tokens": ["like", "I", "apples", "red"]}
    wo_k = {"accepted": ["I like red apples."]}
    assert validate_kids_exercise("word_order_kids", wo_p, wo_k) == []
    assert grade_rule("word_order_kids", wo_p, wo_k, {"text": "I like red apples"}, cfg).is_correct is True
    assert grade_rule("word_order_kids", wo_p, wo_k, {"text": "I red like apples"}, cfg).is_correct is False

    # 5) fix_the_sentence (nhiều đáp án chấp nhận, điểm một phần khi chọn đúng từ sai nhưng sửa chưa đúng)
    fs_p = {"tokens": ["She", "go", "to", "school", "every", "day."], "wrong_index": 1}
    fs_k = {"accepted_replacements": ["goes", "walks"], "accepted_sentences": ["She goes to school every day."]}
    assert validate_kids_exercise("fix_the_sentence", fs_p, fs_k) == []
    assert grade_rule("fix_the_sentence", fs_p, fs_k, {"selected_index": 1, "replacement": "goes"}, cfg).is_correct is True
    assert grade_rule("fix_the_sentence", fs_p, fs_k, {"selected_index": 1, "replacement": "walks"}, cfg).is_correct is True
    r_partial = grade_rule("fix_the_sentence", fs_p, fs_k, {"selected_index": 1, "replacement": "going"}, cfg)
    assert r_partial.is_correct is False and r_partial.score == 0.5 and r_partial.reason == "right_word_wrong_fix"
    r_wrong_idx = grade_rule("fix_the_sentence", fs_p, fs_k, {"selected_index": 0, "replacement": "goes"}, cfg)
    assert r_wrong_idx.is_correct is False and r_wrong_idx.score == 0.0
    assert grade_rule("fix_the_sentence", fs_p, fs_k, {"text": "She goes to school every day."}, cfg).is_correct is True
    assert grade_rule("fix_the_sentence", fs_p, fs_k, {}, cfg).is_correct is False


def test_arrange_diverse_session_has_at_least_3_types_and_no_adjacent_duplicates():
    pool = [
        {"exercise_id": f"e-{t}-{i}", "exercise_type": t}
        for t in ("mcq", "cloze", "reorder", "true_false", "fix_the_sentence")
        for i in range(4)
    ]
    session = arrange_diverse_session(pool, size=6, seed=20261202)
    assert len(session) == 6
    types = [x["exercise_type"] for x in session]
    assert len(set(types)) >= 3
    for a, b in zip(types, types[1:]):
        assert a != b, f"Adjacent same type: {a}"
