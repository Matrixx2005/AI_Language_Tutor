"""Tuần 9 (Sửa nhanh 1): tính khoảng tin cậy Wilson 95% tất định trên kết quả ĐÃ LƯU
(`experiments/week9_tutor_v2_gemini.json`, chỉ ĐỌC, không sửa file kết quả) và liệt kê chính xác
các ca đã chạy / bị bỏ so với bộ 80 ca đăng ký trước (`data/evaluation/tutor_v2_eval_v1.json`).
"""
from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVAL_SET = ROOT / "data" / "evaluation" / "tutor_v2_eval_v1.json"
GEMINI_SAVED = ROOT / "experiments" / "week9_tutor_v2_gemini.json"
Z_95 = 1.959963984540054


def wilson_ci_95(k: int, n: int, z: float = Z_95) -> tuple[float, float]:
    """Khoảng tin cậy Wilson 95% cho tỉ lệ nhị phân k/n. Trả (low, high) làm tròn 4 chữ số."""
    if n <= 0:
        return (0.0, 0.0)
    k = max(0, min(k, n))
    p = k / n
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * n)) / n)) / denom
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


def summarize_saved_gemini(eval_path: Path = EVAL_SET, saved_path: Path = GEMINI_SAVED) -> dict:
    eval_cases = json.loads(eval_path.read_text(encoding="utf-8"))["cases"]
    saved = json.loads(saved_path.read_text(encoding="utf-8"))
    records = saved["records"]

    reg_by_subset = Counter(c["subset"] for c in eval_cases)
    run_ids = {r["case_id"] for r in records}
    run_by_subset = Counter(r["subset"] for r in records)
    omitted_ids = [c["case_id"] for c in eval_cases if c["case_id"] not in run_ids]

    analyze_recs = [r for r in records if r["tutor_mode"] == "analyze_text"]
    correct_recs = [r for r in analyze_recs if r["subset"] == "correct"]
    error_recs = [r for r in analyze_recs if r["subset"] in ("single_error", "multi_error")]

    json_k, json_n = sum(1 for r in analyze_recs if r.get("analysis") is not None), len(analyze_recs)
    fp_k = sum(
        1 for r in correct_recs
        if r.get("analysis") is not None and any(not s.get("is_correct", True) for s in r["analysis"].get("sentences", []))
    )
    fp_n = len(correct_recs)

    tp = 0
    fn = 0
    tax_k = 0
    tax_n = 0
    for r in error_recs:
        a = r.get("analysis")
        pred_has_err = a is not None and any(not s.get("is_correct", True) for s in a.get("sentences", []))
        if pred_has_err:
            tp += 1
            pred_types = {e["error_type"] for s in a["sentences"] for e in s.get("errors", [])}
            gold_types = set(r["gold"]["error_types"])
            tax_n += len(gold_types)
            tax_k += len(pred_types & gold_types)
        else:
            fn += 1

    prec_n = tp + fp_k
    rec_n = tp + fn

    return {
        "registered_total": len(eval_cases),
        "executed_total": len(records),
        "omitted_count": len(omitted_ids),
        "omitted_ids": omitted_ids,
        "subsets": {
            sub: {"executed": run_by_subset.get(sub, 0), "registered": reg_by_subset[sub]}
            for sub in ("correct", "single_error", "multi_error", "vocab", "compare", "check_translation")
        },
        "metrics_ci95": {
            "json_valid_rate": {"k": json_k, "n": json_n, "rate": round(json_k / json_n, 4), "wilson_95": list(wilson_ci_95(json_k, json_n))},
            "false_positive_rate_on_correct": {"k": fp_k, "n": fp_n, "rate": round(fp_k / fp_n, 4), "wilson_95": list(wilson_ci_95(fp_k, fp_n))},
            "error_detection_precision": {"k": tp, "n": prec_n, "rate": round(tp / prec_n, 4) if prec_n else 0.0, "wilson_95": list(wilson_ci_95(tp, prec_n))},
            "error_detection_recall": {"k": tp, "n": rec_n, "rate": round(tp / rec_n, 4) if rec_n else 0.0, "wilson_95": list(wilson_ci_95(tp, rec_n))},
            "taxonomy_accuracy": {"k": tax_k, "n": tax_n, "rate": round(tax_k / tax_n, 4) if tax_n else 0.0, "wilson_95": list(wilson_ci_95(tax_k, tax_n))},
        },
    }


def main() -> int:
    print(json.dumps(summarize_saved_gemini(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
