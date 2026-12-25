"""Tuần 6A qua API (DB test, FakeLLM): llm_usage + hạn mức ngày, solution chỉ khi đã chấm, lịch ôn, dashboard, /next v2, lên cấp."""
import json

import pytest
from sqlalchemy import func, select

from app.api.deps import get_llm
from app.api.routes.exercises import get_grader_llm
from app.core.languages import get_language_config
from app.exercises.validators import content_hash
from app.llm.errors import LLMTimeoutError
from app.llm.fake import Fail, FakeLLM, Reply
from app.llm.service import LLMService
from app.models import Exercise, LlmUsage, ReviewItem, TopicMastery

CFG = get_language_config("en")
GRADE_OK = json.dumps({"verdict": "correct", "score": 1, "errors": [], "feedback_vi": "Tốt"})
FORBIDDEN = {"answer_key", "accepted", "reference", "rubric", "explanation", "correct_answers"}


def keys_deep(value) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in keys_deep(v)}
    if isinstance(value, list):
        return {k for v in value for k in keys_deep(v)}
    return set()


def add(db, t, payload, key, doc="gram-en-a1-articles-003", level="A1", error_type="article"):
    ex = Exercise(language_code="en", level_code=level, exercise_type=t, document_id=doc, topic="t", error_type=error_type,
                  prompt_payload=payload, answer_key=key, explanation="Giải thích.", content_hash=content_hash("en", t, payload, CFG),
                  validation_status="validated")
    db.add(ex)
    db.flush()
    return ex


@pytest.fixture
def bank(db_session):
    return {
        "mcq": add(db_session, "mcq", {"question": "I have ___ apple.", "options": ["a", "an", "the", "some"]}, {"answer": "an"}),
        "cloze": add(db_session, "cloze", {"sentence": "She is ___ engineer."}, {"accepted": ["an"]}),
        "translate": add(db_session, "translate_vi_en", {"source_vi": "Tôi có một quả táo."}, {"reference": "I have an apple.", "rubric": ["an"]}),
        "past": add(db_session, "mcq", {"question": "Yesterday I ___ home.", "options": ["go", "went", "gone", "going"]}, {"answer": "went"},
                    doc="gram-en-a2-past-simple-006", level="A2", error_type="tense_form"),
    }


def use_llm(client, provider):
    service = LLMService(provider, model="fake-model", max_retries=0, sleep=lambda _: None)
    client.app.dependency_overrides[get_grader_llm] = lambda: service
    client.app.dependency_overrides[get_llm] = lambda: service
    return provider


def submit(client, headers, ex, text):
    return client.post(f"/api/v1/exercises/{ex.exercise_id}/attempts", headers=headers, json={"answer": {"text": text}})


def usage(db, purpose=None, before=frozenset()):
    """Tổng lời gọi; `before` = usage_id có sẵn trước test (dòng tồn đọng trong DB test) để bỏ qua."""
    q = select(func.coalesce(func.sum(LlmUsage.calls), 0))
    if before:
        q = q.where(LlmUsage.usage_id.notin_(before))
    return db.scalar(q.where(LlmUsage.purpose == purpose) if purpose else q)


def usage_ids(db) -> frozenset:
    """Chụp các dòng llm_usage đã có TRƯỚC khi test làm gì (ví dụ do một lần chạy thử trực tiếp để lại)."""
    return frozenset(db.scalars(select(LlmUsage.usage_id)))


def new_usage_rows(db, before, purpose=None) -> list:
    q = select(LlmUsage).where(LlmUsage.usage_id.notin_(before)) if before else select(LlmUsage)
    return list(db.scalars(q.where(LlmUsage.purpose == purpose) if purpose else q))


# ---------- C0.1 llm_usage ----------


def test_real_llm_calls_are_recorded_by_purpose_fake_is_not(client, register_and_login, bank, db_session):
    before = usage_ids(db_session)
    today_before = client.get("/api/v1/system/status").json()["llm_calls_today"]
    headers = register_and_login()
    use_llm(client, FakeLLM(default=Reply(GRADE_OK)))  # consumes_quota=False → fake
    assert submit(client, headers, bank["translate"], "I own an apple.").status_code == 201
    assert usage(db_session, before=before) == 0
    use_llm(client, FakeLLM(default=Reply(GRADE_OK), consumes_quota=True))  # giả lập nhà cung cấp thật
    assert submit(client, headers, bank["translate"], "I have one apple.").status_code == 201
    sid = client.post("/api/v1/chat/sessions", headers=headers).json()["session_id"]
    assert client.post(f"/api/v1/chat/sessions/{sid}/messages", headers=headers, json={"content": "hi"}).status_code == 200
    assert (usage(db_session, "grading", before), usage(db_session, "chat", before), usage(db_session, before=before)) == (1, 1, 2)
    (row,) = new_usage_rows(db_session, before, "grading")
    assert row.status == "ok" and row.model_id == "fake-model" and row.user_id is not None
    status = client.get("/api/v1/system/status").json()
    assert status["llm_calls_today"] - (today_before or 0) == 2  # mức tăng, không phụ thuộc dòng tồn đọng


def test_failed_real_call_is_recorded_as_error(client, register_and_login, bank, db_session):
    before = usage_ids(db_session)
    use_llm(client, FakeLLM([Fail(LLMTimeoutError())], consumes_quota=True))
    assert submit(client, register_and_login(), bank["translate"], "I own an apple.").status_code == 504
    (row,) = new_usage_rows(db_session, before)
    assert (row.purpose, row.status, row.error_code) == ("grading", "error", "llm_timeout")


def test_daily_cap_blocks_both_chat_and_grading(client, register_and_login, bank, db_session, limited):
    limited(llm_global_per_day=1, chat_user_per_minute=0)
    from app.core.config import get_settings

    settings = get_settings().model_copy(update={"llm_global_per_day": 1})
    import app.services.exercises as ex_service

    ex_service_get = ex_service.get_settings
    try:
        ex_service.get_settings = lambda: settings
        provider = use_llm(client, FakeLLM(default=Reply(GRADE_OK), consumes_quota=True))
        headers = register_and_login()
        assert submit(client, headers, bank["translate"], "I own an apple.").status_code == 201  # lời gọi thứ 1 (đạt trần)
        blocked = submit(client, headers, bank["translate"], "I own an apple!")
        assert blocked.status_code == 429 and blocked.json()["error"]["code"] == "service_busy"
        assert blocked.json()["error"]["details"][0]["attempt_id"]  # bài làm vẫn lưu (pending)
        sid = client.post("/api/v1/chat/sessions", headers=headers).json()["session_id"]
        chat = client.post(f"/api/v1/chat/sessions/{sid}/messages", headers=headers, json={"content": "hi"})
        assert chat.status_code == 429 and chat.json()["error"]["code"] == "service_busy"
        assert len(provider.calls) == 1
        assert submit(client, headers, bank["mcq"], "an").status_code == 201  # bài chấm bằng quy tắc vẫn làm được
    finally:
        ex_service.get_settings = ex_service_get


# ---------- C0.2 solution chỉ khi đã chấm ----------


def test_pending_attempt_never_exposes_solution(client, register_and_login, bank):
    use_llm(client, FakeLLM([Fail(LLMTimeoutError())]))
    headers = register_and_login()
    failed = submit(client, headers, bank["translate"], "I own an apple.")
    assert failed.status_code == 504
    history = client.get("/api/v1/exercises/history", headers=headers).json()
    assert history[0]["grading_status"] == "pending" and history[0]["solution"] is None
    assert not (keys_deep(history) & FORBIDDEN)
    dash = client.get("/api/v1/dashboard", headers=headers).json()
    assert not (keys_deep(dash) & FORBIDDEN) and dash["recent_attempts"][0]["is_correct"] is None


# ---------- C1/C2/C4 qua API ----------


def test_wrong_answer_creates_review_mastery_first_attempt_only_and_dashboard(client, register_and_login, bank, db_session, monkeypatch):
    headers = register_and_login()
    assert submit(client, headers, bank["mcq"], "a").json()["is_correct"] is False      # lần đầu SAI
    assert submit(client, headers, bank["mcq"], "an").json()["is_correct"] is True      # làm lại đúng
    assert submit(client, headers, bank["cloze"], "an").json()["is_correct"] is True     # cùng chủ đề, lần đầu đúng
    m = db_session.scalars(select(TopicMastery)).one()
    assert m.attempts == 2 and m.correct == 1  # lần làm lại không tính vào thành thạo
    assert m.mastery == pytest.approx(0.404, abs=1e-6)  # mcq sai: 0,3 + 0,15·(0 − 0,3) = 0,255; cloze đúng: 0,255 + 0,2·(1 − 0,255) = 0,404
    item = db_session.scalars(select(ReviewItem)).one()
    assert item.box == 2 and item.lapses == 0 and item.last_result == "correct"  # làm lại đúng → lên hộp 2
    dash = client.get("/api/v1/dashboard", headers=headers).json()
    assert dash["first_attempts"] == 2 and dash["total_attempts"] == 3
    assert dash["accuracy_by_type"] == {"cloze": 1.0, "mcq": 0.0}  # theo LẦN ĐẦU
    assert dash["stars"] == 1 and dash["streak_days"] == 1 and dash["done_today"] == 3
    assert dash["top_errors"][0]["name_vi"].startswith("Mạo từ")
    assert client.get("/api/v1/errors/summary", headers=headers).json()["accuracy_by_type"] == {"cloze": 1.0, "mcq": 0.0}


def test_review_due_returns_due_items_and_next_has_reason(client, register_and_login, bank, db_session):
    headers = register_and_login()
    submit(client, headers, bank["mcq"], "a")
    assert client.get("/api/v1/review/due", headers=headers).json() == []  # đến hạn từ ngày mai
    item = db_session.scalars(select(ReviewItem)).one()
    from datetime import datetime, timedelta, timezone

    item.due_at = datetime.now(timezone.utc) - timedelta(hours=1)  # giả lập đã đến hạn
    db_session.flush()
    due = client.get("/api/v1/review/due", headers=headers).json()
    assert [d["exercise_id"] for d in due] == [str(bank["mcq"].exercise_id)] and due[0]["reason"]["code"] == "review_due"
    assert not (keys_deep(due) & FORBIDDEN)
    nxt = client.get("/api/v1/exercises/next", headers=headers).json()
    assert nxt["reason"]["code"] == "review_due" and nxt["exercise_id"] == str(bank["mcq"].exercise_id)
    summary = client.get("/api/v1/review/summary", headers=headers).json()
    assert summary["due_today"] == 1 and summary["due_by_topic"] == {"gram-en-a1-articles-003": 1}
    assert summary["box_intervals_days"] == [1, 2, 4, 8, 16]
    assert len(summary["box_counts"]) == 5 and sum(summary["box_counts"]) == summary["active"]


def test_next_reason_without_reviews_and_level_up_not_eligible(client, register_and_login, bank):
    headers = register_and_login()
    first = client.get("/api/v1/exercises/next", headers=headers).json()
    assert first["reason"]["code"] in {"new_topic", "practice"} and first["reason"]["message"]
    level_up = client.post("/api/v1/learning/level-up", headers=headers)
    assert level_up.status_code == 409 and level_up.json()["error"]["code"] == "level_up_not_eligible"


def test_daily_goal_validated_and_dashboard_is_per_user(client, register_and_login, bank):
    alice = register_and_login("alice@example.com")
    bob = register_and_login("bob@example.com")
    assert client.patch("/api/v1/profile/me", headers=alice, json={"daily_goal": 0}).status_code == 422
    assert client.patch("/api/v1/profile/me", headers=alice, json={"daily_goal": 51}).status_code == 422
    assert client.patch("/api/v1/profile/me", headers=alice, json={"daily_goal": 5}).json()["daily_goal"] == 5
    submit(client, alice, bank["mcq"], "a")
    bob_dash = client.get("/api/v1/dashboard", headers=bob).json()
    assert bob_dash["total_attempts"] == 0 and bob_dash["top_errors"] == [] and bob_dash["review"]["active"] == 0
    assert client.get("/api/v1/dashboard", headers=alice).json()["goal_progress"] == 0.2


# ---------- C0.5 ưu tiên bài chấm bằng quy tắc ----------


@pytest.mark.parametrize("mode,used", [("true", 0), ("auto", 8)])
def test_prefer_rule_graded_skips_llm_types_but_explicit_type_still_works(client, register_and_login, bank, db_session, monkeypatch,
                                                                           mode, used):
    from app.core.config import get_settings
    from app.llm.usage import record_usage

    settings = get_settings().model_copy(update={"exercise_prefer_rule_graded": mode, "llm_global_per_day": 10})
    monkeypatch.setattr("app.services.learning.get_settings", lambda: settings)
    for _ in range(used):  # auto: 8/10 = 80% > 70% hạn mức ngày đã dùng
        record_usage(db_session, purpose="chat", status="ok", model_id="m", user_id=None, language_code="en")
    headers = register_and_login()
    seen = []
    for _ in range(6):
        ex = client.get("/api/v1/exercises/next?topic=gram-en-a1-articles-003", headers=headers).json()
        seen.append(ex["exercise_type"])
        client.post(f"/api/v1/exercises/{ex['exercise_id']}/attempts", headers=headers, json={"answer": {"text": "an"}})
    assert "translate_vi_en" not in seen and set(seen) <= {"mcq", "cloze"}
    explicit = client.get("/api/v1/exercises/next?type=translate_vi_en", headers=headers).json()
    assert explicit["exercise_type"] == "translate_vi_en"  # người học chủ động chọn dạng → vẫn được


# ---------- Tuần 7A: thông tin kết quả cho giao diện ----------


def test_submit_result_has_stars_review_box_and_public_prompt_only(client, register_and_login, bank, db_session):
    headers = register_and_login()
    wrong = submit(client, headers, bank["mcq"], "a").json()
    assert wrong["stars_earned"] == 0 and wrong["review"]["box_before"] is None and wrong["review"]["box"] == 1
    assert wrong["exercise_type"] == "mcq" and wrong["prompt"]["question"] == "I have ___ apple."
    item = db_session.scalar(select(ReviewItem).where(ReviewItem.exercise_id == bank["mcq"].exercise_id))
    from datetime import datetime, timedelta, timezone
    item.due_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.flush()
    again = submit(client, headers, bank["mcq"], "an").json()
    assert again["is_correct"] and again["stars_earned"] == 0  # không phải lần đầu → không có sao
    assert (again["review"]["box_before"], again["review"]["box"]) == (1, 2)
    first_ok = submit(client, headers, bank["cloze"], "an").json()
    assert first_ok["stars_earned"] == 1 and first_ok["review"] is None
    hist = client.get("/api/v1/exercises/history", headers=headers).json()
    assert all("answer_key" not in h and h["prompt"] for h in hist)


def test_pending_result_has_no_stars_review_or_solution(client, register_and_login, bank):
    use_llm(client, FakeLLM(default=Fail(LLMTimeoutError())))
    headers = register_and_login()
    r = submit(client, headers, bank["translate"], "I has apple")
    attempt_id = r.json()["error"]["details"][0]["attempt_id"]
    hist = next(h for h in client.get("/api/v1/exercises/history", headers=headers).json() if h["attempt_id"] == attempt_id)
    assert hist["grading_status"] == "pending" and hist["solution"] is None and hist["stars_earned"] is None
