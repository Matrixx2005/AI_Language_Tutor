"""Tuần 12 (Mục 2): Kiểm thử đồ thị 33 bài học và recommend_lessons trên >= 12 hồ sơ tổng hợp."""
from __future__ import annotations

import json
from pathlib import Path

from app.learning.recommendations import (
    LearnerRecommendationState,
    LessonNode,
    VALID_REASON_CODES,
    is_lesson_unlocked,
    load_lesson_graph,
    recommend_lessons,
    validate_lesson_graph,
)

ROOT = Path(__file__).resolve().parents[2]


def test_lesson_graph_v1_validates_all_33_lessons_no_cycles_no_inversions():
    raw = json.loads((ROOT / "data" / "processed" / "grammar_lessons_v1.json").read_text(encoding="utf-8"))
    items = raw if isinstance(raw, list) else raw.get("lessons", raw.get("items", []))
    valid_ids = {x["document_id"] for x in items}

    graph = load_lesson_graph()
    assert len(graph) == 33
    assert validate_lesson_graph(graph, valid_ids) == []

    # Phát hiện vòng lặp
    cyclic = [
        LessonNode("a", "A1", 1, 5, ("b",)),
        LessonNode("b", "A1", 2, 5, ("a",)),
    ]
    assert any(e.startswith("cycle_detected") for e in validate_lesson_graph(cyclic))

    # Phát hiện A1 phụ thuộc B1
    inverted = [
        LessonNode("b1-1", "B1", 1, 6, ()),
        LessonNode("a1-1", "A1", 2, 5, ("b1-1",)),
    ]
    assert any(e.startswith("level_inversion") for e in validate_lesson_graph(inverted))

    # Phát hiện ID lạ
    assert any(e.startswith("unknown_lesson_id") for e in validate_lesson_graph(inverted, {"b1-1"}))


def test_recommend_lessons_invariants_across_12_learner_profiles():
    graph = load_lesson_graph()
    by_id = {n.lesson_id: n for n in graph}

    all_a1_mastered = {n.lesson_id: 0.9 for n in graph if n.level == "A1"}
    all_a1_a2_mastered = {n.lesson_id: 0.9 for n in graph if n.level in ("A1", "A2")}

    profiles = [
        # 1. Người mới hoàn toàn A1
        LearnerRecommendationState("A1", {}),
        # 2. Người mới từ placement vào A2
        LearnerRecommendationState("A2", {}),
        # 3. Người mới từ placement vào B1
        LearnerRecommendationState("B1", {}),
        # 4. Yếu một chủ đề A1 (tiên quyết đã đạt)
        LearnerRecommendationState("A1", {"gram-en-a1-be-001": 0.85, "gram-en-a1-articles-003": 0.30}),
        # 5. Đến hạn ôn nhiều bài
        LearnerRecommendationState(
            "A1",
            {"gram-en-a1-be-001": 0.8, "gram-en-a1-articles-003": 0.7},
            due_review_lessons=("gram-en-a1-be-001", "gram-en-a1-articles-003"),
        ),
        # 6. Đã giỏi toàn bộ A1
        LearnerRecommendationState("A1", all_a1_mastered),
        # 7. Đã giỏi A1 nhưng đã làm 1 thử thách hôm nay
        LearnerRecommendationState("A1", all_a1_mastered, challenges_today=1),
        # 8. Đang bỏ dở giữa chừng A2
        LearnerRecommendationState("A2", {"gram-en-a2-past-simple-006": 0.45, "gram-en-a2-present-continuous-007": 0.8}),
        # 9. Vừa làm bài đầu tiên A1 (không được lặp ngay nếu còn bài khác)
        LearnerRecommendationState("A1", {"gram-en-a1-be-001": 0.8}, recent_lesson_ids=("gram-en-a1-be-001",)),
        # 10. Đã giỏi toàn bộ A1+A2, đang học B1
        LearnerRecommendationState("B1", all_a1_a2_mastered),
        # 11. B1 yếu nhiều chủ điểm + đến hạn ôn
        LearnerRecommendationState(
            "B1",
            {**all_a1_a2_mastered, "gram-en-b1-modals-013": 0.25, "gram-en-b1-passive-voice-028": 0.40},
            due_review_lessons=("gram-en-b1-modals-013",),
        ),
        # 12. Đã thành thạo tất cả 33 bài (vẫn luôn trả >= 1 gợi ý ôn nhẹ)
        LearnerRecommendationState("B1", {n.lesson_id: 0.95 for n in graph}, recent_lesson_ids=("gram-en-a1-be-001",)),
    ]

    for idx, prof in enumerate(profiles):
        recs1 = recommend_lessons(prof, graph, seed=20261202 + idx)
        recs2 = recommend_lessons(prof, graph, seed=20261202 + idx)
        assert recs1 == recs2, f"Profile {idx} not deterministic"
        assert 1 <= len(recs1) <= 3, f"Profile {idx} count={len(recs1)}"

        # Không trùng lesson_id
        ids = [r.lesson_id for r in recs1]
        assert len(ids) == len(set(ids))

        # Tối đa 1 challenge/ngày
        ch_count = sum(1 for r in recs1 if r.reason_code == "challenge")
        assert prof.challenges_today + ch_count <= 1

        for r in recs1:
            assert r.reason_code in VALID_REASON_CODES
            assert 1 <= len(r.reason_vi) <= 90
            # Không gợi ý bài khóa
            assert is_lesson_unlocked(by_id[r.lesson_id], prof.mastery, by_id, prof.current_level), f"Locked recommended: {r.lesson_id}"

    # Kiểm tra riêng: ưu tiên review_due lên đầu ở hồ sơ 5
    recs_due = recommend_lessons(profiles[4], graph, seed=1)
    assert recs_due[0].reason_code == "review_due"
    # Kiểm tra riêng: hồ sơ 9 không lặp bài vừa làm
    recs_recent = recommend_lessons(profiles[8], graph, seed=1)
    assert "gram-en-a1-be-001" not in {r.lesson_id for r in recs_recent}


def test_get_learn_recommendations_endpoint_returns_path_and_recs(client, register_and_login):
    headers = register_and_login("rec_api@example.com")
    r = client.get("/api/v1/learn/recommendations", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert len(body["path"]) == 33
    assert 1 <= len(body["recommendations"]) <= 3
    # Người mới A1: bài đầu tiên mở khóa, bài có tiên quyết bị khóa
    status_by_id = {p["lesson_id"]: p["status"] for p in body["path"]}
    assert status_by_id["gram-en-a1-be-001"] == "unlocked"
    assert status_by_id["gram-en-a1-articles-003"] == "locked"

