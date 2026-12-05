"""Tuần 13 – Lượt 2 (D2 — MÔ PHỎNG TRÊN NGƯỜI HỌC GIẢ LẬP, không phải dữ liệu người thật):
Mô phỏng đối chiếu Placement thích ứng (tối đa 12 câu) với Placement cố định 30 câu hiện tại.

  python scripts/sim_adaptive_placement.py
  python scripts/sim_adaptive_placement.py --n 2400 --seed 20261205

Đặc tả mô phỏng:
- Dùng đúng 30 câu của `data/evaluation/placement_v1.json`; kiểm tra thực tế số lựa chọn của từng câu
  để lấy xác suất đoán mò `g_i = 1 / len(options)` (4 lựa chọn -> 25%), xác suất lỡ tay `slip = 10%`.
- Sinh `N >= 2000` người học giả lập (seed cố định) gồm 3 nhóm A1, A2, B1 và các ca giáp ranh A1/A2, A2/B1.
- So sánh trên CÙNG tập phản hồi câu hỏi của từng người học giả lập:
  + Độ chính xác phân loại tổng thể (kèm Wilson 95% CI) và ma trận nhầm lẫn 3x3
  + Số câu trung bình (và tỷ lệ % so với 30 câu)
  + Độ chính xác riêng ở nhóm giáp ranh
- Quy tắc quyết định nghiêm ngặt:
  CHỈ đề xuất làm endpoint thật nếu `acc_adaptive >= acc_fixed` VÀ `avg_questions <= 60% * 30` (<= 18 câu).
  Ngược lại ghi rõ "CHƯA ĐÁNG LÀM" và lý do, không tự làm tiếp.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.core.languages import get_language_config
from app.learning.adaptive_placement import (
    AdaptivePlacementConfig,
    AdaptiveQuestion,
    load_placement_questions,
    rasch_prob,
    run_adaptive_placement,
)
from app.services.placement_scoring import ScoringQuestion, score_placement

LEVELS = ("A1", "A2", "B1")
SLIP_PROB = 0.10
Z_95 = 1.959963984540054

# Ranh giới năng lực thật trên thang theta (khớp kỳ vọng điểm phần trăm 40% và 70% khi có đoán mò 25% + lỡ tay 10%):
# Tại theta = -0.55 -> E[score] ~ 40% (ngưỡng A1/A2); tại theta = +0.75 -> E[score] ~ 70% (ngưỡng A2/B1).
TRUE_CUT_A1_A2 = -0.55
TRUE_CUT_A2_B1 = 0.75


@dataclass(frozen=True)
class SimulatedLearner:
    learner_idx: int
    theta_true: float
    true_level: str
    is_borderline: bool
    cohort: str


def wilson_ci_95(k: int, n: int) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 0.0)
    p = k / n
    z2 = Z_95 * Z_95
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    half = (Z_95 * math.sqrt((p * (1.0 - p) + z2 / (4.0 * n)) / n)) / denom
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


def true_level_for_theta(theta: float) -> str:
    if theta >= TRUE_CUT_A2_B1:
        return "B1"
    if theta >= TRUE_CUT_A1_A2:
        return "A2"
    return "A1"


def build_learners(n_total: int, rng: random.Random) -> list[SimulatedLearner]:
    if n_total < 2000:
        raise ValueError("Cần ít nhất 2000 người học giả lập theo yêu cầu D2.")

    n_border = max(200, int(round(n_total * 0.15)))
    n_border_half = n_border // 2
    n_border_rem = n_border - n_border_half
    n_main = n_total - n_border
    n_a1 = n_main // 3
    n_a2 = n_main // 3
    n_b1 = n_main - n_a1 - n_a2

    learners: list[SimulatedLearner] = []
    idx = 0

    # Nhóm rõ mức A1, A2, B1
    for _ in range(n_a1):
        th = rng.uniform(-2.30, TRUE_CUT_A1_A2 - 0.18)
        learners.append(SimulatedLearner(idx, th, "A1", False, "A1_core"))
        idx += 1
    for _ in range(n_a2):
        th = rng.uniform(TRUE_CUT_A1_A2 + 0.18, TRUE_CUT_A2_B1 - 0.18)
        learners.append(SimulatedLearner(idx, th, "A2", False, "A2_core"))
        idx += 1
    for _ in range(n_b1):
        th = rng.uniform(TRUE_CUT_A2_B1 + 0.18, 2.50)
        learners.append(SimulatedLearner(idx, th, "B1", False, "B1_core"))
        idx += 1

    # Các ca giáp ranh sát ngưỡng A1/A2 và A2/B1 (+/- 0.12 quanh ngưỡng)
    for _ in range(n_border_half):
        th = rng.uniform(TRUE_CUT_A1_A2 - 0.12, TRUE_CUT_A1_A2 + 0.12)
        learners.append(SimulatedLearner(idx, th, true_level_for_theta(th), True, "border_A1_A2"))
        idx += 1
    for _ in range(n_border_rem):
        th = rng.uniform(TRUE_CUT_A2_B1 - 0.12, TRUE_CUT_A2_B1 + 0.12)
        learners.append(SimulatedLearner(idx, th, true_level_for_theta(th), True, "border_A2_B1"))
        idx += 1

    rng.shuffle(learners)
    return learners


def simulate_item_answers(
    learner: SimulatedLearner,
    questions: tuple[AdaptiveQuestion, ...],
    cfg: AdaptivePlacementConfig,
    rng: random.Random,
) -> dict[str, str]:
    """Sinh câu trả lời trắc nghiệm có nhiễu: đoán mò = 1/số lựa chọn thật, lỡ tay = 10%."""
    answers: dict[str, str] = {}
    for q in questions:
        n_opts = len(q.options)
        guess_prob = 1.0 / n_opts
        b = cfg.difficulty_of(q.level_code)
        know_prob = rasch_prob(learner.theta_true, b, cfg.discrimination)
        p_correct = guess_prob + (1.0 - SLIP_PROB - guess_prob) * know_prob
        if rng.random() < p_correct:
            answers[q.question_id] = q.correct_answer
        else:
            wrongs = [opt for opt in q.options if opt != q.correct_answer]
            answers[q.question_id] = rng.choice(wrongs)
    return answers


def run_simulation(n_learners: int = 2400, seed: int = 20261205) -> dict:
    rng = random.Random(seed)
    questions = load_placement_questions()
    lang_cfg = get_language_config("en")
    assert lang_cfg.placement is not None

    option_counts = {len(q.options) for q in questions}
    level_counts = {lv: sum(1 for q in questions if q.level_code == lv) for lv in LEVELS}

    scoring_qs = tuple(
        ScoringQuestion(q.question_id, q.level_code, q.category, q.topic, q.options, q.correct_answer)
        for q in questions
    )

    # Cấu hình placement thích ứng (ngưỡng trên thang Rasch 1PL ước lượng)
    adaptive_cfg = AdaptivePlacementConfig(
        level_difficulties={"A1": -1.0, "A2": 0.0, "B1": 1.0},
        initial_theta=0.0,
        discrimination=1.7,
        prior_sd=1.35,
        min_questions=6,
        max_questions=12,
        se_threshold=0.46,
        cut_a1_a2=-0.22,
        cut_a2_b1=0.62,
        borderline_margin=0.20,
    )

    learners = build_learners(n_learners, rng)

    fixed_cm = {t: {p: 0 for p in LEVELS} for t in LEVELS}
    adapt_cm = {t: {p: 0 for p in LEVELS} for t in LEVELS}
    fixed_ok = 0
    adapt_ok = 0
    fixed_border_ok = 0
    adapt_border_ok = 0
    border_total = 0
    total_adapt_questions = 0
    adapt_border_flagged = 0

    for learner in learners:
        item_answers = simulate_item_answers(learner, questions, adaptive_cfg, rng)

        fixed_out = score_placement(scoring_qs, item_answers, lang_cfg.placement)
        adapt_out = run_adaptive_placement(
            questions,
            lambda q, ans=item_answers: ans[q.question_id],
            seed=seed + learner.learner_idx,
            cfg=adaptive_cfg,
        )

        fixed_cm[learner.true_level][fixed_out.level_code] += 1
        adapt_cm[learner.true_level][adapt_out.level_code] += 1
        total_adapt_questions += adapt_out.questions_asked

        f_hit = int(fixed_out.level_code == learner.true_level)
        a_hit = int(adapt_out.level_code == learner.true_level)
        fixed_ok += f_hit
        adapt_ok += a_hit
        if learner.is_borderline:
            border_total += 1
            fixed_border_ok += f_hit
            adapt_border_ok += a_hit
            if adapt_out.borderline_note is not None:
                adapt_border_flagged += 1

    fixed_acc = fixed_ok / n_learners
    adapt_acc = adapt_ok / n_learners
    avg_q = total_adapt_questions / n_learners
    q_ratio = avg_q / len(questions)

    meets_rule = (adapt_acc >= fixed_acc) and (avg_q <= 0.60 * len(questions))
    if meets_rule:
        decision = "ĐỀ XUẤT CÂN NHẮC TIẾP (chỉ sau khi có dữ liệu người thật để hiệu chuẩn độ khó)"
        reason = (
            f"Trên mô phỏng giả lập, thích ứng đạt {adapt_acc * 100:.2f}% (>= cố định {fixed_acc * 100:.2f}%) "
            f"với trung bình {avg_q:.2f}/{len(questions)} câu ({q_ratio * 100:.1f}% <= 60%)."
        )
    else:
        decision = "CHƯA ĐÁNG LÀM ENDPOINT THẬT"
        reasons = []
        if adapt_acc < fixed_acc:
            reasons.append(
                f"độ chính xác thích ứng ({adapt_acc * 100:.2f}%) thấp hơn đề cố định 30 câu ({fixed_acc * 100:.2f}%) "
                f"do phương sai nhiễu đoán mò 25% + lỡ tay 10% trên tối đa 12 câu lớn hơn trên 30 câu"
            )
        if avg_q > 0.60 * len(questions):
            reasons.append(f"số câu trung bình {avg_q:.2f} vượt ngưỡng 60% ({0.60 * len(questions):.1f} câu)")
        reason = "; ".join(reasons)

    return {
        "disclaimer": (
            "SỐ LIỆU MÔ PHỎNG TRÊN NGƯỜI HỌC GIẢ LẬP — KHÔNG PHẢI DỮ LIỆU NGƯỜI THẬT. "
            "Độ khó câu hỏi chỉ lấy theo nhãn mức (A1=-1, A2=0, B1=+1), chưa hiệu chuẩn bằng dữ liệu thật."
        ),
        "seed": seed,
        "n_learners": n_learners,
        "question_bank": {
            "total_questions": len(questions),
            "by_level": level_counts,
            "distinct_option_counts": sorted(option_counts),
            "guess_prob_verified": round(1.0 / next(iter(option_counts)), 4) if len(option_counts) == 1 else None,
            "slip_prob": SLIP_PROB,
        },
        "fixed_30": {
            "avg_questions": float(len(questions)),
            "correct_classifications": fixed_ok,
            "accuracy": round(fixed_acc, 4),
            "wilson_95": list(wilson_ci_95(fixed_ok, n_learners)),
            "borderline_accuracy": round(fixed_border_ok / border_total, 4) if border_total else 0.0,
            "borderline_n": border_total,
            "confusion_matrix": fixed_cm,
        },
        "adaptive_12": {
            "avg_questions": round(avg_q, 2),
            "question_ratio_vs_fixed": round(q_ratio, 4),
            "correct_classifications": adapt_ok,
            "accuracy": round(adapt_acc, 4),
            "wilson_95": list(wilson_ci_95(adapt_ok, n_learners)),
            "borderline_accuracy": round(adapt_border_ok / border_total, 4) if border_total else 0.0,
            "borderline_flagged_rate": round(adapt_border_flagged / border_total, 4) if border_total else 0.0,
            "borderline_n": border_total,
            "confusion_matrix": adapt_cm,
        },
        "decision_rule": "acc_adaptive >= acc_fixed AND avg_questions <= 60% * 30 (18.0 câu)",
        "meets_decision_rule": meets_rule,
        "decision": decision,
        "decision_reason": reason,
    }


def _print_cm(title: str, cm: dict[str, dict[str, int]]) -> None:
    print(f"  {title} (hàng = mức thật, cột = mức dự đoán):")
    print("         A1     A2     B1")
    for t in LEVELS:
        print(f"    {t}: {cm[t]['A1']:5d}  {cm[t]['A2']:5d}  {cm[t]['B1']:5d}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--n", type=int, default=2400, help="số người học giả lập (>= 2000)")
    parser.add_argument("--seed", type=int, default=20261205, help="seed cố định tất định")
    parser.add_argument("--json", action="store_true", help="in JSON thô")
    args = parser.parse_args(argv)

    res = run_simulation(n_learners=args.n, seed=args.seed)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    print("=" * 76)
    print(res["disclaimer"])
    print("=" * 76)
    qb = res["question_bank"]
    print(
        f"Seed={res['seed']} · N={res['n_learners']} người học giả lập (gồm {res['fixed_30']['borderline_n']} ca giáp ranh)"
    )
    print(
        f"Ngân hàng đề: {qb['total_questions']} câu {qb['by_level']} · số lựa chọn thật mỗi câu={qb['distinct_option_counts']} "
        f"-> đoán mò={qb['guess_prob_verified']*100:.0f}%, lỡ tay={qb['slip_prob']*100:.0f}%"
    )
    print("-" * 76)
    f30 = res["fixed_30"]
    adp = res["adaptive_12"]
    print(
        f"1) Placement cố định 30 câu : acc = {f30['accuracy']*100:.2f}% "
        f"({f30['correct_classifications']}/{res['n_learners']}, Wilson 95%={f30['wilson_95']}) "
        f"| số câu TB = {f30['avg_questions']:.2f} | giáp ranh = {f30['borderline_accuracy']*100:.2f}%"
    )
    _print_cm("Ma trận nhầm lẫn — Cố định 30 câu", f30["confusion_matrix"])
    print(
        f"2) Placement thích ứng (<=12): acc = {adp['accuracy']*100:.2f}% "
        f"({adp['correct_classifications']}/{res['n_learners']}, Wilson 95%={adp['wilson_95']}) "
        f"| số câu TB = {adp['avg_questions']:.2f} ({adp['question_ratio_vs_fixed']*100:.1f}% đề gốc) "
        f"| giáp ranh = {adp['borderline_accuracy']*100:.2f}% (gắn nhãn giáp ranh {adp['borderline_flagged_rate']*100:.1f}%)"
    )
    _print_cm("Ma trận nhầm lẫn — Thích ứng <= 12 câu", adp["confusion_matrix"])
    print("-" * 76)
    print(f"Quy tắc quyết định: {res['decision_rule']}")
    print(f"KẾT LUẬN: {res['decision']}")
    print(f"Lý do    : {res['decision_reason']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
