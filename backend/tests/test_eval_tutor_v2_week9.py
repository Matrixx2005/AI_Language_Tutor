"""Tuần 9 (C2): unit test tất định cho bộ chấm chỉ số `scripts/eval_tutor_v2.py`."""
from __future__ import annotations

from scripts.eval_tutor_v2 import score_saved_records
from scripts.score_tutor_v2_ci import summarize_saved_gemini, wilson_ci_95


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


def test_wilson_ci_95_known_values_and_saved_gemini_deviation():
    assert wilson_ci_95(0, 0) == (0.0, 0.0)
    lo_fp, hi_fp = wilson_ci_95(0, 20)
    assert lo_fp == 0.0 and 0.16 <= hi_fp <= 0.165  # 0/20 -> [0.0000, 0.1611]
    lo_50, hi_50 = wilson_ci_95(50, 50)
    assert 0.925 <= lo_50 <= 0.935 and hi_50 == 1.0  # 50/50 -> [0.9287, 1.0000]
    lo_30, hi_30 = wilson_ci_95(30, 30)
    assert 0.88 <= lo_30 <= 0.89 and hi_30 == 1.0  # 30/30 -> [0.8865, 1.0000]

    summary = summarize_saved_gemini()
    assert summary["registered_total"] == 80
    assert summary["executed_total"] == 62
    assert summary["omitted_count"] == 18
    assert summary["subsets"]["single_error"] == {"executed": 20, "registered": 30}
    assert summary["subsets"]["correct"] == {"executed": 20, "registered": 20}
    assert summary["subsets"]["multi_error"] == {"executed": 10, "registered": 10}
    assert summary["subsets"]["vocab"] == {"executed": 4, "registered": 7}
    assert summary["subsets"]["compare"] == {"executed": 4, "registered": 7}
    assert summary["subsets"]["check_translation"] == {"executed": 4, "registered": 6}
