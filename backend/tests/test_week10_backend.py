"""Tuần 10 (Phần A — A1–A6): kiểm thử backend đầy đủ trên PostgreSQL thật + unit test thuần."""
from __future__ import annotations

import pytest
from sqlalchemy import func, select

from app.learning.daily_plan import build_daily_plan
from app.learning.dictation import grade_dictation, is_child_safe_dictation
from app.learning.story_packs import grade_story_quiz, validate_story_pack
from app.models import DailyPlanCompletion, DictationAttempt, DictationFlag, StoryPackAttempt, VocabProgress
from app.retrieval.extended import load_ngsl

# ≥ 30 câu nhạy cảm / tên riêng / tôn giáo / chính trị / bạo lực / người lớn phải bị lọc 100%
UNSAFE_32 = [
    "He wants to kill the monster.",
    "The soldier fired a gun yesterday.",
    "They found a bomb near the station.",
    "Smoking cigarettes is bad for health.",
    "He drank too much beer last night.",
    "Wine is served at dinner parties.",
    "Alcohol causes many traffic accidents.",
    "They went to a casino to gamble.",
    "The police arrested the thief today.",
    "He was sent to prison for years.",
    "She talked about suicide in class.",
    "The knife was very sharp and dangerous.",
    "There was blood on the floor.",
    "He bought illegal drugs on the street.",
    "The movie has naked scenes inside.",
    "Do not watch porn on the internet.",
    "They prayed to God every Sunday morning.",
    "The church is very old and big.",
    "He reads the Bible every single night.",
    "The president won the election last year.",
    "We should not argue about politics here.",
    "She went to vote in the parliament.",
    "He called his classmate an idiot yesterday.",
    "That is a stupid idea to try.",
    "Her parents got a divorce last month.",
    "My boyfriend gave me flowers yesterday.",
    "Tom went to the park this morning.",
    "Mary likes to play piano every day.",
    "We visited Boston during the summer.",
    "She bought a new iPhone from Apple.",
    "He watches YouTube videos all day.",
    "The war destroyed many small towns.",
]


def test_dictation_child_safety_blocks_all_32_unsafe_samples():
    leaked = [s for s in UNSAFE_32 if is_child_safe_dictation(s, "bản dịch tiếng Việt")]
    assert leaked == []
    assert is_child_safe_dictation("I like to read books every morning.", "Tôi thích đọc sách mỗi sáng.") is True


def test_dictation_grading_normalization_contractions_and_diff():
    # Hoa thường, dấu câu cuối, dấu nháy cong, viết tắt quy định → đúng 100%
    g1 = grade_dictation("I'm going to school today.", "i am going to school today")
    assert g1.is_correct is True and g1.score == 1.0

    g2 = grade_dictation("She doesn’t like cold water!", "she does not like cold water.")
    assert g2.is_correct is True and g2.score == 1.0

    g3 = grade_dictation("I can't swim very fast.", "I cannot swim very fast")
    assert g3.is_correct is True and g3.score == 1.0

    # Thiếu mạo từ 'a' → missing + taxonomy 'article'
    g4 = grade_dictation("She is a teacher.", "She is teacher")
    assert g4.is_correct is False and g4.score < 1.0
    assert any(t.status == "missing" and t.expected == "a" for t in g4.diff)
    assert "article" in g4.error_types


def test_daily_plan_respects_budget_no_duplicates_and_cold_start():
    # Người mới hoàn toàn (không có thẻ ôn, không có lỗi) vẫn ra kế hoạch hợp lệ 5–10 phút
    plan = build_daily_plan(
        seed=20261202,
        due_reviews=[],
        dictation_pool=[{"id": f"d{i}", "title": f"D{i}"} for i in range(6)],
        new_vocab_pool=[{"id": f"v{i}", "title": f"V{i}"} for i in range(6)],
        error_exercises=[],
        fallback_exercises=[{"id": f"e{i}", "title": f"E{i}"} for i in range(4)],
        min_minutes=5,
        max_minutes=10,
    )
    assert 5.0 <= plan.estimated_minutes <= 10.0
    ids = [s.step_id for s in plan.steps]
    assert len(ids) == len(set(ids))
    # Tất định cùng hạt giống
    plan2 = build_daily_plan(
        seed=20261202,
        due_reviews=[],
        dictation_pool=[{"id": f"d{i}", "title": f"D{i}"} for i in range(6)],
        new_vocab_pool=[{"id": f"v{i}", "title": f"V{i}"} for i in range(6)],
        error_exercises=[],
        fallback_exercises=[{"id": f"e{i}", "title": f"E{i}"} for i in range(4)],
        min_minutes=5,
        max_minutes=10,
    )
    assert [s.step_id for s in plan.steps] == [s.step_id for s in plan2.steps]


def test_story_pack_validator_checks_ngsl_and_safety():
    ngsl = load_ngsl()
    good_sentences = [
        {"en": "Every morning I wake up early and eat a small meal with my family at home.", "vi": "Mỗi sáng tôi dậy sớm và ăn bữa nhỏ cùng gia đình ở nhà."},
        {"en": "After that I walk to school with my friend and we talk about our favorite books.", "vi": "Sau đó tôi đi bộ tới trường cùng bạn và chúng tôi nói về những cuốn sách yêu thích."},
        {"en": "Our teacher is very kind and helps us learn new English words every single day.", "vi": "Cô giáo rất tốt bụng và giúp chúng tôi học từ tiếng Anh mới mỗi ngày."},
        {"en": "In the afternoon we play a fun game in the yard before going home to rest.", "vi": "Buổi chiều chúng tôi chơi trò chơi vui ở sân trước khi về nhà nghỉ ngơi."},
    ]
    pack = {
        "id": "pack-a1-test",
        "level": "A1",
        "title": "A Happy School Day",
        "review_status": "unreviewed",
        "sentences": good_sentences,
        "new_words": [{"word": "favorite", "meaning_vi": "yêu thích"}, {"word": "yard", "meaning_vi": "sân"}, {"word": "meal", "meaning_vi": "bữa ăn"}],
        "quizzes": [
            {"id": "q1", "question": "Who does the writer eat with?", "options": ["Family", "Teacher", "Doctor", "Driver"], "answer": "Family", "explanation_vi": "Câu 1 nêu ăn cùng gia đình."},
            {"id": "q2", "question": "How does the writer go to school?", "options": ["Walk", "Bus", "Train", "Plane"], "answer": "Walk", "explanation_vi": "Câu 2 nêu đi bộ tới trường."},
            {"id": "q3", "question": "Where do they play in the afternoon?", "options": ["In the yard", "In a shop", "On a boat", "At a bank"], "answer": "In the yard", "explanation_vi": "Câu 4 nêu chơi ở sân."},
        ],
    }
    assert validate_story_pack(pack, ngsl) == []
    graded = grade_story_quiz(pack, {"q1": "Family", "q2": "Bus", "q3": "In the yard"})
    assert graded["correct_count"] == 2 and graded["total_questions"] == 3

    # NGSL thấp → phải bị loại
    bad_ngsl = dict(pack, sentences=[{"en": " ".join(["xylophone"] * 65), "vi": "x"}])
    assert any(r.startswith("ngsl_coverage_below_90") for r in validate_story_pack(bad_ngsl, ngsl))


def test_week10_api_vocab_dictation_flags_today_and_export_delete_isolation(client, register_and_login, db_session, monkeypatch):
    from app.core.config import get_settings
    dev_settings = get_settings().model_copy(update={"show_unreviewed_content": True})
    monkeypatch.setattr("app.services.week10.get_settings", lambda: dev_settings)

    headers_a = register_and_login("w10_user_a@example.com")
    headers_b = register_and_login("w10_user_b@example.com")

    # 1) Vocab: lấy thẻ mới (mỗi thẻ có ≥ 1 ví dụ: câu của bộ chủ đề hoặc Tatoeba), nộp idempotent, cô lập giữa A và B
    r_new = client.get("/api/v1/vocab/new?limit=3", headers=headers_a)
    assert r_new.status_code == 200
    cards = r_new.json()
    assert len(cards) == 3
    assert all(len(c["examples"]) >= 1 and c["examples"][0]["source"] in ("topic", "Tatoeba") for c in cards)
    assert all(c["level"] == "A1" for c in cards)  # tài khoản mới ở A1: từ mới đúng trình độ

    word = cards[0]["word"]
    r_rev1 = client.post("/api/v1/vocab/review", headers=headers_a, json={"word": word, "remembered": True, "submission_key": "k1"})
    assert r_rev1.status_code == 200 and r_rev1.json()["box"] == 1  # từ mới luôn gặp lại ngày mai
    # Idempotent replay cùng submission_key → giữ nguyên hộp
    r_rev2 = client.post("/api/v1/vocab/review", headers=headers_a, json={"word": word, "remembered": True, "submission_key": "k1"})
    assert r_rev2.status_code == 200 and r_rev2.json()["box"] == 1 and r_rev2.json()["idempotent_replay"] is True
    # B không thấy tiến độ của A
    assert client.get("/api/v1/vocab/summary", headers=headers_b).json()["total_started"] == 0

    # 2) Dictation: lấy câu, nộp bài, và báo câu lạ ẩn ngay với A + ẩn toàn bộ sau 2 báo (A & B)
    r_d = client.get("/api/v1/dictation/next", headers=headers_a)
    assert r_d.status_code == 200
    pair_id = r_d.json()["pair_id"]
    speak_text = r_d.json()["speak_text"]
    r_sub = client.post("/api/v1/dictation/submit", headers=headers_a, json={"pair_id": pair_id, "user_text": speak_text, "listen_count": 2})
    assert r_sub.status_code == 201 and r_sub.json()["is_correct"] is True

    r_flag_a = client.post("/api/v1/dictation/flag", headers=headers_a, json={"pair_id": pair_id, "reason": "Khó nghe"})
    assert r_flag_a.status_code == 201 and r_flag_a.json()["hidden_for_you"] is True and r_flag_a.json()["hidden_globally"] is False
    assert client.get("/api/v1/dictation/next", headers=headers_a).json()["pair_id"] != pair_id

    r_flag_b = client.post("/api/v1/dictation/flag", headers=headers_b, json={"pair_id": pair_id, "reason": "Câu lạ"})
    assert r_flag_b.status_code == 201 and r_flag_b.json()["hidden_globally"] is True

    # 3) DailyPlan: chưa làm đủ BƯỚC TRONG KẾ HOẠCH → 409; làm đúng các bước đó → 200
    r_today = client.get("/api/v1/today", headers=headers_a)
    assert r_today.status_code == 200
    plan = r_today.json()
    min_req = max(1, plan["min_steps_to_complete"])
    if plan["completed_steps"] < min_req:
        assert client.post("/api/v1/today/complete", headers=headers_a).status_code == 409
    todo = [st for st in plan["steps"] if not st["completed"] and st["kind"] in ("vocab", "dictation")]
    for st in todo[: max(0, min_req - plan["completed_steps"])]:
        if st["kind"] == "vocab":
            r = client.post("/api/v1/vocab/review", headers=headers_a, json={"word": st["ref_id"], "remembered": True})
            assert r.status_code == 200
        else:
            r = client.post("/api/v1/dictation/submit", headers=headers_a, json={"pair_id": st["ref_id"], "user_text": "x", "listen_count": 1})
            assert r.status_code == 201
    plan = client.get("/api/v1/today", headers=headers_a).json()
    assert plan["completed_steps"] >= min_req
    assert client.post("/api/v1/today/complete", headers=headers_a).status_code == 200

    # 4) Export có đủ 5 bảng mới; xóa tài khoản A xóa sạch dữ liệu của A, KHÔNG ảnh hưởng B
    exp = client.get("/api/v1/account/export", headers=headers_a).json()
    for key in ("vocab_progress", "dictation_attempts", "dictation_flags", "story_pack_attempts", "daily_plan_completions"):
        assert key in exp
    assert len(exp["vocab_progress"]) >= 1
    assert len(exp["dictation_attempts"]) >= 1

    # B làm 1 từ để xác nhận không bị ảnh hưởng khi A xóa tài khoản
    assert client.post("/api/v1/vocab/review", headers=headers_b, json={"word": word, "remembered": False}).status_code == 200
    assert client.post("/api/v1/account/delete", headers=headers_a, json={"password": "mat-khau-an-toan"}).status_code == 204
    assert client.get("/api/v1/vocab/summary", headers=headers_b).json()["total_started"] == 1
    assert db_session.scalar(select(func.count()).select_from(VocabProgress)) == 1
    assert db_session.scalar(select(func.count()).select_from(DictationAttempt)) == 0
    assert db_session.scalar(select(func.count()).select_from(DailyPlanCompletion)) == 0
    assert db_session.scalar(select(func.count()).select_from(DictationFlag)) == 1  # cờ của B còn nguyên


def test_daily_plan_respects_budget_and_deduplicates():
    """DailyPlan không bao giờ vượt max_minutes và loại bỏ hoàn toàn mục trùng lặp."""
    reviews = [{"id": "r1", "title": "R1"}, {"id": "r1", "title": "R1 dup"}, {"id": "r2", "title": "R2"}, {"id": "r3", "title": "R3"}]
    dictations = [{"id": "d1", "title": "D1"}, {"id": "d1", "title": "D1 dup"}, {"id": "d2", "title": "D2"}, {"id": "d3", "title": "D3"}]
    vocabs = [{"id": "v1", "title": "V1"}, {"id": "v1", "title": "V1 dup"}, {"id": "v2", "title": "V2"}, {"id": "v3", "title": "V3"}]
    exercises = [{"id": "e1", "title": "E1"}, {"id": "e1", "title": "E1 dup"}, {"id": "e2", "title": "E2"}]

    plan = build_daily_plan(
        seed=42,
        due_reviews=reviews,
        dictation_pool=dictations,
        new_vocab_pool=vocabs,
        error_exercises=exercises,
        fallback_exercises=exercises,
        max_minutes=5,
    )
    assert plan.estimated_minutes <= 5.0
    keys = [(s.kind, s.ref_id) for s in plan.steps]
    assert len(keys) == len(set(keys))

    plan_full = build_daily_plan(
        seed=42,
        due_reviews=[{"id": "r1", "title": "R1"}, {"id": "r1", "title": "R1 dup"}],
        dictation_pool=[],
        new_vocab_pool=[],
        error_exercises=[],
        fallback_exercises=[],
        max_minutes=10,
    )
    full_keys = [(s.kind, s.ref_id) for s in plan_full.steps]
    assert len(full_keys) == len(set(full_keys)) == 1


def test_flagged_dictation_is_excluded_from_safe_pool(client, register_and_login, db_session, monkeypatch):
    """Câu đã bị báo xấu phải bị loại ngay khỏi safe_dictation_pool của người báo."""
    from app.core.config import get_settings
    from app.models.user import User
    from app.services.week10 import safe_dictation_pool

    dev_settings = get_settings().model_copy(update={"show_unreviewed_content": True})
    monkeypatch.setattr("app.services.week10.get_settings", lambda: dev_settings)

    headers_a = register_and_login("flagpool@example.com")
    user_a = db_session.scalar(select(User).where(User.email == "flagpool@example.com"))
    pool_before = safe_dictation_pool(db_session, user_a)
    assert len(pool_before) > 0
    target_id = pool_before[0].pair_id

    resp = client.post("/api/v1/dictation/flag", headers=headers_a, json={"pair_id": target_id, "reason": "không phù hợp"})
    assert resp.status_code == 201
    pool_after = safe_dictation_pool(db_session, user_a)
    assert target_id not in {p.pair_id for p in pool_after}

