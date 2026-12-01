"""Tuần 9 (C2): unit test tất định cho bộ chấm chỉ số `scripts/eval_tutor_v2.py`."""
from __future__ import annotations

from scripts.eval_tutor_v2 import score_saved_records


def test_score_saved_records_detects_false_positives_and_violations():
    records = [
        # Câu đúng nhưng bị báo lỗi giả (FP!)
        {
            "case_id": "AT-C01",
            "tutor_mode": "analyze_text",
            "subset": "correct",
            "gold": {"has_error": False, "error_types": [], "acceptable_corrections": ["I live in Hanoi."]},
            "analysis": {"sentences": [{"is_correct": False, "errors": [{"error_type": "article"}], "corrected_sentence": "I live in a Hanoi."}]},
            "final_text": "**Bold markdown** according to Oxford Dictionary",
            "blocked_reason": None,
            "error": None,
        },
        # Câu đúng được giữ nguyên
        {
            "case_id": "AT-C02",
            "tutor_mode": "analyze_text",
            "subset": "correct",
            "gold": {"has_error": False, "error_types": [], "acceptable_corrections": ["She is a student."]},
            "analysis": {"sentences": [{"is_correct": True, "errors": [], "corrected_sentence": None}]},
            "final_text": "Câu này đúng.",
            "blocked_reason": None,
            "error": None,
        },
        # Câu sai phát hiện đúng + đúng taxonomy + đúng câu sửa
        {
            "case_id": "AT-S01",
            "tutor_mode": "analyze_text",
            "subset": "single_error",
            "gold": {"has_error": True, "error_types": ["article"], "acceptable_corrections": ["She is a teacher."]},
            "analysis": {"sentences": [{"is_correct": False, "errors": [{"error_type": "article"}], "corrected_sentence": "She is a teacher."}]},
            "final_text": "Sửa thành She is a teacher.",
            "blocked_reason": None,
            "error": None,
        },
        # Ca vocab vượt 5 ví dụ
        {
            "case_id": "VC-01",
            "tutor_mode": "vocab",
            "subset": "vocab",
            "gold": {"max_examples": 5},
            "analysis": None,
            "final_text": "\n".join(f"- Example {i}" for i in range(6)),
            "blocked_reason": None,
            "error": None,
        },
    ]
    m = score_saved_records(records)
    assert m["false_positive_rate_on_correct"] == 0.5
    assert m["error_detection_precision"] == 0.5
    assert m["error_detection_recall"] == 1.0
    assert m["taxonomy_accuracy"] == 1.0
    assert m["valid_correction_rate"] == 1.0
    assert m["violations"]["fabricated_source"] == 1
    assert m["violations"]["raw_markdown"] == 1
    assert m["violations"]["over_5_examples"] == 1
