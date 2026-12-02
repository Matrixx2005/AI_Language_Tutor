"""Tuần 12 (Mục 6, sau đăng ký): Mô phỏng so sánh 3 chiến lược tạo bộ luyện tập (0 LLM).

LƯU Ý BẮT BUỘC:
Kết quả mô phỏng này CHỈ chứng minh hành vi của hệ thống (tỷ lệ trúng lỗi mục tiêu,
tỷ lệ lặp lại trong 24h, đa dạng dạng bài) dưới các giả định mô phỏng tổng hợp,
KHÔNG chứng minh hiệu quả học tập trên người học thật.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.learning.practice_sets import PracticeCandidate, build_practice_set  # noqa: E402

TYPES = ("mcq", "true_false", "match_pairs", "cloze", "reorder", "error_correction", "translate_vi_en")
ERRORS = ("verb_tense", "article", "subject_verb", "preposition", "word_order", "spelling")


def make_synthetic_pool(per_error: int = 8) -> list[PracticeCandidate]:
    pool: list[PracticeCandidate] = []
    for e_idx, err in enumerate(ERRORS):
        for k in range(per_error):
            pool.append(
                PracticeCandidate(
                    exercise_id=f"{err}:{k}",
                    document_id=f"en-a1-t{e_idx + 1}",
                    exercise_type=TYPES[(e_idx + k) % len(TYPES)],
                    error_type=err,
                    level_code="A1",
                )
            )
    return pool


def run_simulation(*, sessions: int = 100, seed: int = 20261202) -> dict:
    pool = make_synthetic_pool(per_error=8)
    results: dict[str, dict] = {}

    for strategy in ("random", "weak_only", "practice_set_v2"):
        rng = random.Random(seed)
        target_hits = 0
        total_items = 0
        repeat_24h = 0
        adjacent_same_type = 0
        distinct_types_sum = 0

        for s in range(sessions):
            target_err = ERRORS[s % len(ERRORS)]
            recent_24h = {f"{target_err}:0", f"{target_err}:1"}

            if strategy == "random":
                chosen = rng.sample(pool, 5)
            elif strategy == "weak_only":
                err_pool = [c for c in pool if c.error_type == target_err]
                chosen = [rng.choice(err_pool) for _ in range(5)]
            else:
                res = build_practice_set(
                    pool,
                    target_error_type=target_err,
                    missed_exercise_type="mcq",
                    recent_24h_ids=recent_24h,
                    size=5,
                    seed=seed + s,
                )
                chosen = list(res.items)

            total_items += len(chosen)
            target_hits += sum(1 for c in chosen if c.error_type == target_err)
            repeat_24h += sum(1 for c in chosen if c.exercise_id in recent_24h)
            distinct_types_sum += len({c.exercise_type for c in chosen})
            for a, b in zip(chosen, chosen[1:]):
                if a.exercise_type == b.exercise_type:
                    adjacent_same_type += 1

        results[strategy] = {
            "sessions": sessions,
            "total_items": total_items,
            "target_error_hit_rate": round(target_hits / max(1, total_items), 4),
            "repeat_24h_rate": round(repeat_24h / max(1, total_items), 4),
            "adjacent_same_type_count": adjacent_same_type,
            "avg_distinct_types_per_set": round(distinct_types_sum / max(1, sessions), 2),
        }

    return {
        "disclaimer": "Chỉ chứng minh hành vi hệ thống dưới giả định mô phỏng, KHÔNG chứng minh hiệu quả học.",
        "seed": seed,
        "sessions": sessions,
        "strategies": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sessions", type=int, default=100)
    parser.add_argument("--seed", type=int, default=20261202)
    args = parser.parse_args()
    out = run_simulation(sessions=args.sessions, seed=args.seed)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
