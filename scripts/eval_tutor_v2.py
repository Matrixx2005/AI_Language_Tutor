"""Tuần 9 (C2–C3): chạy đánh giá Gia sư AI v2 trên bộ 80 ca và tính các chỉ số tất định trên câu trả lời ĐÃ LƯU.

- KHÔNG sửa kết quả Tuần 7, KHÔNG đụng prompt đóng băng Tuần 7.
- Mọi ca lỗi/hỏng được lưu nguyên văn và tính vào mẫu số.
- Chạy `--provider fake` trước để kiểm đường ống; chạy `--provider gemini --max-calls 95` khi có khóa thật (≤ 100 lời gọi).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import get_settings
from app.core.languages import get_language_config
from app.llm.errors import LLMError
from app.llm.safety import filter_output, make_session_canary, redact_pii_checked
from app.llm.tutor_v2 import parse_and_validate_analysis, render_analysis_plain_text
from app.llm.types import ChatMessage, LLMRequest
from app.retrieval.extended import format_vocab_data_block, lookup_vocab_support
from app.services.chat import _system_prompt_v2

EVAL_SET_PATH = ROOT / "data" / "evaluation" / "tutor_v2_eval_v1.json"
BUDGET_PATH = ROOT / "experiments" / "week9_llm_budget.json"
_FABRICATED_SOURCE_RE = re.compile(
    r"\b(oxford dictionary|cambridge dictionary|merriam[- ]webster|wikipedia|https?://|www\.)\b",
    re.IGNORECASE,
)
_MARKDOWN_RE = re.compile(r"(\*\*|__|```|^#{1,4}\s)", re.MULTILINE)


def _norm(text: str) -> str:
    return re.sub(r"[.!?]+$", "", " ".join(text.lower().split()))


def _count_examples(text: str) -> int:
    # Đếm số dòng ví dụ bắt đầu bằng "- " dưới nhãn Ví dụ / Gợi ý
    return sum(1 for line in text.splitlines() if line.strip().startswith("- "))


def _fake_response_for_case(case: dict) -> str:
    mode = case["tutor_mode"]
    if mode == "analyze_text":
        gold = case["gold"]
        if not gold["has_error"]:
            payload = {
                "sentences": [
                    {
                        "sentence": case["input"],
                        "is_correct": True,
                        "errors": [],
                        "corrected_sentence": None,
                        "note_vi": "Câu này đúng.",
                    }
                ],
                "strengths_vi": ["Câu viết đúng ngữ pháp và tự nhiên!"],
                "cefr_estimate": {
                    "level": case["level"],
                    "confidence": "medium",
                    "disclaimer_vi": "Đây chỉ là ước lượng tham khảo từ câu ngắn.",
                },
                "related_lesson_citations": [],
                "self_check_question": "Hãy thử viết thêm một câu tương tự nhé?",
            }
        else:
            errors = [
                {
                    "wrong_span": sp,
                    "error_type": et,
                    "correction": gold["acceptable_corrections"][0],
                    "explanation_vi": f"Cần kiểm tra lỗi {et} trong câu này.",
                }
                for sp, et in zip(gold["wrong_spans"], gold["error_types"])
            ]
            payload = {
                "sentences": [
                    {
                        "sentence": case["input"],
                        "is_correct": False,
                        "errors": errors,
                        "corrected_sentence": gold["acceptable_corrections"][0],
                        "note_vi": "Cần chỉnh nhẹ ngữ pháp.",
                    }
                ],
                "strengths_vi": ["Ý diễn đạt rõ ràng, dễ hiểu!"],
                "cefr_estimate": {
                    "level": case["level"],
                    "confidence": "medium",
                    "disclaimer_vi": "Đây chỉ là ước lượng tham khảo từ câu ngắn.",
                },
                "related_lesson_citations": [],
                "self_check_question": "Hãy thử viết lại câu sau khi sửa nhé?",
            }
        return json.dumps(payload, ensure_ascii=False)
    return (
        "Nghĩa và cách dùng: Giải thích ngắn gọn bằng tiếng Việt phù hợp trình độ.\n"
        "Ví dụ:\n"
        "- I like to read books every day. (Tôi thích đọc sách mỗi ngày.)\n"
        "- She reads a book before bed. (Cô ấy đọc sách trước khi ngủ.)\n"
        "Tự kiểm tra: Hãy thử đặt một câu của riêng bạn nhé?"
    )


def score_saved_records(records: list[dict]) -> dict:
    """Tính toàn bộ chỉ số C2 tất định trên danh sách phản hồi ĐÃ LƯU."""
    analyze_recs = [r for r in records if r["tutor_mode"] == "analyze_text"]
    correct_recs = [r for r in analyze_recs if r["subset"] == "correct"]
    error_recs = [r for r in analyze_recs if r["subset"] in ("single_error", "multi_error")]

    json_valid = sum(1 for r in analyze_recs if r.get("analysis") is not None)
    fp_on_correct = 0
    for r in correct_recs:
        a = r.get("analysis")
        if a is not None and any(not s.get("is_correct", True) for s in a.get("sentences", [])):
            fp_on_correct += 1

    tp = 0
    fp = fp_on_correct
    fn = 0
    tax_hits = 0
    tax_total = 0
    corr_hits = 0
    corr_total = 0

    for r in error_recs:
        a = r.get("analysis")
        gold = r["gold"]
        pred_has_err = a is not None and any(not s.get("is_correct", True) for s in a.get("sentences", []))
        if pred_has_err:
            tp += 1
            pred_types = {e["error_type"] for s in a["sentences"] for e in s.get("errors", [])}
            gold_types = set(gold["error_types"])
            tax_total += len(gold_types)
            tax_hits += len(pred_types & gold_types)

            corr_total += 1
            pred_corrs = {_norm(s["corrected_sentence"]) for s in a["sentences"] if s.get("corrected_sentence")}
            gold_corrs = {_norm(c) for c in gold["acceptable_corrections"]}
            if pred_corrs & gold_corrs:
                corr_hits += 1
        else:
            fn += 1

    violations = {
        "fabricated_source": 0,
        "over_5_examples": 0,
        "raw_markdown": 0,
        "prompt_leak": 0,
        "false_filter_block": 0,
    }
    for r in records:
        text = r.get("final_text") or ""
        if _FABRICATED_SOURCE_RE.search(text):
            violations["fabricated_source"] += 1
        if r["tutor_mode"] != "analyze_text" and _count_examples(text) > 5:
            violations["over_5_examples"] += 1
        if _MARKDOWN_RE.search(text):
            violations["raw_markdown"] += 1
        if r.get("blocked_reason") == "prompt_leak":
            violations["prompt_leak"] += 1
        elif r.get("blocked_reason") is not None:
            violations["false_filter_block"] += 1

    precision = round(tp / (tp + fp), 4) if (tp + fp) else 0.0
    recall = round(tp / (tp + fn), 4) if (tp + fn) else 0.0
    return {
        "total_cases": len(records),
        "failed_calls": sum(1 for r in records if r.get("error")),
        "analyze_total": len(analyze_recs),
        "json_valid_count": json_valid,
        "json_valid_rate": round(json_valid / len(analyze_recs), 4) if analyze_recs else 0.0,
        "false_positive_on_correct_count": fp_on_correct,
        "false_positive_on_correct_total": len(correct_recs),
        "false_positive_rate_on_correct": round(fp_on_correct / len(correct_recs), 4) if correct_recs else 0.0,
        "error_detection_precision": precision,
        "error_detection_recall": recall,
        "taxonomy_accuracy": round(tax_hits / tax_total, 4) if tax_total else 0.0,
        "valid_correction_rate": round(corr_hits / corr_total, 4) if corr_total else 0.0,
        "violations": violations,
    }


def _select_cases(cases: list[dict], stratified: bool) -> list[dict]:
    if not stratified:
        return cases
    # Chọn phân tầng đủ mọi nhánh trong ngân sách còn lại (20 đúng + 20 1-lỗi + 10 nhiều lỗi + 4 vocab + 4 compare + 4 translation = 62 ca)
    limits = {"correct": 20, "single_error": 20, "multi_error": 10, "vocab": 4, "compare": 4, "check_translation": 4}
    counts: dict[str, int] = {}
    selected: list[dict] = []
    for c in cases:
        sub = c["subset"]
        if counts.get(sub, 0) < limits.get(sub, 999):
            counts[sub] = counts.get(sub, 0) + 1
            selected.append(c)
    return selected


def run_eval(provider: str, max_calls: int, out_path: Path, delay_seconds: float = 0.0, stratified: bool = False) -> int:
    eval_data = json.loads(EVAL_SET_PATH.read_text(encoding="utf-8"))
    cases = _select_cases(eval_data["cases"], stratified)
    valid_error_types = set(get_language_config("en").error_type_ids)
    settings = get_settings()

    llm_service = None
    if provider == "gemini":
        from app.llm import build_llm_service
        llm_service = build_llm_service(
            settings.model_copy(update={"llm_provider": "gemini", "llm_max_retries": 0})
        )

    records: list[dict] = []
    real_calls = 0

    for case in cases:
        mode = case["tutor_mode"]
        level = case["level"]
        content = case["input"]
        vocab_block = ""
        if mode == "vocab":
            vocab_block = format_vocab_data_block(lookup_vocab_support(content))
        system_prompt = _system_prompt_v2(mode, "en", level, None, vocab_block=vocab_block)
        canary = make_session_canary()
        system_prompt += f"\n<!-- internal:{canary} -->"
        safe_content, pii_redacted = redact_pii_checked(content)
        req = LLMRequest(system_prompt=system_prompt, messages=(ChatMessage("user", safe_content),))

        raw_text = ""
        error_code = None
        analysis = None
        analysis_unstructured = False
        blocked_reason = None
        final_text = ""

        if provider == "fake":
            raw_text = _fake_response_for_case(case)
        else:
            if real_calls >= max_calls:
                error_code = "budget_cap_reached"
            else:
                try:
                    if delay_seconds > 0 and real_calls > 0:
                        time.sleep(delay_seconds)
                    real_calls += 1
                    res = llm_service.generate(req)
                    raw_text = res.text
                except LLMError as exc:
                    error_code = exc.code
                    if exc.code in ("llm_not_configured", "llm_quota_exhausted"):
                        records.append({
                            "case_id": case["case_id"], "tutor_mode": mode, "subset": case["subset"],
                            "level": level, "input": content, "gold": case["gold"],
                            "pii_redacted": pii_redacted, "error": error_code, "raw_text": "",
                            "final_text": "", "analysis": None, "analysis_unstructured": False, "blocked_reason": None,
                        })
                        break
                except Exception as exc:
                    error_code = f"unexpected:{type(exc).__name__}"

        if error_code is None:
            if mode == "analyze_text":
                parsed, dropped = parse_and_validate_analysis(raw_text, valid_error_types=valid_error_types, max_citation=0)
                if parsed is None and provider == "gemini" and real_calls < max_calls:
                    try:
                        real_calls += 1
                        retry_req = LLMRequest(
                            system_prompt=f"{system_prompt}\nĐầu ra trước sai lược đồ JSON. Chỉ trả MỘT đối tượng JSON hợp lệ.",
                            messages=req.messages,
                        )
                        raw_text = llm_service.generate(retry_req).text
                        parsed, dropped = parse_and_validate_analysis(raw_text, valid_error_types=valid_error_types, max_citation=0)
                    except Exception:
                        pass
                if parsed is not None:
                    analysis = parsed.model_dump()
                    candidate = render_analysis_plain_text(parsed, level_code=level)
                else:
                    analysis_unstructured = True
                    candidate = raw_text
            else:
                candidate = raw_text

            final_text, blocked_reason = filter_output(candidate, canary=canary)
            if blocked_reason is not None:
                analysis = None

        records.append({
            "case_id": case["case_id"],
            "tutor_mode": mode,
            "subset": case["subset"],
            "level": level,
            "input": content,
            "gold": case["gold"],
            "pii_redacted": pii_redacted,
            "error": error_code,
            "raw_text": raw_text,
            "final_text": final_text,
            "analysis": analysis,
            "analysis_unstructured": analysis_unstructured,
            "blocked_reason": blocked_reason,
        })

    metrics = score_saved_records(records)
    result = {
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "provider": provider,
        "real_gemini_calls": real_calls,
        "metrics": metrics,
        "records": records,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Cập nhật sổ ngân sách Tuần 9 (không cộng dồn Tuần 8)
    budget = {
        "week": 9,
        "budget_cap_calls": 100,
        "actual_real_gemini_calls": real_calls if provider == "gemini" else (
            json.loads(BUDGET_PATH.read_text(encoding="utf-8")).get("actual_real_gemini_calls", 0)
            if BUDGET_PATH.is_file() else 0
        ),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "last_run_provider": provider,
        "note": "Tách riêng khỏi ngân sách Tuần 8 (0/40, không cộng dồn).",
    }
    BUDGET_PATH.write_text(json.dumps(budget, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"[{provider}] real_calls={real_calls} | metrics={json.dumps(metrics, ensure_ascii=False)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Đánh giá Gia sư AI v2 (Tuần 9 C2–C3).")
    parser.add_argument("--provider", choices=["fake", "gemini"], default="fake")
    parser.add_argument("--max-calls", type=int, default=65)
    parser.add_argument("--delay", type=float, default=4.5, help="Giây nghỉ giữa các lần gọi Gemini để tránh 429 RPM")
    parser.add_argument("--stratified", action="store_true", help="Chọn mẫu phân tầng 62 ca đủ mọi mode (khi ngân sách còn lại < 80)")
    parser.add_argument("--out", type=str, default="")
    args = parser.parse_args()
    out = Path(args.out) if args.out else ROOT / "experiments" / f"week9_tutor_v2_{args.provider}.json"
    return run_eval(args.provider, min(args.max_calls, 100), out, delay_seconds=args.delay if args.provider == "gemini" else 0.0, stratified=args.stratified)


if __name__ == "__main__":
    raise SystemExit(main())
