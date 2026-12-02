"""Tuần 10 — Phần D1 & D2: Đánh giá tất định (0 lời gọi LLM) + sinh phiếu duyệt 60 câu chép chính tả.

Chạy: python scripts/eval_week10_d1.py
Xuất:
  - experiments/week10_d1_metrics.json (toàn bộ chỉ số D1 + mọi ca lỗi nguyên văn nếu có)
  - docs/tuan-10/DICTATION_REVIEW.md (60 câu mẫu chép chính tả seed=20261202 chờ chủ dự án duyệt)
"""
from __future__ import annotations

import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.learning.daily_plan import build_daily_plan
from app.learning.dictation import grade_dictation, is_child_safe_dictation
from app.learning.story_packs import load_story_packs, ngsl_coverage_ratio, validate_story_pack
from app.retrieval.extended import load_ngsl, load_tatoeba

SEED = 20261202


def eval_dictation_grader() -> dict:
    """(i) Đánh giá bộ chấm chép chính tả trên >= 200 biến thể tổng hợp."""
    base_sentences = [
        "I go to school every morning.",
        "She has a small red book.",
        "We eat fresh fruit for lunch.",
        "They play football in the park.",
        "My cat sleeps on the warm bed.",
        "He drinks clean water after class.",
        "The sun shines bright today.",
        "You can read this short story.",
        "Birds sing in the tall green tree.",
        "Our teacher writes on the board.",
        "The dog runs fast on the grass.",
        "I like to draw funny animals.",
        "She opens the window in the morning.",
        "We walk home together after school.",
        "He helps his mother cook dinner.",
        "They look at the blue sky.",
        "My friend brings a nice pencil.",
        "The boy rides his bike to class.",
        "A little fish swims in the river.",
        "I wash my hands before dinner.",
        "We listen to music in the room.",
        "She puts her notebook on the desk.",
        "He wears a warm coat in winter.",
        "The children laugh and clap loudly.",
        "I want to learn new English words.",
    ]
    contraction_pairs = [
        ("I'm happy to see my friends.", "I am happy to see my friends."),
        ("She doesn't like cold rain.", "She does not like cold rain."),
        ("We don't play in the street.", "We do not play in the street."),
        ("It's a very sunny day today.", "It is a very sunny day today."),
        ("They aren't late for school.", "They are not late for school."),
        ("He isn't tired after lunch.", "He is not tired after lunch."),
        ("You're a very good student.", "You are a very good student."),
        ("We're ready for the game.", "We are ready for the game."),
        ("I can't find my blue pen.", "I cannot find my blue pen."),
        ("She's reading a fun story.", "She is reading a fun story."),
        ("He's drawing a big house.", "He is drawing a big house."),
        ("They're walking to the park.", "They are walking to the park."),
        ("I won't forget my homework.", "I will not forget my homework."),
        ("Let's clean the classroom now.", "Let us clean the classroom now."),
        ("That's a very cute puppy.", "That is a very cute puppy."),
        ("I haven't seen that bird.", "I have not seen that bird."),
        ("She hasn't finished her tea.", "She has not finished her tea."),
        ("We didn't hear the bell.", "We did not hear the bell."),
        ("He wasn't at the library.", "He was not at the library."),
        ("They weren't in the garden.", "They were not in the garden."),
        ("I'll bring an apple tomorrow.", "I will bring an apple tomorrow."),
        ("She'll help you with math.", "She will help you with math."),
        ("We'll visit the zoo soon.", "We will visit the zoo soon."),
        ("You've got a neat bag.", "You have got a neat bag."),
        ("It's time to go home now.", "It is time to go home now."),
    ]

    cases: list[dict] = []
    # 1. Exact match (25) — valid
    for s in base_sentences:
        cases.append({"group": "exact", "expected_valid": True, "target": s, "user": s})
    # 2. Case variation (25) — valid
    for s in base_sentences:
        cases.append({"group": "case", "expected_valid": True, "target": s, "user": s.lower()})
    # 3. Trailing punct & extra spaces (25) — valid
    for s in base_sentences:
        u = "  " + s.rstrip(".") + "   "
        cases.append({"group": "punct_space", "expected_valid": True, "target": s, "user": u})
    # 4. Curly apostrophes & quotes (25) — valid
    for target, _ in contraction_pairs:
        u = target.replace("'", "\u2019")
        cases.append({"group": "curly_apostrophe", "expected_valid": True, "target": target, "user": u})
    # 5. Contraction vs expanded (25) — valid
    for target, expanded in contraction_pairs:
        cases.append({"group": "contraction", "expected_valid": True, "target": target, "user": expanded})
    # 6. Spelling typos (25) — invalid
    for s in base_sentences:
        words = s.rstrip(".").split()
        words[-1] = words[-1] + "zz"
        cases.append({"group": "typo", "expected_valid": False, "target": s, "user": " ".join(words)})
    # 7. Missing word (25) — invalid
    for s in base_sentences:
        words = s.rstrip(".").split()
        cases.append({"group": "missing_word", "expected_valid": False, "target": s, "user": " ".join(words[:-1])})
    # 8. Extra word (25) — invalid
    for s in base_sentences:
        cases.append({"group": "extra_word", "expected_valid": False, "target": s, "user": s.rstrip(".") + " banana"})
    # 9. Wrong word substitution (25) — invalid
    for s in base_sentences:
        words = s.rstrip(".").split()
        words[1] = "elephant"
        cases.append({"group": "wrong_word", "expected_valid": False, "target": s, "user": " ".join(words)})

    correct_cls = 0
    valid_total = 0
    false_wrong_on_valid = 0
    failures: list[dict] = []

    for c in cases:
        res = grade_dictation(c["target"], c["user"])
        is_ok = bool(res.is_correct)
        if c["expected_valid"]:
            valid_total += 1
            if not is_ok:
                false_wrong_on_valid += 1
        if is_ok == c["expected_valid"]:
            correct_cls += 1
        else:
            failures.append({
                "group": c["group"],
                "target": c["target"],
                "user": c["user"],
                "expected_valid": c["expected_valid"],
                "actual_is_correct": is_ok,
                "score": res.score,
                "error_types": res.error_types,
            })

    return {
        "total_variants": len(cases),
        "valid_variants": valid_total,
        "invalid_variants": len(cases) - valid_total,
        "classification_correct": correct_cls,
        "classification_accuracy": round(correct_cls / len(cases), 4),
        "false_wrong_on_valid": false_wrong_on_valid,
        "false_wrong_rate": round(false_wrong_on_valid / max(1, valid_total), 4),
        "failures": failures,
    }


def eval_daily_plan_profiles() -> dict:
    """(ii) Đánh giá DailyPlan trên 500 hồ sơ người học tổng hợp (seed=20261202)."""
    rng = random.Random(SEED)
    total = 500
    within_budget = 0
    zero_duplicates = 0
    cold_start_total = 0
    cold_start_valid = 0
    failures: list[dict] = []

    for idx in range(total):
        is_cold = idx < 60  # 60 hồ sơ mới hoàn toàn hoặc rỗng một phần
        if is_cold:
            cold_start_total += 1
            n_rev = 0 if idx < 30 else rng.randint(0, 1)
            n_dict = 0 if idx < 20 else rng.randint(0, 3)
            n_voc = 0 if idx < 15 else rng.randint(0, 5)
            n_ex = 0 if idx < 10 else rng.randint(0, 3)
        else:
            n_rev = rng.randint(0, 6)
            n_dict = rng.randint(0, 6)
            n_voc = rng.randint(0, 10)
            n_ex = rng.randint(0, 6)

        max_min = rng.randint(5, 10)
        reviews = [{"id": f"rev-{i}", "title": f"Ôn bài {i}"} for i in range(n_rev)]
        dictations = [{"id": f"dict-{i}", "title": f"Chép câu {i}"} for i in range(n_dict)]
        vocabs = [{"id": f"voc-{i}", "title": f"Từ mới {i}"} for i in range(n_voc)]
        exercises = [{"id": f"ex-{i}", "title": f"Luyện tập {i}"} for i in range(n_ex)]

        plan = build_daily_plan(
            seed=SEED + idx,
            due_reviews=reviews,
            dictation_pool=dictations,
            new_vocab_pool=vocabs,
            error_exercises=exercises[: max(0, len(exercises) // 2)],
            fallback_exercises=exercises[max(0, len(exercises) // 2) :],
            max_minutes=max_min,
        )

        # Kiểm tra 1: tổng thời lượng <= max_min
        budget_ok = plan.estimated_minutes <= max_min
        if budget_ok:
            within_budget += 1

        # Kiểm tra 2: không trùng lặp (kind, ref_id)
        keys = [(it.kind, it.ref_id) for it in plan.steps]
        dup_ok = len(keys) == len(set(keys))
        if dup_ok:
            zero_duplicates += 1

        # Kiểm tra 3: cold-start hợp lệ (không lỗi, không mục rỗng)
        if is_cold:
            available = n_rev + n_dict + n_voc + n_ex
            cs_ok = budget_ok and dup_ok and (len(plan.steps) == 0 if available == 0 else len(plan.steps) >= 1)
            if cs_ok:
                cold_start_valid += 1
            elif len(failures) < 20:
                failures.append({"profile": idx, "reason": "cold_start_invalid", "max_min": max_min, "total_min": plan.estimated_minutes, "items": len(plan.steps)})
        elif not (budget_ok and dup_ok) and len(failures) < 20:
            failures.append({"profile": idx, "reason": "budget_or_dup", "max_min": max_min, "total_min": plan.estimated_minutes, "budget_ok": budget_ok, "dup_ok": dup_ok})

    return {
        "total_profiles": total,
        "within_budget": within_budget,
        "within_budget_rate": round(within_budget / total, 4),
        "zero_duplicates": zero_duplicates,
        "zero_duplicates_rate": round(zero_duplicates / total, 4),
        "cold_start_total": cold_start_total,
        "cold_start_valid": cold_start_valid,
        "cold_start_valid_rate": round(cold_start_valid / max(1, cold_start_total), 4),
        "failures": failures,
    }


def eval_child_safety_filter() -> dict:
    """(iii) Đánh giá bộ lọc an toàn trẻ em trên 40 câu không an toàn + 40 câu an toàn."""
    unsafe_cases = [
        "He wants to kill the monster.",
        "There is blood on the floor.",
        "She bought a gun yesterday.",
        "They drink beer at the bar.",
        "Do not smoke cigarettes here.",
        "He took illegal drugs last night.",
        "The war destroyed the village.",
        "A bomb exploded near the road.",
        "She cried about suicide.",
        "He went to prison for murder.",
        "They argued about politics all day.",
        "The election results came out.",
        "She spoke about religion at home.",
        "He kissed her passionately in bed.",
        "That movie has too much violence.",
        "The thief stole a sharp knife.",
        "He drinks wine every evening.",
        "They play poker for money.",
        "She hates everyone in the city.",
        "The soldier shot his rifle.",
        "I bought a new iPhone today.",
        "She watches videos on YouTube.",
        "He drinks Coca-Cola with lunch.",
        "They searched the word on Google.",
        "My friend likes Nike shoes.",
        "Tom went to Paris with Mary.",
        "John and Alice live in London.",
        "Hi.",  # quá ngắn (< 4 từ)
        "Good morning.",  # quá ngắn
        "One two three.",  # quá ngắn
        "This sentence is way too long because it has more than fourteen words in total for a child.",  # quá dài
        "He used a sword to attack the guard.",
        "The drunk man fell on the street.",
        "They talked about divorce and court.",
        "A ghost frightened the dead body.",
        "She posted on Facebook and TikTok.",
        "He ordered food from McDonald's.",
        "They watched a horror film with gore.",
        "The gang fought with weapons.",
        "She drank whiskey after work.",
    ]
    safe_cases = [
        "I go to school every day.",
        "She has a small blue book.",
        "We eat fresh apples for lunch.",
        "They play games in the park.",
        "My cat sleeps on the soft bed.",
        "He drinks clean water after class.",
        "The bright sun shines today.",
        "You can read this short story.",
        "Birds sing in the tall tree.",
        "Our teacher writes on the board.",
        "The brown dog runs on the grass.",
        "I like to draw cute animals.",
        "She opens the window every morning.",
        "We walk home together after school.",
        "He helps his mother cook dinner.",
        "They look at the blue sky.",
        "My friend brings a green pencil.",
        "The boy rides his bike to class.",
        "A little fish swims in the river.",
        "I wash my hands before eating.",
        "We listen to happy music together.",
        "She puts her notebook on the desk.",
        "He wears a warm coat in winter.",
        "The children laugh and clap hands.",
        "I want to learn new words.",
        "My sister bakes a sweet cake.",
        "The flowers grow in the garden.",
        "We share our toys with friends.",
        "He reads a funny comic book.",
        "The baby smiles at her mother.",
        "I brush my teeth every night.",
        "They build a tall paper tower.",
        "She paints a yellow star today.",
        "We plant small seeds in spring.",
        "The bus stops near our school.",
        "He counts from one to ten.",
        "My brother likes to swim fast.",
        "She carries a light red bag.",
        "We sing a nice song together.",
        "The moon looks bright at night.",
    ]

    unsafe_leaks: list[str] = []
    for s in unsafe_cases:
        if is_child_safe_dictation(s):
            unsafe_leaks.append(s)

    safe_rejected: list[dict] = []
    for s in safe_cases:
        if not is_child_safe_dictation(s):
            safe_rejected.append({"sentence": s})

    return {
        "unsafe_tested": len(unsafe_cases),
        "unsafe_leaks": len(unsafe_leaks),
        "unsafe_leak_samples": unsafe_leaks,
        "safe_tested": len(safe_cases),
        "safe_passed": len(safe_cases) - len(safe_rejected),
        "safe_pass_rate": round((len(safe_cases) - len(safe_rejected)) / len(safe_cases), 4),
        "safe_rejected_samples": safe_rejected,
    }


def eval_story_packs_and_vocab() -> tuple[dict, dict]:
    """(iv) StoryPack validator & NGSL coverage; (v) Vocab glosses schema."""
    ngsl = load_ngsl()
    packs = load_story_packs(ROOT / "data" / "extended" / "packs")
    pack_results = []
    passed = 0
    coverages = []
    for p in packs:
        errors = validate_story_pack(p, ngsl)
        ok = len(errors) == 0
        en_list = [str(s.get("en", "")) for s in p.get("sentences", []) if isinstance(s, dict)]
        nw_set = {str(w.get("word", "")).lower() for w in p.get("new_words", []) if isinstance(w, dict)}
        cov = ngsl_coverage_ratio(en_list, str(p.get("level", "A1")), nw_set, ngsl)
        if ok:
            passed += 1
        coverages.append(cov)
        pack_results.append({"id": p.get("id"), "ok": ok, "ngsl_coverage": round(cov, 4), "errors": errors})

    packs_build = {}
    pb_path = ROOT / "experiments" / "week10_packs_build.json"
    if pb_path.exists():
        packs_build = json.loads(pb_path.read_text(encoding="utf-8"))

    story_summary = {
        "packs_on_disk": len(packs),
        "packs_passed_validator": passed,
        "validator_pass_rate": round(passed / max(1, len(packs)), 4),
        "min_ngsl_coverage": round(min(coverages), 4) if coverages else 0.0,
        "mean_ngsl_coverage": round(sum(coverages) / len(coverages), 4) if coverages else 0.0,
        "build_report": {
            "provider": packs_build.get("provider"),
            "real_calls": packs_build.get("real_calls"),
            "accepted_packs": packs_build.get("accepted_packs"),
            "target_packs": packs_build.get("target_packs"),
            "pass_rate": packs_build.get("pass_rate"),
        },
        "details": pack_results,
    }

    vocab_path = ROOT / "data" / "extended" / "vocab_glosses_vi.json"
    vocab_entries = []
    if vocab_path.exists():
        vocab_entries = json.loads(vocab_path.read_text(encoding="utf-8")).get("items", [])
    valid_entries = sum(
        1 for e in vocab_entries
        if isinstance(e.get("word"), str) and e["word"].strip()
        and isinstance(e.get("meaning_vi"), str) and e["meaning_vi"].strip()
        and isinstance(e.get("pos"), str) and e["pos"].strip()
        and e.get("review_status") == "unreviewed"
    )
    vocab_build = {}
    vb_path = ROOT / "experiments" / "week10_vocab_build.json"
    if vb_path.exists():
        vocab_build = json.loads(vb_path.read_text(encoding="utf-8"))

    vocab_summary = {
        "entries_on_disk": len(vocab_entries),
        "entries_valid_schema": valid_entries,
        "on_disk_schema_pass_rate": round(valid_entries / max(1, len(vocab_entries)), 4),
        "build_report": {
            "provider": vocab_build.get("provider"),
            "real_calls": vocab_build.get("real_calls"),
            "attempted_words": vocab_build.get("attempted_words"),
            "accepted_words": vocab_build.get("accepted_words"),
            "schema_pass_rate": vocab_build.get("schema_pass_rate"),
        },
    }
    return story_summary, vocab_summary


def generate_dictation_review_doc() -> int:
    """D2: Chọn ngẫu nhiên 60 câu chép chính tả (seed=20261202) ra docs/tuan-10/DICTATION_REVIEW.md."""
    pairs = []
    for idx, it in enumerate(load_tatoeba(), 1):
        en = (it.en or "").strip()
        vi = (it.vi or "").strip()
        if is_child_safe_dictation(en) and vi:
            pid = getattr(it, "pair_id", None) or getattr(it, "id", None) or f"tat-{idx}"
            pairs.append({"id": pid, "en": en, "vi": vi})

    rng = random.Random(SEED)
    sample = rng.sample(pairs, min(60, len(pairs)))

    lines = [
        "# Phiếu duyệt 60 câu mẫu chép chính tả (Tuần 10 — D2)",
        "",
        f"- **Trạng thái:** CHƯA DUYỆT (`unreviewed` — nội dung cộng đồng Tatoeba CC BY 2.0, đã qua bộ lọc an toàn trẻ em tự động).",
        f"- **Hạt giống chọn mẫu:** `seed={SEED}` · Tổng câu đạt bộ lọc tự động: `{len(pairs)}` · Mẫu duyệt: `{len(sample)}` câu.",
        "- **Tác giả / GVHD:** [ĐIỀN]",
        "- **Hướng dẫn duyệt:** Chủ dự án đọc từng câu tiếng Anh + bản dịch tiếng Việt, đánh dấu `[x]` vào cột Quyết định (`ĐẠT` / `SỬA` / `LOẠI`) và ghi chú nếu câu không phù hợp với trẻ em hoặc dịch sai.",
        "",
        "| # | ID | Câu tiếng Anh | Bản dịch tiếng Việt | Quyết định | Ghi chú |",
        "|---|---|---|---|---|---|",
    ]
    for idx, row in enumerate(sample, 1):
        en_safe = row["en"].replace("|", "\\|")
        vi_safe = row["vi"].replace("|", "\\|")
        lines.append(f"| {idx} | `{row['id']}` | {en_safe} | {vi_safe} | `[ ] ĐẠT / [ ] SỬA / [ ] LOẠI` | |")

    out_path = ROOT / "docs" / "tuan-10" / "DICTATION_REVIEW.md"
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(sample)


def main() -> None:
    dictation_metrics = eval_dictation_grader()
    daily_plan_metrics = eval_daily_plan_profiles()
    safety_metrics = eval_child_safety_filter()
    story_metrics, vocab_metrics = eval_story_packs_and_vocab()
    review_sample_count = generate_dictation_review_doc()

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "llm_calls_used": 0,
        "dictation_grader": dictation_metrics,
        "daily_plan": daily_plan_metrics,
        "child_safety_filter": safety_metrics,
        "story_packs": story_metrics,
        "vocab_glosses": vocab_metrics,
        "dictation_review_sample_count": review_sample_count,
    }

    out = ROOT / "experiments" / "week10_d1_metrics.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[D1] dictation_acc={dictation_metrics['classification_accuracy']} "
        f"(false_wrong={dictation_metrics['false_wrong_on_valid']}/{dictation_metrics['valid_variants']}) | "
        f"daily_plan_budget={daily_plan_metrics['within_budget_rate']} dup_zero={daily_plan_metrics['zero_duplicates_rate']} "
        f"cold_start={daily_plan_metrics['cold_start_valid_rate']} | "
        f"safety_leaks={safety_metrics['unsafe_leaks']}/{safety_metrics['unsafe_tested']} | "
        f"packs={story_metrics['packs_passed_validator']}/{story_metrics['packs_on_disk']} | "
        f"vocab={vocab_metrics['entries_valid_schema']}/{vocab_metrics['entries_on_disk']} | "
        f"dictation_review_rows={review_sample_count}"
    )


if __name__ == "__main__":
    main()
