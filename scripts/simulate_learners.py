"""C3 (Tuần 6A): MÔ PHỎNG so sánh chính sách chọn bài — KHÔNG phải người dùng thật.

Giả định (do Claude đặt, ghi trong file kết quả; chưa kiểm chứng với người học thật):
- Ngân hàng tổng hợp: 33 chủ đề (đúng corpus), mỗi chủ đề 4 bài, dạng bài xoay vòng; người học ở cấp A1.
- Xác suất làm đúng ban đầu theo loại người học:
    strong    : 0,85 mọi chủ đề
    selective : 8 chủ đề yếu (chọn ngẫu nhiên theo seed) 0,30; còn lại 0,85
    guesser   : 0,30 mọi chủ đề (đoán mò)
- Học: sau mỗi lần làm một chủ đề, p ← p + lr·(0,9 − p), lr = 0,08 (strong/selective), 0,03 (guesser).
- 10 bài/ngày, 200 bài/người (20 ngày). Bài ôn đến hạn theo lịch Leitner của ứng dụng (ngày mô phỏng).
Chính sách: random (ngẫu nhiên đều), error_based (choose_next Tuần 5: ưu tiên chủ đề vừa sai), v2 (app.learning.selection.choose).
Chỉ số mỗi người: tỷ lệ bài rơi vào chủ đề yếu thật, tỷ lệ lặp (bài nằm trong 10 bài trước), số bài đến khi ≥ 50% chủ đề yếu có
xác suất đúng THẬT (giả lập) ≥ 0,75 (không đạt = 201, có ghi tỷ lệ không đạt); tỷ lệ lặp báo cả khi KHÔNG tính bài ôn đến hạn (ôn lại bài sai là chủ đích), độ phủ chủ đề, năng lực THẬT trung bình cuối kỳ trên chủ đề yếu (weak_final_p). Khoảng tin cậy 95% bằng bootstrap (1000, seed).

  python scripts/simulate_learners.py [--learners 200] [--seed 20261130] [--weak-scope all|level]

--weak-scope (BỔ SUNG SAU KHI XEM KẾT QUẢ LẦN ĐẦU, ghi minh bạch trong experiments/README.md):
  all   (mặc định, = thiết kế ban đầu) — 8 chủ đề yếu của "selective" rút từ CẢ 33 chủ đề (A1–B1).
  level — 3 chủ đề yếu rút từ 11 chủ đề cấp A1 (giữ tỷ lệ ~8/33), vì v2/error_based chỉ mở chủ đề MỚI ở cấp hiện tại
          nên ở chế độ `all` phần lớn chủ đề yếu nằm ngoài tầm với của chúng (yếu tố gây nhiễu khi so weak_final_p).
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.core.languages import get_language_config  # noqa: E402
from app.exercises.analysis import Candidate, choose_next  # noqa: E402
from app.learning import mastery as mastery_fn  # noqa: E402
from app.learning import scheduler, selection  # noqa: E402
from app.retrieval.corpus import load_lessons  # noqa: E402

STEPS, PER_DAY, TYPES = 200, 10, ("mcq", "cloze", "error_correction", "reorder", "translate_vi_en")
LEARNER_TYPES = ("strong", "selective", "guesser")
POLICIES = ("random", "error_based", "v2")
TZ = "UTC"


def bank() -> list[selection.Item]:
    lessons = load_lessons("en")
    return [selection.Item(f"{x.document_id}:{k}", x.document_id, TYPES[(i + k) % len(TYPES)], x.level)
            for i, x in enumerate(lessons) for k in range(4)]


def make_learner(kind: str, docs: list[str], rng: random.Random, level_docs: list[str] | None = None
                 ) -> tuple[dict[str, float], set[str], float]:
    if kind == "strong":
        return {d: 0.85 for d in docs}, set(), 0.08
    if kind == "selective":
        weak = set(rng.sample(docs, 8)) if level_docs is None else set(rng.sample(level_docs, 3))
        return {d: 0.30 if d in weak else 0.85 for d in docs}, weak, 0.08
    return {d: 0.30 for d in docs}, set(docs), 0.03


def simulate(policy: str, kind: str, seed: int, items: list[selection.Item], cfg, weak_scope: str = "all") -> dict:
    rng = random.Random(seed)
    docs = sorted({i.document_id for i in items})
    level_docs = sorted({i.document_id for i in items if i.level_code == "A1"}) if weak_scope == "level" else None
    p, weak, lr = make_learner(kind, docs, rng, level_docs)
    est: dict[str, float] = {}
    reviews: dict[str, tuple[int, int, datetime | None]] = {}  # exercise_id → (box, lapses, due)
    history: list[selection.Item] = []
    errors: list[str] = []
    start = datetime(2026, 12, 1, tzinfo=timezone.utc)
    weak_hits, repeats, repeats_non_review, reached = 0, 0, 0, None
    for step in range(STEPS):
        now = start + timedelta(days=step // PER_DAY, minutes=step)
        recent_ids = [h.exercise_id for h in history[-10:]][::-1]
        if policy == "random":
            item = rng.choice(items)
        elif policy == "error_based":
            pick = choose_next([Candidate(i.exercise_id, i.document_id, i.exercise_type) for i in items], weak_topics=[],
                               recent_errors=errors[-20:], recent_exercise_ids=recent_ids, seed=seed + step)
            item = next(i for i in items if i.exercise_id == pick.exercise_id)
        else:
            due = sorted((d, e) for e, (_, _, d) in reviews.items() if scheduler.is_due_today(d, now, TZ))
            item, reason = selection.choose(items, due_review_ids=[e for _, e in due], mastery={d: mastery_fn.decayed(v, None, now, cfg) for d, v in est.items()},
                                       recent_error_docs=set(errors[-20:]), attempted_docs=set(est), current_level="A1",
                                       recent_exercise_ids=recent_ids, last_type=history[-1].exercise_type if history else None,
                                       weak_threshold=cfg.weak_threshold, rule_graded_types=cfg.rule_graded_types, prefer_rule=False,
                                       seed=seed + step, recent_docs=[h.document_id for h in history[-2:]][::-1])
        repeats += int(item.exercise_id in recent_ids)
        repeats_non_review += int(item.exercise_id in recent_ids and not (policy == "v2" and reason == "review_due"))
        weak_hits += int(item.document_id in weak)
        correct = rng.random() < p[item.document_id]
        p[item.document_id] += lr * (0.9 - p[item.document_id])
        first = item.exercise_id not in {h.exercise_id for h in history}
        if first:
            est[item.document_id] = mastery_fn.update(est.get(item.document_id, cfg.prior), 1.0 if correct else 0.0, item.exercise_type, cfg)
        if item.exercise_id in reviews and reviews[item.exercise_id][2] is not None:
            b, lapses, _ = reviews[item.exercise_id]
            s = scheduler.after_review(b, lapses, correct, now, TZ, cfg.review_intervals_days)
            reviews[item.exercise_id] = (s.box, s.lapses, s.due_at)
        elif not correct and item.exercise_id not in reviews:
            s = scheduler.start_review(now, TZ, cfg.review_intervals_days)
            reviews[item.exercise_id] = (s.box, s.lapses, s.due_at)
        if not correct:
            errors.append(item.document_id)
        history.append(item)
        # Đo trên NĂNG LỰC THẬT (giả lập) chứ không trên ước lượng: ≥ 50% chủ đề yếu có p ≥ 0,75.
        if weak and reached is None and sum(1 for d in weak if p[d] >= 0.75) >= len(weak) / 2:
            reached = step + 1
    return {"weak_share": weak_hits / STEPS if weak else None, "repeat_rate": repeats / STEPS,
            "repeat_rate_non_review": repeats_non_review / STEPS,
            "steps_to_master_half_weak": reached or STEPS + 1, "reached": reached is not None,
            "weak_final_p": sum(p[d] for d in weak) / len(weak) if weak else None,
            "coverage": len({h.document_id for h in history}) / len(docs)}


def ci(values: list[float], seed: int, rounds: int = 1000) -> dict:
    rng = random.Random(seed)
    n = len(values)
    means = sorted(sum(values[rng.randrange(n)] for _ in range(n)) / n for _ in range(rounds))
    return {"mean": round(sum(values) / n, 4), "ci95": [round(means[int(0.025 * rounds)], 4), round(means[int(0.975 * rounds) - 1], 4)]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--learners", type=int, default=200)
    parser.add_argument("--seed", type=int, default=20261130)
    parser.add_argument("--weak-scope", choices=["all", "level"], default="all")
    args = parser.parse_args()
    cfg = get_language_config("en").learning
    items = bank()
    results = {}
    for kind in LEARNER_TYPES:
        for policy in POLICIES:
            runs = [simulate(policy, kind, args.seed + 1000 * i, items, cfg, args.weak_scope) for i in range(args.learners)]
            summary = {"repeat_rate": ci([r["repeat_rate"] for r in runs], args.seed),
                       "repeat_rate_non_review": ci([r["repeat_rate_non_review"] for r in runs], args.seed),
                       "coverage": ci([r["coverage"] for r in runs], args.seed)}
            if runs[0]["weak_share"] is not None:
                summary["weak_share"] = ci([r["weak_share"] for r in runs], args.seed)
                summary["steps_to_master_half_weak"] = ci([r["steps_to_master_half_weak"] for r in runs], args.seed)
                summary["reached_share"] = round(sum(r["reached"] for r in runs) / len(runs), 4)
                summary["weak_final_p"] = ci([r["weak_final_p"] for r in runs], args.seed)
            results[f"{kind}|{policy}"] = summary
            line = " ".join(f"{k}={v['mean'] if isinstance(v, dict) else v}" for k, v in summary.items())
            print(f"{kind:9s} {policy:11s} {line}")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = {"run_at": stamp, "kind": "SIMULATION (không phải người dùng thật)", "seed": args.seed, "learners_per_type": args.learners, "weak_scope": args.weak_scope,
           "steps": STEPS, "per_day": PER_DAY, "assumptions": __doc__.split("Chính sách:")[0].strip(), "results": results}
    (ROOT / "experiments" / f"simulation_{stamp}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Đã lưu experiments/simulation_{stamp}.json — MÔ PHỎNG với giả định do Claude đặt; không chứng minh hiệu quả học thật.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
