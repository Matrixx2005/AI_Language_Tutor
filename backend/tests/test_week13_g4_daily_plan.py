"""Tuần 13 – Lượt 4 (G4): Kế hoạch 'Bài hôm nay' không trùng bước, không vượt trình độ, tất định (0 LLM)."""
from __future__ import annotations

import importlib
import sys
import uuid

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT, get_settings
from app.core.languages import get_language_config
from app.exercises.validators import content_hash
from app.learning.daily_plan import build_daily_plan, is_item_level_allowed, step_unique_key
from app.learning.recommendations import LessonNode, load_lesson_graph
from app.models import ErrorEvent, Exercise, LearnerProfile, PlacementResult, TopicMastery, User
from app.schemas.auth import RegisterRequest
from app.services import week10
from app.services.account import delete_account
from app.services.auth import register_user

SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


def test_deduplicates_by_kind_and_target_keeping_higher_priority_and_allows_distinct_targets():
    error_ex = [
        {"id": "ex-err-1", "title": "Luyện lỗi: articles", "document_id": "gram-en-a1-articles-003", "topic": "articles", "level": "A1", "priority": 0},
        {"id": "ex-err-2", "title": "Luyện lỗi: articles", "document_id": "gram-en-a1-articles-003", "topic": "articles", "level": "A1", "priority": 1},
        {"id": "ex-err-3", "title": "Luyện lỗi: plurals", "document_id": "gram-en-a1-plurals-004", "topic": "plurals", "level": "A1", "priority": 2},
    ]
    fallback_ex = [
        {"id": "ex-fb-art", "title": "Bài luyện: articles", "document_id": "gram-en-a1-articles-003", "topic": "articles", "level": "A1", "priority": 0},
        {"id": "ex-fb-be", "title": "Bài luyện: verb be", "document_id": "gram-en-a1-be-001", "topic": "verb be", "level": "A1", "priority": 1},
    ]
    dictations = [{"id": f"d-{i}", "title": "Nghe chép (A1)", "level": "A1", "target_key": f"d-{i}"} for i in range(4)]
    vocabs = [{"id": f"w-{i}", "title": f"Từ mới: w-{i}", "level": "A1", "target_key": f"w-{i}"} for i in range(4)]

    plan = build_daily_plan(
        seed=20261210,
        due_reviews=[],
        dictation_pool=dictations,
        new_vocab_pool=vocabs,
        error_exercises=error_ex,
        fallback_exercises=fallback_ex,
        current_level="A1",
        min_minutes=5,
        max_minutes=10,
    )
    ex_steps = [s for s in plan.steps if s.kind == "exercise"]
    # Phải có ít nhất 2 bài tập KHÁC mục tiêu (articles + plurals), không gộp nhầm chỉ theo loại bước
    assert len(ex_steps) >= 2
    assert any(s.ref_id == "ex-err-1" and s.title == "Luyện lỗi: articles" for s in ex_steps)
    assert not any(s.ref_id in ("ex-err-2", "ex-fb-art") for s in ex_steps)
    assert sum(1 for s in ex_steps if "articles" in s.title) == 1

    # Mọi bước trong toàn kế hoạch đều có khóa (kind, target) duy nhất
    by_id = {it["id"]: it for it in (*error_ex, *fallback_ex, *dictations, *vocabs)}
    keys = [step_unique_key(s.kind, by_id[s.ref_id]) for s in plan.steps]
    assert len(keys) == len(set(keys))


def test_a1_never_gets_a2_or_b1_while_b1_can_receive_b1():
    pool = [
        {"id": "e-a1-be", "title": "Bài luyện: verb be", "document_id": "gram-en-a1-be-001", "level": "A1"},
        {"id": "e-a1-art", "title": "Bài luyện: articles", "document_id": "gram-en-a1-articles-003", "level": "A1"},
        {"id": "e-a2-pp", "title": "Bài luyện: present perfect", "document_id": "gram-en-a2-present-perfect-011", "level": "A2"},
        {"id": "e-b1-pp", "title": "Bài luyện: present perfect vs past", "document_id": "gram-en-b1-present-perfect-past-012", "level": "B1"},
    ]
    dicts = [
        {"id": "d-a1", "title": "Nghe chép (A1)", "level": "A1", "target_key": "d-a1"},
        {"id": "d-b1", "title": "Nghe chép (B1)", "level": "B1", "target_key": "d-b1"},
    ]

    plan_a1 = build_daily_plan(
        seed=7,
        due_reviews=[],
        dictation_pool=dicts,
        new_vocab_pool=[],
        error_exercises=[],
        fallback_exercises=pool,
        current_level="A1",
    )
    a1_refs = {s.ref_id for s in plan_a1.steps}
    assert "e-a2-pp" not in a1_refs and "e-b1-pp" not in a1_refs and "d-b1" not in a1_refs
    assert all("present perfect" not in s.title.lower() for s in plan_a1.steps)

    # Người học trình độ B1 nhận được bài B1 bình thường
    b1_only = [{"id": "e-b1-pp", "title": "Bài luyện: present perfect vs past", "document_id": "gram-en-b1-present-perfect-past-012", "level": "B1"}]
    plan_b1 = build_daily_plan(
        seed=7,
        due_reviews=[],
        dictation_pool=dicts,
        new_vocab_pool=[],
        error_exercises=[],
        fallback_exercises=b1_only,
        current_level="B1",
    )
    assert any(s.ref_id == "e-b1-pp" for s in plan_b1.steps)
    assert any(s.ref_id == "d-b1" for s in plan_b1.steps)


def test_prerequisite_exception_requires_both_completed_placement_and_mastered_prereqs():
    graph = {n.lesson_id: n for n in load_lesson_graph()}
    # gram-en-a2-past-simple-006 (A2) có tiên quyết duy nhất là gram-en-a1-present-simple-002 (A1)
    a2_past = {"id": "e-a2-past", "title": "Bài luyện: past simple", "document_id": "gram-en-a2-past-simple-006", "level": "A2"}
    a2_pp = {"id": "e-a2-pp", "title": "Bài luyện: present perfect", "document_id": "gram-en-a2-present-perfect-011", "level": "A2"}

    # 1) Tiên quyết đã đạt (0.75 >= 0.60) nhưng CHƯA làm placement → KHÔNG mở ngoại lệ
    assert (
        is_item_level_allowed(
            a2_past,
            current_level="A1",
            mastery={"gram-en-a1-present-simple-002": 0.75},
            has_completed_placement=False,
            graph_by_id=graph,
        )
        is False
    )
    # 2) Đã làm placement nhưng tiên quyết chưa đạt ngưỡng (0.55 < 0.60) → KHÔNG mở ngoại lệ
    assert (
        is_item_level_allowed(
            a2_past,
            current_level="A1",
            mastery={"gram-en-a1-present-simple-002": 0.55},
            has_completed_placement=True,
            graph_by_id=graph,
        )
        is False
    )
    # 3) ĐỒNG THỜI đã làm placement VÀ mọi tiên quyết >= 0.60 → cho phép đúng bài kế tiếp, vẫn chặn present perfect
    mastery_ok = {"gram-en-a1-present-simple-002": 0.75, "gram-en-a1-be-001": 0.80}
    assert (
        is_item_level_allowed(
            a2_past,
            current_level="A1",
            mastery=mastery_ok,
            has_completed_placement=True,
            graph_by_id=graph,
        )
        is True
    )
    assert (
        is_item_level_allowed(
            a2_pp,
            current_level="A1",
            mastery=mastery_ok,
            has_completed_placement=True,
            graph_by_id=graph,
        )
        is False
    )


def test_cold_start_and_strict_determinism():
    # Người mới hoàn toàn
    empty_plan = build_daily_plan(
        seed=99,
        due_reviews=[],
        dictation_pool=[{"id": "d1", "title": "Nghe chép (A1)", "level": "A1"}],
        new_vocab_pool=[{"id": "cat", "title": "Từ mới: cat", "level": "A1"}],
        error_exercises=[],
        fallback_exercises=[{"id": "e1", "title": "Bài luyện: verb be", "document_id": "gram-en-a1-be-001", "level": "A1"}],
        current_level="A1",
    )
    assert len(empty_plan.steps) == 3 and empty_plan.estimated_minutes <= 10.0

    # Tất định tuyệt đối: 12 ứng viên cùng priority, gọi lặp 6 lần với cùng seed phải ra y hệt thứ tự step_id
    big_vocab = [{"id": f"word-{i}", "title": f"Từ mới: word-{i}", "level": "A1", "target_key": f"word-{i}"} for i in range(12)]
    big_dict = [{"id": f"pair-{i}", "title": "Nghe chép (A1)", "level": "A1", "target_key": f"pair-{i}"} for i in range(12)]
    runs = [
        [
            s.step_id
            for s in build_daily_plan(
                seed=20261210,
                due_reviews=[],
                dictation_pool=big_dict,
                new_vocab_pool=big_vocab,
                error_exercises=[],
                fallback_exercises=[],
                current_level="A1",
            ).steps
        ]
        for _ in range(6)
    ]
    assert all(r == runs[0] for r in runs[1:])


def test_child_and_seeded_demo_learner_produce_valid_non_duplicate_in_level_plan(test_engine, monkeypatch):
    seed_mod = importlib.import_module("seed_demo_learner")
    cfg = get_language_config("en")
    marker = f"g4-test-{uuid.uuid4().hex[:6]}"
    demo_email = f"demo-g4-{uuid.uuid4().hex[:6]}@example.com"
    child_email = f"child-g4-{uuid.uuid4().hex[:6]}@example.com"
    monkeypatch.setenv(seed_mod.PASSWORD_ENV, "demo-g4-password")

    inserted_hashes: list[str] = []
    try:
        with Session(test_engine) as db:
            # Bổ sung vào DB test: 2 bài cùng topic articles (A1), 1 bài plurals (A1) và 1 bài present perfect (B1)
            specs = [
                ("A1", "gram-en-a1-articles-003", "articles", "article", "G4 A1 articles 1 ___ .", "a"),
                ("A1", "gram-en-a1-articles-003", "articles", "article", "G4 A1 articles 2 ___ .", "an"),
                ("A1", "gram-en-a1-plurals-004", "plurals", "plural_countable", "G4 A1 plurals ___ .", "cats"),
                ("B1", "gram-en-b1-present-perfect-past-012", "present perfect", "tense_form", "G4 B1 present perfect ___ .", "have"),
            ]
            for lv, doc_id, topic, err_code, sent, ans in specs:
                payload = {"sentence": f"{marker} {sent}"}
                h = content_hash("en", "cloze", payload, cfg)
                inserted_hashes.append(h)
                db.add(
                    Exercise(
                        language_code="en",
                        level_code=lv,
                        exercise_type="cloze",
                        document_id=doc_id,
                        topic=topic,
                        error_type=err_code,
                        prompt_payload=payload,
                        answer_key={"accepted": [ans]},
                        explanation="G4 test",
                        content_hash=h,
                        validation_status="validated",
                        review_status="approved",
                        generation_meta={"model_id": marker},
                    )
                )
            register_user(db, RegisterRequest(email=child_email, password="child-g4-password", age_group="child"))
            child_user = db.scalar(select(User).where(User.email == child_email))
            child_user.is_synthetic = True
            db.commit()

        # Chạy seed_demo_learner thật trên DB test cho tài khoản demo A1
        assert seed_mod.main(["--target", "test", "--email", demo_email, "--age", "adult", "--level", "A1"]) == 0

        with Session(test_engine) as db:
            demo_user = db.scalar(select(User).where(User.email == demo_email))
            child_user = db.scalar(select(User).where(User.email == child_email))
            assert demo_user is not None and child_user is not None

            # Mọi dòng mastery của tài khoản demo A1 đều thuộc bài A1
            graph_levels = {n.lesson_id: n.level for n in load_lesson_graph()}
            demo_mastery = list(db.scalars(select(TopicMastery).where(TopicMastery.user_id == demo_user.user_id)))
            assert demo_mastery and all(graph_levels[m.document_id] == "A1" for m in demo_mastery)

            for u in (demo_user, child_user):
                p1 = week10.get_today_plan(db, u)
                p2 = week10.get_today_plan(db, u)
                assert p1["steps"] == p2["steps"]  # tất định
                titles = [s["title"] for s in p1["steps"]]
                assert sum(1 for t in titles if "articles" in t.lower()) <= 1
                assert all("present perfect" not in t.lower() for t in titles)
                # Kiểm tra mọi bước exercise trong kế hoạch đều có level == A1 trong DB
                ex_ids = [uuid.UUID(s["ref_id"]) for s in p1["steps"] if s["kind"] == "exercise"]
                if ex_ids:
                    ex_levels = list(db.scalars(select(Exercise.level_code).where(Exercise.exercise_id.in_(ex_ids))))
                    assert all(lv == "A1" for lv in ex_levels)
    finally:
        with Session(test_engine) as db:
            for em in (demo_email, child_email):
                u = db.scalar(select(User).where(User.email == em))
                if u is not None:
                    delete_account(db, u)
            if inserted_hashes:
                db.execute(delete(Exercise).where(Exercise.content_hash.in_(inserted_hashes)))
            db.commit()


def test_exception_requires_every_prerequisite_even_below_current_level():
    """is_lesson_unlocked bỏ qua tiên quyết thấp hơn trình độ hiện tại; kế hoạch ngày thì phải đạt MỌI tiên quyết."""
    graph = {
        "x-a1": LessonNode("x-a1", "A1", 1, 5, ()),
        "x-a2": LessonNode("x-a2", "A2", 2, 5, ("x-a1",)),
        "x-b1": LessonNode("x-b1", "B1", 3, 5, ("x-a1", "x-a2")),
    }
    item = {"id": "e", "document_id": "x-b1", "level": "B1"}

    def allowed(mastery):
        return is_item_level_allowed(item, current_level="A2", mastery=mastery, has_completed_placement=True, graph_by_id=graph)

    assert allowed({"x-a1": 0.1, "x-a2": 0.9}) is False
    assert allowed({"x-a1": 0.6, "x-a2": 0.6}) is True


@pytest.mark.parametrize("seed", range(8))
def test_exercise_pick_follows_priority_for_any_seed(seed):
    pool = [{"id": f"p{i}", "title": f"Bài luyện: t{i}", "target_key": f"t{i}", "level": "A1", "priority": i}
            for i in (4, 1, 3, 0, 2)]
    plan = build_daily_plan(seed=seed, due_reviews=[], dictation_pool=[], new_vocab_pool=[], error_exercises=pool,
                            fallback_exercises=[], current_level="A1")
    assert {s.ref_id for s in plan.steps if s.kind == "exercise"} == {"p0", "p1"}


@pytest.mark.parametrize("status", [None, "in_progress", "completed"])
def test_today_plan_passes_real_placement_state(db_session, register_and_login, monkeypatch, status):
    email = f"g4-placement-{status}@example.com".lower()
    register_and_login(email)
    user = db_session.scalar(select(User).where(User.email == email))
    if status:
        done = {"completed_at": func.now(), "level_code": "A1", "score": 1, "max_score": 30} if status == "completed" else {}
        db_session.add(PlacementResult(user_id=user.user_id, language_code="en", question_set="g4", status=status, question_ids=[], **done))
        db_session.commit()
    seen: dict = {}
    real = week10.plan_fn.build_daily_plan
    monkeypatch.setattr(week10.plan_fn, "build_daily_plan", lambda **kw: (seen.update(kw), real(**kw))[1])
    week10.get_today_plan(db_session, user)
    assert seen["has_completed_placement"] is (status == "completed")
    assert seen["current_level"] == "A1"
