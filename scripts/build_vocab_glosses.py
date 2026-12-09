"""Tuần 10 (B1): Sinh nghĩa tiếng Việt cho ~600 từ NGSL (ưu tiên A1–A2), gom 30 từ/lời gọi (≤ 20 lời gọi).

Quy tắc an toàn ngân sách:
- Chạy `--provider fake` trước để kiểm đường ống.
- Khi `--provider gemini`: ghi sổ `experiments/week10_llm_budget.json` TRƯỚC đợt, giãn nhịp ≥ 4.5s,
  dừng NGAY sau 3 lỗi liên tiếp (429/503), không chạy bù hàng loạt.
- Mọi mục gắn nhãn `review_status="unreviewed"` ("AI soạn, chưa duyệt") và xuất 60 từ mẫu (`seed=20261202`)
  ra `docs/tuan-10/VOCAB_REVIEW.md`.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import get_settings
from app.llm.errors import LLMError
from app.llm.types import ChatMessage, LLMRequest
from app.retrieval.extended import load_ngsl
from app.services.week10 import _vocab_example_index, ngsl_approx_level

OUT_JSON = ROOT / "data" / "extended" / "vocab_glosses_vi.json"
REVIEW_MD = ROOT / "docs" / "tuan-10" / "VOCAB_REVIEW.md"
REPORT_JSON = ROOT / "experiments" / "week10_vocab_build.json"
BUDGET_JSON = ROOT / "experiments" / "week10_llm_budget.json"

_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)
_FABRICATED_RE = re.compile(r"\b(oxford|cambridge|merriam|wikipedia|http://|https://|www\.)\b", re.IGNORECASE)


def _strip_json(raw: str) -> str:
    s = _FENCE_RE.sub("", raw.strip()).strip()
    a, b = s.find("["), s.rfind("]")
    if a != -1 and b != -1 and b > a:
        return s[a : b + 1]
    return s


def validate_gloss_item(item: dict, expected_words: set[str]) -> list[str]:
    reasons: list[str] = []
    if not isinstance(item, dict):
        return ["not_a_dict"]
    w = str(item.get("word", "")).strip().lower()
    pos = str(item.get("pos", "")).strip()
    meaning = str(item.get("meaning_vi", "")).strip()
    mistake = str(item.get("common_mistake_vi", "")).strip()
    if w not in expected_words:
        reasons.append("unexpected_word")
    if not meaning or len(meaning) > 120:
        reasons.append("invalid_meaning_length")
    if len(pos) > 32:
        reasons.append("pos_too_long")
    if len(mistake) > 200:
        reasons.append("mistake_too_long")
    if _FABRICATED_RE.search(f"{meaning} {mistake}"):
        reasons.append("fabricated_source")
    return reasons


def select_600_ngsl_words() -> list[tuple[str, int]]:
    """Chọn tối đa 600 từ NGSL ưu tiên dải A1–A2 và có ≥ 1 câu ví dụ Tatoeba sạch."""
    ngsl = load_ngsl()
    ex_idx = _vocab_example_index()
    candidates = [(w, r) for w, r in sorted(ngsl.items(), key=lambda kv: kv[1]) if w in ex_idx]
    return candidates[:600]


def _record_budget_delta(delta: int, note: str) -> None:
    data = json.loads(BUDGET_JSON.read_text(encoding="utf-8"))
    data["actual_real_gemini_calls"] = int(data.get("actual_real_gemini_calls", 0)) + delta
    data["remaining_budget_calls"] = max(0, int(data["budget_cap_calls"]) - data["actual_real_gemini_calls"])
    data["batches"].append({"at": datetime.now(timezone.utc).isoformat(), "calls": delta, "note": note})
    BUDGET_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_vocab_review_md(items: list[dict], seed: int = 20261202) -> None:
    rng = random.Random(seed)
    pool = list(items)
    rng.shuffle(pool)
    sample = pool[:60]
    lines = [
        "# Duyệt mẫu 60 từ vựng NGSL tiếng Việt (Tuần 10 — B1 & D2)",
        "",
        f"- **Tổng số từ hợp lệ:** {len(items)} (nhãn `AI soạn, chưa duyệt`).",
        f"- **Mẫu ngẫu nhiên cố định:** `seed={seed}` ({len(sample)} từ).",
        "- **Lưu ý mức độ:** A1/A2/B1 là **ánh xạ xấp xỉ theo tần suất NGSL**, không phải CEFR chính thức.",
        "",
        "| # | Từ | Hạng NGSL | Mức xấp xỉ | Từ loại | Nghĩa tiếng Việt | Lỗi hay nhầm | Quyết định |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for i, it in enumerate(sample, start=1):
        m = it["meaning_vi"].replace("|", "\\|")
        cm = it.get("common_mistake_vi", "").replace("|", "\\|")
        lines.append(f"| {i} | `{it['word']}` | {it['ngsl_rank']} | {it['level']} | {it.get('pos', '')} | {m} | {cm} | [ ] |")
    REVIEW_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["fake", "gemini"], default="fake")
    parser.add_argument("--i-know-real-gemini", action="store_true",
                        help="bắt buộc khi --provider gemini (chốt chặn fail-closed)")
    parser.add_argument("--batch-size", type=int, default=30)
    parser.add_argument("--max-calls", type=int, default=20)
    parser.add_argument("--delay", type=float, default=4.5)
    args = parser.parse_args(argv)
    if args.provider == "gemini" and not args.i_know_real_gemini:
        print("TỪ CHỐI: cần --i-know-real-gemini khi dùng --provider gemini.", file=sys.stderr)
        return 2

    selected = select_600_ngsl_words()
    batches = [selected[i : i + args.batch_size] for i in range(0, len(selected), args.batch_size)][: args.max_calls]
    llm = None
    if args.provider == "gemini":
        from app.llm import build_llm_service
        settings = get_settings()
        budget = json.loads(BUDGET_JSON.read_text(encoding="utf-8"))
        if budget["remaining_budget_calls"] < len(batches):
            print(f"Không đủ ngân sách ({budget['remaining_budget_calls']} < {len(batches)})")
            return 1
        _record_budget_delta(0, f"B1 start planned={len(batches)} batches")
        llm = build_llm_service(settings.model_copy(update={"llm_provider": "gemini", "llm_max_retries": 0, "llm_fallback_model_ids": ""}))

    accepted: list[dict] = []
    rejected: list[dict] = []
    real_calls = 0
    consecutive_errors = 0
    stopped_early = False

    for b_idx, batch in enumerate(batches, start=1):
        word_list = [w for w, _ in batch]
        rank_map = dict(batch)
        expected_set = set(word_list)
        if args.provider == "fake":
            raw_text = json.dumps([
                {
                    "word": w,
                    "pos": "n/v",
                    "meaning_vi": f"nghĩa cơ bản của {w} (mẫu thử)",
                    "common_mistake_vi": "",
                }
                for w in word_list
            ], ensure_ascii=False)
        else:
            if real_calls > 0 and args.delay > 0:
                time.sleep(args.delay)
            prompt = (
                "You are an English-Vietnamese dictionary editor for Vietnamese children (A1-B1). "
                "Return ONLY a valid JSON array (no Markdown, no prose) with one object per word in the exact input list: "
                '[{"word":"...","pos":"noun|verb|adj|adv|prep|conj|pron|det","meaning_vi":"short Vietnamese meaning <= 80 chars","common_mistake_vi":"optional short tip <= 120 chars or empty string"}]. '
                "Do not cite any dictionary, book, or website."
            )
            req = LLMRequest(system_prompt=prompt, messages=(ChatMessage("user", ", ".join(word_list)),), max_output_tokens=2048)
            try:
                real_calls += 1
                _record_budget_delta(1, f"B1 batch {b_idx}/{len(batches)}")
                raw_text = llm.generate(req).text
                consecutive_errors = 0
            except LLMError as exc:
                consecutive_errors += 1
                rejected.append({"batch": b_idx, "words": word_list, "error": exc.code})
                print(f"[B1 batch {b_idx}] LLMError={exc.code} (consecutive={consecutive_errors})")
                if consecutive_errors >= 3:
                    stopped_early = True
                    print("DỪNG NGAY sau 3 lỗi liên tiếp theo quy tắc ngân sách Tuần 10!")
                    break
                continue

        try:
            arr = json.loads(_strip_json(raw_text))
            if not isinstance(arr, list):
                raise ValueError("not_list")
        except Exception as exc:
            rejected.append({"batch": b_idx, "words": word_list, "error": f"json_error:{type(exc).__name__}", "raw": raw_text[:400]})
            continue

        seen_batch: set[str] = set()
        for item in arr:
            reasons = validate_gloss_item(item, expected_set)
            w = str(item.get("word", "")).strip().lower() if isinstance(item, dict) else ""
            if reasons or w in seen_batch:
                rejected.append({"batch": b_idx, "item": item, "reasons": reasons or ["duplicate_word"]})
                continue
            seen_batch.add(w)
            rank = rank_map[w]
            accepted.append({
                "word": w,
                "ngsl_rank": rank,
                "level": ngsl_approx_level(rank),
                "pos": str(item.get("pos", "")).strip(),
                "meaning_vi": str(item.get("meaning_vi", "")).strip(),
                "common_mistake_vi": str(item.get("common_mistake_vi", "")).strip(),
                "review_status": "unreviewed",
                "label": "AI soạn, chưa duyệt",
            })

    total_attempted = len(batches) * args.batch_size
    pass_rate = round(len(accepted) / total_attempted, 4) if total_attempted else 0.0
    if args.provider == "gemini" or not OUT_JSON.is_file():
        OUT_JSON.write_text(
            json.dumps({
                "provider": args.provider,
                "review_status": "unreviewed",
                "label": "AI soạn, chưa duyệt",
                "count": len(accepted),
                "items": accepted,
            }, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        write_vocab_review_md(accepted)

    report = {
        "provider": args.provider,
        "real_calls": real_calls,
        "stopped_early_3_errors": stopped_early,
        "attempted_words": total_attempted,
        "accepted_words": len(accepted),
        "schema_pass_rate": pass_rate,
        "rejected_count": len(rejected),
        "rejected_samples": rejected[:20],
    }
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[B1 {args.provider}] calls={real_calls} accepted={len(accepted)}/{total_attempted} ({pass_rate*100:.1f}%) stopped_early={stopped_early}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
