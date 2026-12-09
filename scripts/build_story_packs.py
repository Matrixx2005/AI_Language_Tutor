"""Tuần 10 (B2): Sinh 12 gói bài ngắn (4 A1, 4 A2, 4 B1; ≤ 30 lời gọi Gemini có giãn nhịp ≥ 4.5s).

- Kiểm tất định mỗi gói bằng `validate_story_pack`: 60–100 từ, NGSL ≥ 90%, đủ bản dịch Việt từng câu,
  3 câu đố MCQ hợp lệ, 0 từ nhạy cảm/PII/tên thương hiệu/người thật.
- Gói hỏng → loại bỏ và ghi nguyên nhân nguyên văn (không chỉnh tay âm thầm).
- Xuất các gói hợp lệ ra `data/extended/packs/<id>.json` và tạo `docs/tuan-10/PACKS_REVIEW.md`.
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
from app.learning.story_packs import PACKS_DIR, ngsl_coverage_ratio, validate_story_pack
from app.llm.errors import LLMError
from app.llm.types import ChatMessage, LLMRequest
from app.retrieval.extended import load_ngsl

REVIEW_MD = ROOT / "docs" / "tuan-10" / "PACKS_REVIEW.md"
REPORT_JSON = ROOT / "experiments" / "week10_packs_build.json"
BUDGET_JSON = ROOT / "experiments" / "week10_llm_budget.json"
_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)

PACK_SPECS: list[tuple[str, str, str]] = [
    ("pack-a1-01", "A1", "A Sunny Morning at School"),
    ("pack-a1-02", "A1", "My Family Dinner"),
    ("pack-a1-03", "A1", "At the Local Market"),
    ("pack-a1-04", "A1", "A Friendly Cat at Home"),
    ("pack-a2-01", "A2", "Planning a Weekend Picnic"),
    ("pack-a2-02", "A2", "Helping a New Classmate"),
    ("pack-a2-03", "A2", "A Rainy Afternoon in the Library"),
    ("pack-a2-04", "A2", "Cooking Vegetable Soup Together"),
    ("pack-b1-01", "B1", "Joining a School Science Club"),
    ("pack-b1-02", "B1", "Keeping Our Neighborhood Clean"),
    ("pack-b1-03", "B1", "Learning to Manage Study Time"),
    ("pack-b1-04", "B1", "Preparing for a Music Show"),
]


def _strip_json(raw: str) -> str:
    s = _FENCE_RE.sub("", raw.strip()).strip()
    a, b = s.find("{"), s.rfind("}")
    return s[a : b + 1] if a != -1 and b != -1 and b > a else s


def _record_budget_delta(delta: int, note: str) -> None:
    data = json.loads(BUDGET_JSON.read_text(encoding="utf-8"))
    data["actual_real_gemini_calls"] = int(data.get("actual_real_gemini_calls", 0)) + delta
    data["remaining_budget_calls"] = max(0, int(data["budget_cap_calls"]) - data["actual_real_gemini_calls"])
    data["batches"].append({"at": datetime.now(timezone.utc).isoformat(), "calls": delta, "note": note})
    BUDGET_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _fake_pack(pack_id: str, level: str, title: str) -> dict:
    return {
        "id": pack_id,
        "level": level,
        "title": title,
        "review_status": "unreviewed",
        "label": "AI soạn, chưa duyệt",
        "sentences": [
            {"en": "Every morning I wake up early and eat a warm meal with my family at home.", "vi": "Mỗi sáng tôi dậy sớm và ăn bữa ấm cùng gia đình ở nhà."},
            {"en": "After that I walk to school with my best friend and we talk about our favorite books.", "vi": "Sau đó tôi đi bộ tới trường cùng bạn thân và chúng tôi nói về những cuốn sách yêu thích."},
            {"en": "Our teacher is very kind and helps us learn new English words every single day.", "vi": "Cô giáo rất tốt bụng và giúp chúng tôi học từ tiếng Anh mới mỗi ngày."},
            {"en": "In the afternoon we play a fun game in the yard before going home to rest.", "vi": "Buổi chiều chúng tôi chơi trò chơi vui ở sân trước khi về nhà nghỉ ngơi."},
        ],
        "new_words": [
            {"word": "warm", "meaning_vi": "ấm áp"},
            {"word": "favorite", "meaning_vi": "yêu thích"},
            {"word": "yard", "meaning_vi": "sân"},
        ],
        "quizzes": [
            {"id": "q1", "question": "Who does the speaker eat with?", "options": ["Family", "Driver", "Doctor", "Farmer"], "answer": "Family", "explanation_vi": "Câu 1 nói ăn cùng gia đình.", "error_type": "other"},
            {"id": "q2", "question": "How does the speaker go to school?", "options": ["Walk", "Train", "Plane", "Boat"], "answer": "Walk", "explanation_vi": "Câu 2 nói đi bộ tới trường.", "error_type": "other"},
            {"id": "q3", "question": "Where do they play in the afternoon?", "options": ["In the yard", "In a bank", "In a shop", "On a bus"], "answer": "In the yard", "explanation_vi": "Câu 4 nói chơi ở sân.", "error_type": "preposition"},
        ],
    }


def write_packs_review_md(accepted: list[dict], rejected: list[dict]) -> None:
    lines = [
        "# Duyệt 12 gói bài ngắn (`StoryPack` — Tuần 10 B2 & D2)",
        "",
        f"- **Số gói vượt kiểm tất định:** {len(accepted)} / {len(PACK_SPECS)} (tất cả gắn nhãn `AI soạn, chưa duyệt`).",
        f"- **Số lượt sinh bị loại:** {len(rejected)} (ghi nguyên nhân chi tiết tại `experiments/week10_packs_build.json`).",
        "",
        "| # | ID | Mức | Tiêu đề | Số từ | Độ phủ NGSL | Quyết định |",
        "|---|---|---|---|---|---|---|",
    ]
    for i, p in enumerate(accepted, start=1):
        lines.append(f"| {i} | `{p['id']}` | {p['level']} | {p['title']} | {p['word_count']} | {p['ngsl_coverage']*100:.1f}% | [ ] |")
    REVIEW_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["fake", "gemini"], default="fake")
    parser.add_argument("--i-know-real-gemini", action="store_true",
                        help="bắt buộc khi --provider gemini (chốt chặn fail-closed)")
    parser.add_argument("--max-calls", type=int, default=12)
    parser.add_argument("--max-attempts", type=int, default=1)
    parser.add_argument("--delay", type=float, default=4.5)
    args = parser.parse_args(argv)
    if args.provider == "gemini" and not args.i_know_real_gemini:
        print("TỪ CHỐI: cần --i-know-real-gemini khi dùng --provider gemini.", file=sys.stderr)
        return 2

    ngsl = load_ngsl()
    PACKS_DIR.mkdir(parents=True, exist_ok=True)
    llm = None
    if args.provider == "gemini":
        from app.llm import build_llm_service
        settings = get_settings()
        _record_budget_delta(0, f"B2 start planned<={args.max_calls} calls")
        llm = build_llm_service(settings.model_copy(update={"llm_provider": "gemini", "llm_max_retries": 0, "llm_fallback_model_ids": ""}))

    accepted_meta: list[dict] = []
    rejected_log: list[dict] = []
    real_calls = 0
    consecutive_errors = 0
    stopped_early = False

    for pack_id, level, title in PACK_SPECS:
        if stopped_early:
            break
        attempts_for_pack = 0
        while attempts_for_pack < args.max_attempts:
            attempts_for_pack += 1
            if args.provider == "fake":
                pack = _fake_pack(pack_id, level, title)
            else:
                if real_calls >= args.max_calls:
                    stopped_early = True
                    break
                if real_calls > 0 and args.delay > 0:
                    time.sleep(args.delay)
                prompt = (
                    f"Write a child-safe English short story pack for Vietnamese learners at level {level} titled '{title}'. "
                    "STRICT RULES: "
                    "(1) Write 5 to 6 short sentences totaling 70-85 English words (strictly 60-100). "
                    "(2) Use ONLY very common everyday English words (top 1000 NGSL). Do NOT use personal names (no Anna, Tom, Mai, Linh — use I, we, my mother, my friend, our teacher, the boy, the girl). "
                    "(3) NO brand names, NO real people, NO sensitive/violence/religion/politics/PII. "
                    "(4) List 4 to 5 non-basic words used in the story inside new_words with short Vietnamese meanings. "
                    "(5) Provide accurate Vietnamese translation for every sentence. "
                    "(6) Write exactly 3 multiple-choice quiz questions with 4 unique options, exact answer string inside options, and short Vietnamese explanation. "
                    "Return ONLY compact valid JSON (no Markdown fences, no extra text): "
                    '{"id":"' + pack_id + '","level":"' + level + '","title":"' + title + '",'
                    '"sentences":[{"en":"...","vi":"..."}],'
                    '"new_words":[{"word":"...","meaning_vi":"..."}],'
                    '"quizzes":[{"id":"q1","question":"...","options":["A","B","C","D"],"answer":"A","explanation_vi":"...","error_type":"other"}]}'
                )
                req = LLMRequest(system_prompt=prompt, messages=(ChatMessage("user", f"Create pack {pack_id} ({level}): {title}"),), max_output_tokens=4096)
                try:
                    real_calls += 1
                    _record_budget_delta(1, f"B2 {pack_id} attempt {attempts_for_pack}")
                    raw = llm.generate(req).text
                    consecutive_errors = 0
                except LLMError as exc:
                    consecutive_errors += 1
                    rejected_log.append({"pack_id": pack_id, "attempt": attempts_for_pack, "error": exc.code})
                    print(f"[B2 {pack_id}] LLMError={exc.code} (consecutive={consecutive_errors})")
                    if consecutive_errors >= 3:
                        stopped_early = True
                        print("DỪNG NGAY sau 3 lỗi liên tiếp theo quy tắc ngân sách Tuần 10!")
                    break
                try:
                    pack = json.loads(_strip_json(raw))
                except Exception as exc:
                    rejected_log.append({"pack_id": pack_id, "attempt": attempts_for_pack, "reasons": [f"json_error:{type(exc).__name__}"], "raw": raw[:400]})
                    continue

            pack["id"] = pack_id
            pack["level"] = level
            pack["review_status"] = "unreviewed"
            pack["label"] = "AI soạn, chưa duyệt"
            reasons = validate_story_pack(pack, ngsl)
            if not reasons:
                en_list = [s["en"] for s in pack["sentences"]]
                wc = sum(len(re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", s)) for s in en_list)
                nw = {str(w.get("word", "") if isinstance(w, dict) else w).lower() for w in pack["new_words"]}
                cov = ngsl_coverage_ratio(en_list, level, nw, ngsl)
                (PACKS_DIR / f"{pack_id}.json").write_text(json.dumps(pack, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                accepted_meta.append({"id": pack_id, "level": level, "title": pack["title"], "word_count": wc, "ngsl_coverage": cov})
                break
            else:
                rejected_log.append({"pack_id": pack_id, "attempt": attempts_for_pack, "reasons": reasons})

    write_packs_review_md(accepted_meta, rejected_log)
    report = {
        "provider": args.provider,
        "real_calls": real_calls,
        "stopped_early_3_errors": stopped_early,
        "target_packs": len(PACK_SPECS),
        "accepted_packs": len(accepted_meta),
        "pass_rate": round(len(accepted_meta) / len(PACK_SPECS), 4),
        "accepted_details": accepted_meta,
        "rejected_log": rejected_log,
    }
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[B2 {args.provider}] calls={real_calls} accepted={len(accepted_meta)}/{len(PACK_SPECS)} rejected_attempts={len(rejected_log)} stopped_early={stopped_early}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
