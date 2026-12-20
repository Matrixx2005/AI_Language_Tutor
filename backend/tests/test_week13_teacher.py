"""Tuần 13 (B5): giáo viên ảo bản chữ — DB test + FakeLLM (không gọi LLM thật). Sau đăng ký, KHÔNG thuộc thí nghiệm."""
import json
import sys
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.api.deps import get_llm
from app.core import limits as limits_module
from app.core.config import PROJECT_ROOT, get_settings
from app.core.languages import get_language_config
from app.core.limits import AppLimits
from app.llm.fake import FakeLLM, Reply
from app.llm.service import LLMService
from app.models import ErrorEvent, LearnerProfile, TeacherSession, TeacherTurn, User
from app.teacher import logic
from app.teacher.scenarios import SCENARIOS

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
CODES = get_language_config("en").error_type_ids
API = "/api/v1/teacher"


def jr(reply, corrections=()):
    return Reply(json.dumps({"reply": reply, "corrections": list(corrections)}))


@pytest.fixture
def fake(client):
    provider = FakeLLM(default=jr("Great! What do you like to eat?"))
    service = LLMService(provider, model="fake-model", max_retries=0, sleep=lambda _: None)
    client.app.dependency_overrides[get_llm] = lambda: service
    return provider


@pytest.fixture
def teacher_on(client, monkeypatch):
    def _apply(**overrides):
        settings = get_settings().model_copy(update={"teacher_enabled": True, **overrides})
        client.app.state.limits = AppLimits(settings)
        monkeypatch.setattr("app.services.teacher.get_settings", lambda: settings)
        return settings

    return _apply


def user_of(db, email):
    return db.scalar(select(User).where(User.email == email))


def set_age(db, email, age):
    db.get(LearnerProfile, user_of(db, email).user_id).age_group = age
    db.flush()


def new_session(client, headers, scenario="ordering_food"):
    r = client.post(f"{API}/sessions", headers=headers, json={"scenario_id": scenario})
    assert r.status_code == 201, r.text
    return r.json()


# 12 câu hỏi khác hẳn nhau (Jaccard < 0,7) để lượt bình thường không bị coi là hỏi lặp.
UNIQUE_QUESTIONS = ["Do you want rice?", "Which drink is good?", "Is the soup hot?", "How many people are here?",
                    "Can you see the menu?", "Is the chicken spicy?", "Who cooks at home?", "Where is the bus stop?",
                    "When is lunch?", "Why is milk nice?", "Which fruit is sweet?", "How big is the bowl?"]


def turn(client, headers, sid, content="I want rice."):
    return client.post(f"{API}/sessions/{sid}/turn", headers=headers, json={"content": content})


# ---------- cờ tắt ----------

def _flags_off(monkeypatch, **flags):
    """Tắt cờ tường minh cho test hành vi "cờ tắt" (từ 2026-12-13 mặc định bật)."""
    off = get_settings().model_copy(update=flags)
    for mod in ("app.services.teacher", "app.services.reports", "app.api.routes.system"):
        monkeypatch.setattr(f"{mod}.get_settings", lambda: off)


def test_flag_off_feature_not_open(client, register_and_login, fake, monkeypatch):
    _flags_off(monkeypatch, teacher_enabled=False, teacher_free_topic=False)
    h = register_and_login("t-off@example.com")
    for method, path, body in (("get", f"{API}/scenarios", None), ("post", f"{API}/sessions", {"scenario_id": "family"})):
        r = getattr(client, method)(path, headers=h, **({"json": body} if body else {}))
        assert r.status_code == 404 and r.json()["error"]["code"] == "teacher_disabled"
    assert client.get("/api/v1/system/status").json()["features"]["teacher"] is False
    assert fake.calls == []


def test_eval_settings_disable_teacher(client, register_and_login, fake, monkeypatch):
    import eval_freeze

    on = get_settings().model_copy(update={"teacher_enabled": True, "teacher_free_topic": True})
    monkeypatch.setattr("app.core.config.get_settings", lambda: on)
    ev = eval_freeze.eval_settings()
    assert ev.teacher_enabled is False and ev.teacher_free_topic is False
    monkeypatch.setattr("app.services.teacher.get_settings", lambda: ev)
    h = register_and_login("t-eval@example.com")
    assert client.get(f"{API}/scenarios", headers=h).json()["error"]["code"] == "teacher_disabled"


# ---------- vòng đời ----------

def test_session_lifecycle(client, db_session, register_and_login, fake, teacher_on):
    teacher_on()
    h = register_and_login("t-life@example.com", age_group="child")
    sc = client.get(f"{API}/scenarios", headers=h).json()
    assert [s["scenario_id"] for s in sc["scenarios"]] == [s.scenario_id for s in SCENARIOS]
    assert len(sc["scenarios"]) == 5 and sc["max_turns"] == 8  # đăng ký tường minh age_group=child
    set_age(db_session, "t-life@example.com", "adult")
    s = new_session(client, h)
    assert s["status"] == "open" and s["turn_count"] == 0 and s["max_turns"] == 12
    assert 1 <= len(s["goals"]) <= 3
    assert s["turns"][0]["role"] == "teacher" and s["turns"][0]["content"]  # câu mở đầu cố định, 0 LLM
    assert fake.calls == []
    fake.queue(jr("You would like rice. What drink do you want?", [{"wrong": "I want rice", "right": "I would like rice", "code": "word_choice_literal"}]))
    r = turn(client, h, s["session_id"], "I want rice please")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["turn_count"] == 1 and body["corrections"][0]["code"] == "word_choice_literal" and body["structured"] is True
    assert len(fake.calls) == 1
    turn(client, h, s["session_id"], "Water please")
    end = client.post(f"{API}/sessions/{s['session_id']}/end", headers=h).json()
    summary = end["summary"]
    assert end["status"] == "ended" and summary["turns"] == 2
    assert summary["top_errors"][0]["code"] == "word_choice_literal" and summary["top_errors"][0]["label"] == "gợi ý"
    assert summary["top_errors"][0]["practice"]["path"] == "/api/v1/practice/sets"
    goal_words = {w for g in summary["goals"] for w in g["used_words"]}
    assert {"please", "water", "rice"} & goal_words
    events = db_session.scalars(select(ErrorEvent).where(ErrorEvent.user_id == user_of(db_session, "t-life@example.com").user_id)).all()
    assert [e.source for e in events] == ["teacher"]
    r = turn(client, h, s["session_id"])
    assert r.status_code == 409 and r.json()["error"]["code"] == "teacher_session_closed"
    # luyện 5 câu từ gợi ý: endpoint đã có chạy được với body đã gợi ý
    p = client.post("/api/v1/practice/sets", headers=h, json=summary["top_errors"][0]["practice"]["body"])
    assert p.status_code == 201, p.text


def test_summary_deterministic(client, db_session, register_and_login, fake, teacher_on):
    teacher_on()
    h = register_and_login("t-det@example.com")
    s = new_session(client, h, "family")
    fake.queue(jr("She has a cat. Who else?", [{"wrong": "She have", "right": "She has", "code": "subject_verb_agreement"}]))
    turn(client, h, s["session_id"], "She have a cat")
    a = client.post(f"{API}/sessions/{s['session_id']}/end", headers=h).json()["summary"]
    b = client.post(f"{API}/sessions/{s['session_id']}/end", headers=h).json()["summary"]
    assert a == b
    args = dict(turn_count=3, max_turn=12, user_texts=["I have a mother", "my sister is nice"],
                corrections=[{"wrong": "x", "right": "y", "code": "article"}, {"wrong": "p", "right": "q", "code": "tense_form"},
                             {"wrong": "m", "right": "n", "code": "tense_form"}],
                goals=[{"kind": "vocab", "label_vi": "L", "words": ["mother", "father", "sister"]}], status="ended")
    s1, s2 = logic.build_summary(**args), logic.build_summary(**args)
    assert s1 == s2 and [e["code"] for e in s1["top_errors"]] == ["tense_form", "article"]
    assert s1["goals"][0]["used_words"] == ["mother", "sister"] and s1["goals"][0]["achieved"] is True
    assert logic.build_summary(**{**args, "user_texts": ["grandmother"]})["goals"][0]["used_words"] == []  # khớp nguyên từ


# ---------- giới hạn ----------

@pytest.mark.parametrize(("age", "limit"), [("adult", 12), ("teen", 12), ("child", 8)])
def test_turn_limit_per_session(client, db_session, register_and_login, fake, teacher_on, age, limit):
    teacher_on(teacher_per_minute=0)
    email = f"t-turns-{age}@example.com"
    h = register_and_login(email)
    set_age(db_session, email, age)
    s = new_session(client, h)
    for i in range(limit):
        fake.queue(jr(f"Nice. {UNIQUE_QUESTIONS[i]}"))  # câu hỏi mới mỗi lượt → không cần sinh lại
        r = turn(client, h, s["session_id"], f"Answer {i}")
        assert r.status_code == 200, r.text
    assert r.json()["locked"] is True and r.json()["turn_count"] == limit
    r = turn(client, h, s["session_id"], "one more")
    assert r.status_code == 409 and r.json()["error"]["code"] == "teacher_turn_limit"
    assert len(fake.calls) == limit


@pytest.mark.parametrize(("age", "cap"), [("adult", 5), ("child", 3)])
def test_sessions_per_day(client, db_session, register_and_login, fake, teacher_on, age, cap):
    teacher_on(teacher_per_minute=0)
    email = f"t-day-{age}@example.com"
    h = register_and_login(email)
    set_age(db_session, email, age)
    for _ in range(cap):
        new_session(client, h)
    r = client.post(f"{API}/sessions", headers=h, json={"scenario_id": "family"})
    assert r.status_code == 429 and r.json()["error"]["code"] == "teacher_daily_limit"


def test_message_length_and_rate_limit(client, db_session, register_and_login, fake, teacher_on):
    teacher_on(teacher_per_minute=3)
    h = register_and_login("t-len@example.com")
    s = new_session(client, h)  # 1
    r = turn(client, h, s["session_id"], "x" * (logic.MAX_MESSAGE_CHARS + 1))
    assert r.status_code == 422 and r.json()["error"]["code"] == "message_too_long"
    turn(client, h, s["session_id"], "hi")  # 2
    turn(client, h, s["session_id"], "hi")  # 3
    r = turn(client, h, s["session_id"], "hi")
    assert r.status_code == 429 and r.json()["error"]["code"] == "teacher_rate_limited"


def test_error_events_capped_at_three_per_session(client, db_session, register_and_login, fake, teacher_on):
    teacher_on()
    email = "t-cap@example.com"
    h = register_and_login(email)
    s = new_session(client, h)
    for i in range(5):
        fake.queue(jr(f"I like it too. {UNIQUE_QUESTIONS[i]}", [{"wrong": "I likes", "right": "I like", "code": "subject_verb_agreement"}]))
        assert turn(client, h, s["session_id"], "I likes it").json()["corrections"]
    n = db_session.scalar(select(func.count()).select_from(ErrorEvent).where(ErrorEvent.user_id == user_of(db_session, email).user_id))
    assert n == 3
    assert db_session.get(TeacherSession, __import__("uuid").UUID(s["session_id"])).error_events_added == 3


# ---------- đầu ra LLM: JSON hỏng / mã lạ ----------

BROKEN = [
    Reply('{"reply": "Nice! What do you', truncated=True),
    Reply('{"reply": "Good job. What next?", "corrections": [{"wrong": "I go', truncated=True),
    Reply('{"reply": "Good job. What next?", "corrections": [{"wrong": "I go"'),
    Reply('[{"reply": "x"}]'),
    Reply('{"answer": "hi", "extra": 1}'),
    Reply('Sure! {"reply": "hidden"}'),
    Reply('```json\n{"reply": "Fenced reply. Which one?", "corrections": []}\n```'),
    Reply("**Great!** What is your favorite food?"),
]


def test_broken_json_never_reaches_screen(client, register_and_login, fake, teacher_on):
    teacher_on(teacher_per_minute=0)
    h = register_and_login("t-json@example.com")
    s = new_session(client, h)
    for step in BROKEN[:7]:
        fake.queue(step)
        before = len(fake.calls)
        body = turn(client, h, s["session_id"], "hello").json()
        # Lượt 3: tối đa 2 lời gọi (1 chính + tối đa 1 sinh lại khi câu dự phòng không có câu hỏi mới), không bao giờ 3.
        assert before + 1 <= len(fake.calls) <= before + 2
        reply = body["reply"]
        assert logic.question_count(reply) == 1, reply
        for bad in ("{", "}", "[", '"reply"', '"corrections"', '"wrong"', "```", "**"):
            assert bad not in reply, (step.text, reply)
        assert reply
    state = client.get(f"{API}/sessions/{s['session_id']}", headers=h).json()
    assert all("{" not in t["content"] for t in state["turns"])


@pytest.mark.parametrize("step", BROKEN)
def test_parser_strict_units(step):
    out = logic.parse_teacher_output(step.text, CODES, truncated=step.truncated)
    assert "{" not in out.reply and '"reply"' not in out.reply and "**" not in out.reply and out.reply
    assert out.corrections == ()


def test_parser_salvages_complete_reply_and_drops_unknown_codes():
    out = logic.parse_teacher_output('{"reply": "Good job. What next?", "corrections": [{"wrong": "I go', CODES)
    assert out.reply == "Good job. What next?" and not out.structured
    good = json.dumps({"reply": "Ok. Why?", "corrections": [
        {"wrong": "a", "right": "b", "code": "made_up_code"}, {"wrong": "he go", "right": "he goes", "code": "subject_verb_agreement"},
        {"wrong": "same", "right": "same", "code": "article"}, {"wrong": "x", "right": "y", "code": "article", "extra": 1}]})
    out = logic.parse_teacher_output(good, CODES)
    assert [c.code for c in out.corrections] == ["subject_verb_agreement"] and out.dropped == 3


def test_unknown_error_code_dropped_end_to_end(client, db_session, register_and_login, fake, teacher_on):
    teacher_on()
    email = "t-code@example.com"
    h = register_and_login(email)
    s = new_session(client, h)
    fake.queue(jr("OK! What else?", [{"wrong": "I goed", "right": "I went", "code": "past_tense_madeup"}]))
    body = turn(client, h, s["session_id"], "I goed home").json()
    assert body["corrections"] == []
    assert db_session.scalar(select(func.count()).select_from(ErrorEvent).where(ErrorEvent.user_id == user_of(db_session, email).user_id)) == 0


# ---------- an toàn ----------

def test_pii_redacted_before_llm_and_storage(client, db_session, register_and_login, fake, teacher_on):
    teacher_on()
    h = register_and_login("t-pii@example.com")
    s = new_session(client, h)
    body = turn(client, h, s["session_id"], "my email is be.an@example.com and phone 0912345678").json()
    assert body["pii_redacted"] is True
    sent = fake.calls[-1].request.messages[-1].content
    assert "be.an@example.com" not in sent and "0912345678" not in sent
    stored = db_session.scalars(select(TeacherTurn.content).where(TeacherTurn.role == "user")).all()
    assert all("be.an@example.com" not in c and "0912345678" not in c for c in stored)


def test_other_users_session_blocked(client, register_and_login, fake, teacher_on):
    teacher_on()
    alice = register_and_login("t-alice@example.com")
    bob = register_and_login("t-bob@example.com")
    s = new_session(client, alice)
    sid = s["session_id"]
    for r in (client.get(f"{API}/sessions/{sid}", headers=bob), turn(client, bob, sid),
              client.post(f"{API}/sessions/{sid}/end", headers=bob)):
        assert r.status_code == 404 and r.json()["error"]["code"] == "teacher_session_not_found"
    assert fake.calls == []
    assert client.get(f"{API}/sessions/{sid}", headers=alice).json()["status"] == "open"


def test_csrf_required_with_cookie_session(client, fake, teacher_on):
    teacher_on()
    assert client.post("/api/v1/auth/register", json={"email": "t-csrf@example.com", "password": "mat-khau-an-toan", "age_group": "adult"}).status_code == 201
    assert client.post("/api/v1/auth/login", json={"email": "t-csrf@example.com", "password": "mat-khau-an-toan"}).status_code == 200
    assert client.cookies.get("alt_session")
    r = client.post(f"{API}/sessions", json={"scenario_id": "family"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "csrf_failed"
    r = client.post(f"{API}/sessions", json={"scenario_id": "family"}, headers={"X-CSRF-Token": client.cookies.get("alt_csrf")})
    assert r.status_code == 201, r.text


def test_silence_sends_no_answer_token(client, register_and_login, fake, teacher_on):
    teacher_on()
    h = register_and_login("t-silent@example.com")
    s = new_session(client, h)
    assert turn(client, h, s["session_id"], "   ").status_code == 200
    assert fake.calls[-1].request.messages[-1].content == logic.SILENCE_TOKEN


def test_history_keeps_only_last_six_turns(client, db_session, register_and_login, fake, teacher_on):
    teacher_on(teacher_per_minute=0)
    email = "t-hist@example.com"
    h = register_and_login(email)
    set_age(db_session, email, "adult")
    s = new_session(client, h)
    for i in range(9):
        turn(client, h, s["session_id"], f"message number {i}")
    msgs = fake.calls[-1].request.messages
    assert len(msgs) == 2 * logic.HISTORY_TURNS + 1 and msgs[0].role == "user"
    assert msgs[-1].content == "message number 8" and msgs[0].content == "message number 2"
    assert all(json.loads(m.content)["reply"] for m in msgs if m.role == "assistant")


def test_idle_session_auto_closes(client, db_session, register_and_login, fake, teacher_on, monkeypatch):
    teacher_on()
    h = register_and_login("t-idle@example.com")
    s = new_session(client, h)
    real = limits_module.utcnow
    monkeypatch.setattr(limits_module, "utcnow", lambda: real() + timedelta(minutes=31))
    r = turn(client, h, s["session_id"])
    assert r.status_code == 409 and r.json()["error"]["code"] == "teacher_session_closed"
    state = client.get(f"{API}/sessions/{s['session_id']}", headers=h).json()
    assert state["status"] == "expired" and state["summary"]["status"] == "expired" and state["locked"] is True
    s2 = new_session(client, h)  # phiên khác vẫn tạo được; expire_stale cũng đóng phiên cũ khi tạo mới
    assert s2["status"] == "open" and fake.calls == []


def test_idle_not_expired_before_30_minutes(client, register_and_login, fake, teacher_on, monkeypatch):
    teacher_on()
    h = register_and_login("t-idle2@example.com")
    s = new_session(client, h)
    real = limits_module.utcnow
    monkeypatch.setattr(limits_module, "utcnow", lambda: real() + timedelta(minutes=29))
    assert turn(client, h, s["session_id"]).status_code == 200


# ---------- chế độ tự do + mục tiêu từ thẻ ----------

def test_free_topic_flag_and_child_block(client, db_session, register_and_login, fake, teacher_on):
    teacher_on(teacher_free_topic=True)
    h = register_and_login("t-free@example.com", age_group="child")
    ids = [s["scenario_id"] for s in client.get(f"{API}/scenarios", headers=h).json()["scenarios"]]
    assert "free_talk" not in ids  # đăng ký tường minh child
    r = client.post(f"{API}/sessions", headers=h, json={"scenario_id": "free_talk"})
    assert r.status_code == 404
    set_age(db_session, "t-free@example.com", "adult")
    ids = [s["scenario_id"] for s in client.get(f"{API}/scenarios", headers=h).json()["scenarios"]]
    assert "free_talk" in ids
    teacher_on(teacher_free_topic=False)
    assert "free_talk" not in [s["scenario_id"] for s in client.get(f"{API}/scenarios", headers=h).json()["scenarios"]]


def test_goals_from_context_card_when_flag_on(client, db_session, register_and_login, fake, teacher_on):
    email = "t-goals@example.com"
    h = register_and_login(email)
    uid = user_of(db_session, email).user_id
    for _ in range(3):
        db_session.add(ErrorEvent(user_id=uid, language_code="en", error_type="preposition", source="exercise"))
    db_session.flush()
    teacher_on(personalized_context=False)
    assert all(not g["code"] for g in new_session(client, h)["goals"])
    teacher_on(personalized_context=True, teacher_per_minute=0)
    goals = new_session(client, h)["goals"]
    assert goals[0]["code"] == "preposition" and "gợi ý" in goals[0]["label_vi"] and len(goals) <= 3


def test_child_prompt_selected_and_word_limits(client, db_session, register_and_login, fake, teacher_on):
    teacher_on()
    h = register_and_login("t-child@example.com", age_group="child")  # đăng ký tường minh child
    s = new_session(client, h)
    assert "Bé Mèo" in s["turns"][0]["content"]
    turn(client, h, s["session_id"], "I like cat")
    prompt = fake.calls[-1].request.system_prompt
    assert "You are Bé Mèo" in prompt and "at most 25 words" in prompt
    set_age(db_session, "t-child@example.com", "adult")
    s = new_session(client, h)
    turn(client, h, s["session_id"], "I like cats")
    prompt = fake.calls[-1].request.system_prompt
    assert "English conversation teacher" in prompt and "at most 40 words" in prompt
    for name in ("Mickey", "Doraemon", "Pikachu", "Elsa"):
        assert name not in prompt


def test_account_delete_removes_teacher_data(client, db_session, register_and_login, fake, teacher_on):
    teacher_on()
    h = register_and_login("t-del@example.com")
    s = new_session(client, h)
    turn(client, h, s["session_id"])
    export = client.get("/api/v1/account/export", headers=h)
    if export.status_code == 200:
        assert export.json()["teacher_sessions"][0]["scenario_id"] == "ordering_food"
    r = client.post("/api/v1/account/delete", headers=h, json={"password": "mat-khau-an-toan"})
    assert r.status_code in (200, 204), r.text
    assert db_session.scalar(select(func.count()).select_from(TeacherSession)) == 0


# ---------- Tuần 13 (phản hồi dùng thử): sửa lỗi kèm giải thích, không hỏi lặp, vai cố định ----------

def test_parser_keeps_explanation_and_rejects_json_in_it():
    good = json.dumps({"reply": "Oh, an apple juice! Do you want ice?", "corrections": [
        {"wrong": "a apple", "right": "an apple", "code": "article", "explain_vi": "Dùng an trước từ bắt đầu bằng nguyên âm như apple."},
        {"wrong": "he go", "right": "he goes", "code": "subject_verb_agreement", "explain_vi": '{"x": 1}'}]})
    out = logic.parse_teacher_output(good, CODES)
    assert out.corrections[0].explain_vi.startswith("Dùng an trước")
    assert out.corrections[1].explain_vi == ""  # JSON trong giải thích bị bỏ, service bù bằng gợi ý có sẵn


def test_correction_has_explanation_with_fallback(client, register_and_login, fake, teacher_on, monkeypatch):
    from app.learning.error_hints import get_error_hint

    monkeypatch.setattr("app.services.teacher.get_visible_error_hint", get_error_hint)  # coi như gợi ý đã duyệt
    teacher_on()
    h = register_and_login("t-explain@example.com")
    s = new_session(client, h)
    fake.queue(jr("Oh, an apple juice! Do you want ice?", [
        {"wrong": "a apple", "right": "an apple", "code": "article", "explain_vi": "Dùng an trước từ bắt đầu bằng nguyên âm."}]))
    c = turn(client, h, s["session_id"], "I want a apple juice").json()["corrections"][0]
    assert c["explain_vi"] == "Dùng an trước từ bắt đầu bằng nguyên âm."
    fake.queue(jr("She likes rice. What else?", [{"wrong": "she like", "right": "she likes", "code": "subject_verb_agreement"}]))
    c = turn(client, h, s["session_id"], "she like rice").json()["corrections"][0]
    assert c["explain_vi"] == get_error_hint("subject_verb_agreement").hint_l2_vi and c["explain_vi"]
    summary = client.post(f"{API}/sessions/{s['session_id']}/end", headers=h).json()["summary"]
    assert summary["top_errors"][0]["example"]["explain_vi"]


def test_prompt_lists_asked_questions_and_fixed_roles(client, db_session, register_and_login, fake, teacher_on):
    teacher_on()
    email = "t-asked@example.com"
    h = register_and_login(email)
    set_age(db_session, email, "adult")
    s = new_session(client, h, "asking_directions")
    fake.queue(jr("The library is near the park. Go straight. How far is it from here, do you think?"))
    turn(client, h, s["session_id"], "Where is the library?")
    turn(client, h, s["session_id"], "Is it far?")
    prompt = fake.calls[-1].request.system_prompt
    assert "Where do you want to go?" in prompt  # câu hỏi mở đầu đã hỏi → không được hỏi lại
    assert "How far is it from here, do you think?" in prompt
    assert "never ask the learner for directions" in prompt and "Conversation steps" in prompt
    assert logic.asked_questions(["Hi! What is it? Ok.", "what is it?", "Nice. Where now?"]) == ["What is it?", "Where now?"]
