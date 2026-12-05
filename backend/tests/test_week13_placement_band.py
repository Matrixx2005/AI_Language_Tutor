"""Tuần 13 – Lượt 2 (D5): Test toàn diện cho Placement thích ứng (mô phỏng) và Thống kê band.
Không gọi LLM, 100% tất định. Sau đăng ký, KHÔNG thuộc thí nghiệm.
"""
from __future__ import annotations

import sys

import pytest

from app.core.config import PROJECT_ROOT, get_settings
from app.learning.adaptive_placement import (
    AdaptivePlacementConfig,
    answer_question,
    load_placement_questions,
    map_theta_to_level,
    run_adaptive_placement,
    select_next_question,
    start_adaptive_session,
)

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
import band_stats
import eval_freeze


# ---------- 1. Adaptive Placement (D1) ----------


def test_adaptive_pool_has_30_questions_and_deterministic_with_seed():
    qs = load_placement_questions()
    assert len(qs) == 30
    assert {len(q.options) for q in qs} == {4}

    out1 = run_adaptive_placement(qs, lambda q: q.correct_answer, seed=42)
    out2 = run_adaptive_placement(qs, lambda q: q.correct_answer, seed=42)
    assert out1 == out2
    assert out1.level_code == "B1"


def test_adaptive_never_repeats_questions_and_balances_categories():
    qs = load_placement_questions()
    cfg = AdaptivePlacementConfig(se_threshold=0.01, max_questions=12)
    out = run_adaptive_placement(qs, lambda q: q.options[0], seed=7, cfg=cfg)

    asked_ids = [r.question_id for r in out.history]
    assert len(asked_ids) == 12
    assert len(set(asked_ids)) == 12  # không bao giờ dùng câu lặp
    assert out.stop_reason == "max_questions"
    # Cân bằng ngữ pháp / từ vựng (chênh lệch tối đa <= 2 câu trong 12 câu)
    assert abs(out.category_counts["grammar"] - out.category_counts["vocabulary"]) <= 2

    # Gọi answer_question với câu đã dùng phải bị chặn
    st = start_adaptive_session(seed=1, cfg=cfg)
    first_q = select_next_question(st, qs, cfg=cfg)
    assert first_q is not None
    st2 = answer_question(st, first_q, first_q.correct_answer, cfg=cfg)
    with pytest.raises(ValueError):
        answer_question(st2, first_q, first_q.correct_answer, cfg=cfg)


def test_adaptive_stops_early_when_se_below_threshold():
    qs = load_placement_questions()
    # Đặt ngưỡng SE vừa phải (0.50) để hội tụ trước 12 câu ở vùng giữa A2
    cfg = AdaptivePlacementConfig(min_questions=6, max_questions=12, se_threshold=0.50)
    # Làm xen kẽ đúng/sai để năng lực giữ quanh A2 (thông tin Fisher cao nhất -> SE giảm nhanh nhất)
    step = {"i": 0}

    def responder(q):
        step["i"] += 1
        return q.correct_answer if step["i"] % 2 == 1 else next(o for o in q.options if o != q.correct_answer)

    out = run_adaptive_placement(qs, responder, seed=99, cfg=cfg)
    assert 6 <= out.questions_asked < 12
    assert out.stop_reason == "se_below_threshold"
    assert out.se < cfg.se_threshold


def test_adaptive_borderline_labels_and_confidence():
    cfg = AdaptivePlacementConfig(cut_a1_a2=-0.35, cut_a2_b1=0.55, borderline_margin=0.20)

    lvl_b, conf_b, note_b = map_theta_to_level(0.50, 0.42, cfg=cfg)
    assert lvl_b == "A2"
    assert note_b == "giáp ranh A2/B1"
    assert conf_b == "thấp"

    lvl_a, conf_a, note_a = map_theta_to_level(-0.30, 0.42, cfg=cfg)
    assert lvl_a == "A2"
    assert note_a == "giáp ranh A1/A2"
    assert conf_a == "thấp"

    lvl_clear, conf_clear, note_clear = map_theta_to_level(1.40, 0.40, cfg=cfg)
    assert lvl_clear == "B1"
    assert note_clear is None
    assert conf_clear == "cao"


def test_adaptive_flag_defaults_off_and_eval_forces_off(monkeypatch):
    s = get_settings()
    assert s.adaptive_placement is False

    on = s.model_copy(update={"adaptive_placement": True})
    monkeypatch.setattr("app.core.config.get_settings", lambda: on)
    ev = eval_freeze.eval_settings()
    assert ev.adaptive_placement is False


# ---------- 2. Band Stats CLI (D3) ----------


def test_wilson_ci_95_matches_hand_calculated_values():
    # k=50, n=100, z=1.959964 -> [0.4038, 0.5962]
    assert band_stats.wilson_ci_95(50, 100) == (0.4038, 0.5962)
    # k=0, n=10 -> [0.0, 0.2775]
    assert band_stats.wilson_ci_95(0, 10) == (0.0, 0.2775)
    # k=10, n=10 -> [0.7225, 1.0]
    assert band_stats.wilson_ci_95(10, 10) == (0.7225, 1.0)
    # n=0 -> (0.0, 0.0)
    assert band_stats.wilson_ci_95(0, 0) == (0.0, 0.0)


def test_band_stats_k_anonymity_excludes_synthetic_and_never_leaks_identifiers():
    rows = [
        # 6 người thật ở A1 (adult), 3 người thật ở A2 (child -> <5 phải bị che!), 0 người thật ở B1 (<5 phải bị che!)
        *[
            band_stats.LearnerStatRow(
                is_synthetic=False,
                age_group="adult",
                current_level="A1",
                placement_level="A1",
                weeks_since_join=3.0,
                mean_mastery=0.45,
            )
            for _ in range(6)
        ],
        *[
            band_stats.LearnerStatRow(
                is_synthetic=False,
                age_group="child",
                current_level="A2",
                placement_level="A1",
                weeks_since_join=3.0,
                mean_mastery=0.80,
            )
            for _ in range(3)
        ],
        # 10 tài khoản synthetic ở B1 -> mặc định PHẢI bị loại hoàn toàn
        *[
            band_stats.LearnerStatRow(
                is_synthetic=True,
                age_group="adult",
                current_level="B1",
                placement_level="B1",
                weeks_since_join=4.0,
                mean_mastery=0.90,
            )
            for _ in range(10)
        ],
    ]

    stats_real = band_stats.compute_band_stats(rows, include_synthetic=False)
    by_key = {(r["section"], r["segment"], r["metric"]): r for r in stats_real}

    # Tổng người thật = 9 (6 A1 + 3 A2 + 0 B1; 10 synthetic bị loại!)
    assert by_key[("current_level", "all", "A1")]["total"] == "9"
    assert by_key[("current_level", "all", "A1")]["count"] == "6"
    # Vì phần bù 9 - 6 = 3 < 5 nên tỷ lệ chính xác cũng bị ẩn để không suy ngược ra 3 người A2!
    assert by_key[("current_level", "all", "A1")]["rate"] == "ẩn (k<5)"
    # Ô A2 (3 người) và B1 (0 người) đều < 5 -> in "<5"
    assert by_key[("current_level", "all", "A2")]["count"] == "<5"
    assert by_key[("current_level", "all", "B1")]["count"] == "<5"
    # Cỡ mẫu n=9 < 30 -> phải có cảnh báo cỡ mẫu nhỏ
    assert "n < 30" in by_key[("current_level", "all", "A1")]["note"]

    # Khi bật include_synthetic=True -> tổng = 19, B1 = 10 (>=5 và phần bù 9 >=5 -> hiện tỷ lệ + Wilson)
    stats_all = band_stats.compute_band_stats(rows, include_synthetic=True)
    by_key_all = {(r["section"], r["segment"], r["metric"]): r for r in stats_all}
    assert by_key_all[("current_level", "all", "B1")]["total"] == "19"
    assert by_key_all[("current_level", "all", "B1")]["count"] == "10"
    assert by_key_all[("current_level", "all", "B1")]["rate"] == "52.6%"

    # Kiểm đầu ra văn bản và CSV không có email/UUID
    txt = band_stats.render_output(stats_real, as_csv=False, header_note="Kiểm thử")
    csv_txt = band_stats.render_output(stats_real, as_csv=True)
    assert "@" not in txt and "@" not in csv_txt
    assert "<5" in txt and "<5" in csv_txt

    # Nếu ai đó cố tình nhét email vào bảng -> chốt chặn phải từ chối
    tampered = [{**stats_real[0], "note": "leak@example.com"}]
    with pytest.raises(AssertionError):
        band_stats.render_output(tampered, as_csv=False)
