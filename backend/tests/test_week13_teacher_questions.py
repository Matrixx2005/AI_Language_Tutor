"""Tuần 13 – Lượt 3: ép "đúng 1 câu hỏi cuối lượt" + chống lặp câu hỏi bằng code. DB test + FakeLLM (0 LLM thật).
Sau đăng ký, KHÔNG thuộc thí nghiệm.
"""
import json
import re
import uuid

import pytest
from sqlalchemy import func, select

from app.api.deps import get_llm
from app.core.config import get_settings
from app.core.limits import AppLimits
from app.llm.errors import LLMQuotaExhaustedError
from app.llm.fake import Fail, FakeLLM, Reply
from app.llm.service import LLMService
from app.models import ErrorEvent, LearnerProfile, LlmUsage, TeacherSession, User
from app.teacher import logic
from app.teacher.scenarios import CLOSING_QUESTIONS, SCENARIOS, STEP_QUESTIONS

API = "/api/v1/teacher"
PERSONAL_WORDS = re.compile(r"\b(name|age|address|phone|email|e-mail|school)\b", re.I)


def jr(reply, corrections=()):
    return Reply(json.dumps({"reply": reply, "corrections": list(corrections)}))


# ---------- T1a: tách câu, đếm câu hỏi ----------

@pytest.mark.parametrize(("reply", "n"), [
    ("Good. Rice is tasty.", 0),
    ("Good! What would you like to drink?", 1),
    ("Do you want rice? Or noodles? What drink do you want?", 3),
    ("Is it far? It is near the park.", 1),  # câu hỏi ở giữa
    ("It is near the park", 0),  # câu không có dấu cuối
    ('Great! You can say: "Can I have rice, please?" What would you like to drink?', 1),  # tiền tố + ngoặc kép
    ('Go straight. "Where is the bus stop?" is a good question. How far is it?', 1),  # ? trong ngoặc kép
    ('Try: "How far is it?"', 0),
    ('Nice! “Is it spicy?” What else?', 1),  # ngoặc kép cong
    ("Bạn có thể nói: Where is the park? Where do you want to go?", 1),
    ("Mr. Lee is here. Is it near the park?", 1),  # viết tắt không làm hỏng câu
])
def test_question_count_ignores_model_sentences(reply, n):
    assert logic.question_count(reply) == n


def test_split_sentences_keeps_punctuation_and_quotes():
    assert logic.split_sentences('Great! You can say: "Can I have rice, please?" What drink?') == [
        "Great!", 'You can say: "Can I have rice, please?"', "What drink?"]
    assert logic.split_sentences('Say "Hi!" to her. Where is she?') == ['Say "Hi!" to her.', "Where is she?"]
    assert logic.split_sentences("Sorry, can you say that again? (Bạn nói lại giúp mình nhé!)") == [
        "Sorry, can you say that again?", "(Bạn nói lại giúp mình nhé!)"]


# ---------- T1b: chuẩn hóa, lặp câu hỏi ----------

def test_normalize_question():
    assert logic.normalize_question("What would you like to DRINK?") == "what drink"
    assert logic.normalize_question("  Do   you want the rice,  please? ") == "want rice please"


def test_is_repeat_question_identical_different_and_reworded():
    asked = ["What would you like to eat today?", "Where do you want to go?"]
    assert logic.is_repeat_question("What would you like to eat today?", asked)  # giống hệt
    assert logic.is_repeat_question("what would YOU like to eat, today", asked)  # chỉ khác hoa/thường, dấu câu
    assert logic.is_repeat_question("What do you like to eat today?", asked)  # {what, eat, today} = nhau sau chuẩn hóa
    assert not logic.is_repeat_question("Is the soup hot?", asked)  # khác chủ đề
    # Ví dụ biên (ghi trung thực): chỉ so từ nên KHÔNG bắt được diễn đạt lại khác từ:
    # {what, drink} vs {which, drink, want} → câu 2 từ chỉ so khớp chính xác → không lặp.
    assert not logic.is_repeat_question("Which drink do you want?", ["What would you like to drink?"])
    assert not logic.is_repeat_question("Would you like something to drink?", ["What would you like to drink?"])


def test_is_repeat_question_threshold_is_0_7():
    # {where, park, near, bus, stop} vs {where, park, near, bus} → 4/5 = 0,8 ≥ 0,7 → lặp
    assert logic.is_repeat_question("Where is the park near the bus stop?", ["Where is the park near the bus?"])
    # {is, soup, hot, today} vs {is, soup, cold, now} → 2/6 ≈ 0,33 < 0,7 → không lặp (ngưỡng 0,3 sẽ coi là lặp)
    assert not logic.is_repeat_question("Is the soup hot today?", ["Is the soup cold now?"])
    # {how, many, minutes, walk} vs {how, many, minutes, bus} → 3/5 = 0,6 < 0,7
    assert not logic.is_repeat_question("How many minutes to walk?", ["How many minutes by bus?"])


def test_is_repeat_question_only_checks_last_six():
    asked = ["What is your favourite colour?"] + [f"Question number {w}?" for w in
                                                     ("one", "two", "three", "four", "five", "six")]
    assert not logic.is_repeat_question("What is your favourite colour?", asked)


# ---------- T1c: enforce ----------

ASKED = ["What would you like to eat today?"]


def test_enforce_ok():
    r = logic.enforce_single_final_question("Rice is a good choice. What would you like to drink?", ASKED, max_words=40)
    assert r.action == logic.ACTION_OK and r.reply.endswith("drink?")


def test_enforce_trimmed_keeps_last_question_and_model_sentence():
    reply = 'Nice! Do you want rice? You can say: "I want rice." What would you like to drink?'
    r = logic.enforce_single_final_question(reply, ASKED, max_words=40)
    assert r.action == logic.ACTION_TRIMMED
    assert r.reply == 'Nice! You can say: "I want rice." What would you like to drink?'
    assert logic.question_count(r.reply) == 1 and r.questions_before == 2 and r.questions_after == 1


@pytest.mark.parametrize(("reply", "reason"), [
    ("It is about ten minutes on foot.", "no_question"),
    ("Good. What would you like to eat today?", "repeat"),
    ("Do you want water? Water is good here.", "question_not_last"),
])
def test_enforce_needs_regen(reply, reason):
    r = logic.enforce_single_final_question(reply, ASKED, max_words=40)
    assert (r.action, r.reason) == (logic.ACTION_NEEDS_REGEN, reason)


def test_enforce_trailing_vietnamese_note_is_allowed():
    r = logic.enforce_single_final_question("Sorry, can you say that again? (Bạn nói lại giúp mình nhé!)", ASKED)
    assert r.action == logic.ACTION_OK


@pytest.mark.parametrize("max_words", [40, 25])
def test_enforce_trimmed_respects_max_words_by_dropping_commentary_first(max_words):
    commentary = " ".join(["Wow, that sounds really very nice and tasty today."] * 6)  # 54 từ nhận xét
    reply = f"{commentary} Do you want rice? Which drink is good for you here?"
    r = logic.enforce_single_final_question(reply, ASKED, max_words=max_words)
    assert r.action == logic.ACTION_TRIMMED
    assert len(r.reply.split()) <= max_words
    assert r.reply.endswith("Which drink is good for you here?")  # câu hỏi không bao giờ bị cắt
    assert logic.question_count(r.reply) == 1


def test_enforce_question_alone_too_long_needs_regen():
    long_q = "Which " + " ".join(["big"] * 30) + " bowl do you want?"
    r = logic.enforce_single_final_question(f"Do you want rice? {long_q}", ASKED, max_words=25)
    assert (r.action, r.reason) == (logic.ACTION_NEEDS_REGEN, "too_long")


# ---------- T1d: câu hỏi soạn sẵn ----------

def test_fallback_question_picks_step_then_next_unasked_then_closing():
    adult = STEP_QUESTIONS["ordering_food"][0]
    assert logic.fallback_question("ordering_food", 1, [adult[0]]) == adult[1]
    assert logic.fallback_question("ordering_food", 1, [adult[0], adult[1]]) == adult[2]  # bước 1 đã hỏi → bước 2
    assert logic.fallback_question("ordering_food", 99, []) == CLOSING_QUESTIONS[0]  # hết bước
    assert logic.fallback_question("ordering_food", 99, [CLOSING_QUESTIONS[0]]) == CLOSING_QUESTIONS[1]
    child = STEP_QUESTIONS["ordering_food"][1]
    assert logic.fallback_question("ordering_food", 1, [], "child") == child[1]
    assert logic.fallback_question("unknown_scenario", 0, []) == STEP_QUESTIONS["free_talk"][0][0]


def test_fallback_question_never_reuses_an_asked_question():
    for s in SCENARIOS:
        for age, steps in (("adult", STEP_QUESTIONS[s.scenario_id][0]), ("child", STEP_QUESTIONS[s.scenario_id][1])):
            for k in range(len(steps) + 2):
                asked = list(steps[:k])[-logic.ASKED_QUESTIONS_KEEP:]
                q = logic.fallback_question(s.scenario_id, 0, asked, age)
                assert not logic.is_repeat_question(q, asked), (s.scenario_id, age, k, q)


def test_all_canned_questions_are_single_safe_questions():
    every = [q for adult, child in STEP_QUESTIONS.values() for q in (*adult, *child)] + list(CLOSING_QUESTIONS)
    for q in every:
        assert logic.question_count(q) == 1 and q.endswith("?"), q
        assert not PERSONAL_WORDS.search(q), q
        assert len(q.split()) <= 12, q
    for s in SCENARIOS:
        assert s.scenario_id in STEP_QUESTIONS


def test_fallback_reply_keeps_short_commentary_and_one_question():
    out = logic.fallback_reply("Good! Ten minutes on foot. Do you want rice?", "Would you like a dessert?", 40)
    assert out == "Good! Ten minutes on foot. Would you like a dessert?"
    long = " ".join(["Very nice."] * 20)
    out = logic.fallback_reply(long, "Would you like a dessert?", 25)
    assert len(out.split()) <= 25 and logic.question_count(out) == 1 and out.endswith("dessert?")


def test_asked_questions_excludes_model_sentences():
    texts = ['Hello! You can say: "Where is the park?" Where do you want to go?']
    assert logic.asked_questions(texts) == ["Where do you want to go?"]


def test_stuck_turn_may_repeat_only_the_last_question():
    asked = ["What would you like to eat today?", "What would you like to drink?"]
    assert logic.asked_for_check(asked, "(no answer)") == asked[:1]
    assert logic.asked_for_check(asked, "Mình không biết nói gì") == asked[:1]
    assert logic.asked_for_check(asked, "I want tea") == asked


# ---------- T1e: luồng dịch vụ qua HTTP (FakeLLM) ----------

@pytest.fixture
def fake(client):
    provider = FakeLLM(default=jr("OK."), consumes_quota=True)  # coi như nhà cung cấp thật → có ghi llm_usage
    service = LLMService(provider, model="fake-model", max_retries=0, sleep=lambda _: None)
    client.app.dependency_overrides[get_llm] = lambda: service
    return provider


@pytest.fixture
def teacher_on(client, monkeypatch):
    def _apply(**overrides):
        settings = get_settings().model_copy(update={"teacher_enabled": True, "teacher_per_minute": 0, **overrides})
        client.app.state.limits = AppLimits(settings)
        monkeypatch.setattr("app.services.teacher.get_settings", lambda: settings)
        return settings

    return _apply


def _start(client, db, register_and_login, teacher_on, email, age="adult", scenario="ordering_food"):
    teacher_on()
    h = register_and_login(email)
    user = db.scalar(select(User).where(User.email == email))
    db.get(LearnerProfile, user.user_id).age_group = age
    db.commit()
    r = client.post(f"{API}/sessions", headers=h, json={"scenario_id": scenario})
    assert r.status_code == 201, r.text
    return h, r.json()["session_id"], user.user_id


def _turn(client, h, sid, content="I want rice."):
    r = client.post(f"{API}/sessions/{sid}/turn", headers=h, json={"content": content})
    assert r.status_code == 200, r.text
    return r.json()


def _usage(db, user_id):
    db.expire_all()
    return list(db.scalars(select(LlmUsage.purpose).where(LlmUsage.user_id == user_id).order_by(LlmUsage.ts)))


def test_normal_turn_one_call(client, db_session, register_and_login, fake, teacher_on):
    h, sid, uid = _start(client, db_session, register_and_login, teacher_on, "q-normal@example.com")
    fake.queue(jr("Rice is good. What would you like to drink?"))
    body = _turn(client, h, sid)
    assert len(fake.calls) == 1 and body["question_check"] == "ok"
    assert _usage(db_session, uid) == ["chat"]


def test_no_question_regenerates_once_then_ok(client, db_session, register_and_login, fake, teacher_on):
    h, sid, uid = _start(client, db_session, register_and_login, teacher_on, "q-regen@example.com")
    fake.queue(jr("Rice is good."), jr("Rice is good. What would you like to drink?"))
    body = _turn(client, h, sid)
    assert len(fake.calls) == 2 and body["question_check"] == "regen"
    assert body["reply"] == "Rice is good. What would you like to drink?"
    assert "Your last reply had no question" in fake.calls[1].request.system_prompt
    assert _usage(db_session, uid) == ["chat", "rewrite"]  # lần sinh lại được ghi llm_usage riêng
    assert body["turn_count"] == 1  # chỉ tăng 1


def test_regen_still_bad_uses_fallback_exactly_two_calls(client, db_session, register_and_login, fake, teacher_on):
    h, sid, uid = _start(client, db_session, register_and_login, teacher_on, "q-fallback@example.com")
    opening = STEP_QUESTIONS["ordering_food"][0][0]
    fake.queue(jr("Noodles are nice."), jr(f"Yummy. {opening}"))  # lần 2 hỏi lặp câu mở đầu
    body = _turn(client, h, sid)
    assert len(fake.calls) == 2  # không có lời gọi thứ 3
    assert body["question_check"] == "fallback"
    assert body["reply"] == "Yummy. " + STEP_QUESTIONS["ordering_food"][0][1]
    assert logic.question_count(body["reply"]) == 1 and not PERSONAL_WORDS.search(body["reply"])
    assert body["turn_count"] == 1
    assert _usage(db_session, uid) == ["chat", "rewrite"]


def test_two_questions_trimmed_one_call(client, db_session, register_and_login, fake, teacher_on):
    h, sid, _ = _start(client, db_session, register_and_login, teacher_on, "q-trim@example.com")
    fake.queue(jr("Nice! Do you want soup? What would you like to drink?"))
    body = _turn(client, h, sid)
    assert len(fake.calls) == 1 and body["question_check"] == "trimmed"
    assert body["reply"] == "Nice! What would you like to drink?"


def test_quota_error_on_regen_falls_back_without_error(client, db_session, register_and_login, fake, teacher_on):
    h, sid, uid = _start(client, db_session, register_and_login, teacher_on, "q-quota@example.com")
    fake.queue(jr("Good choice."), Fail(LLMQuotaExhaustedError("rpd")))
    r = client.post(f"{API}/sessions/{sid}/turn", headers=h, json={"content": "I want rice."})
    assert r.status_code == 200, r.text
    body = r.json()
    assert len(fake.calls) == 2 and body["question_check"] == "fallback"
    assert body["reply"].startswith("Good choice. ") and logic.question_count(body["reply"]) == 1
    db_session.expire_all()
    assert list(db_session.scalars(select(LlmUsage.status).where(LlmUsage.user_id == uid).order_by(LlmUsage.ts))) == ["ok", "error"]


def test_regen_corrections_not_duplicated(client, db_session, register_and_login, fake, teacher_on):
    h, sid, uid = _start(client, db_session, register_and_login, teacher_on, "q-corr@example.com")
    fix = {"wrong": "a noodles", "right": "noodles", "code": "article", "explain_vi": "Danh từ số nhiều không dùng a."}
    fake.queue(jr("Noodles are nice.", [fix]), jr("Noodles are nice. What would you like to drink?", [fix]))
    body = _turn(client, h, sid, "I want a noodles")
    assert len(fake.calls) == 2 and body["corrections"] == [fix]  # lấy từ lời gọi sau cùng, không cộng dồn
    n = db_session.scalar(select(func.count()).select_from(ErrorEvent).where(ErrorEvent.user_id == uid))
    assert n == 1
    assert db_session.get(TeacherSession, uuid.UUID(sid)).error_events_added == 1


def test_regen_uses_corrections_of_last_call_only(client, db_session, register_and_login, fake, teacher_on):
    h, sid, uid = _start(client, db_session, register_and_login, teacher_on, "q-corr2@example.com")
    fix = {"wrong": "a noodles", "right": "noodles", "code": "article", "explain_vi": "Danh từ số nhiều không dùng a."}
    fake.queue(jr("Noodles are nice.", [fix]), jr("Noodles are nice. What would you like to drink?", []))
    body = _turn(client, h, sid, "I want a noodles")
    assert body["corrections"] == []
    assert db_session.scalar(select(func.count()).select_from(ErrorEvent).where(ErrorEvent.user_id == uid)) == 0


def test_child_fallback_respects_25_words(client, db_session, register_and_login, fake, teacher_on):
    h, sid, _ = _start(client, db_session, register_and_login, teacher_on, "q-child@example.com", age="child")
    chatter = " ".join(["You are so kind and very good."] * 6)  # 42 từ, không có câu hỏi
    fake.queue(jr(chatter), jr(chatter))
    body = _turn(client, h, sid)
    assert len(fake.calls) == 2 and body["question_check"] == "fallback"
    assert len(body["reply"].split()) <= 25
    assert body["reply"].endswith(STEP_QUESTIONS["ordering_food"][1][1])
    assert not PERSONAL_WORDS.search(body["reply"])


def test_stuck_turn_may_ask_last_question_again(client, db_session, register_and_login, fake, teacher_on):
    h, sid, _ = _start(client, db_session, register_and_login, teacher_on, "q-stuck@example.com")
    opening = STEP_QUESTIONS["ordering_food"][0][0]
    fake.queue(jr(f"Gợi ý: \"I want rice.\" {opening}"))
    body = _turn(client, h, sid, "")
    assert len(fake.calls) == 1 and body["question_check"] == "ok"


def test_flag_off_no_route(client, register_and_login, fake, monkeypatch):
    off = get_settings().model_copy(update={"teacher_enabled": False})
    monkeypatch.setattr("app.services.teacher.get_settings", lambda: off)
    h = register_and_login("q-off@example.com")
    r = client.get(f"{API}/scenarios", headers=h)
    assert r.status_code == 404 and r.json()["error"]["code"] == "teacher_disabled"
    assert fake.calls == []


# ---------- Bước 1 (sau Lượt 3): giải thích không dấu + script kiểm Gemini ----------

@pytest.mark.parametrize(("text", "usable"), [
    ("Sau How many, danh từ đếm được ở số nhiều nhé.", True),
    ("Dùng an trước apple.", True),
    ("Đ", True),
    ("Tu near khong di kem voi gioi tu of nhe.", False),
    ("Them tu does vao cau hoi.", False),
    ("", False),
    ("   ", False),
])
def test_usable_explain_vi_requires_diacritics(text, usable):
    assert logic.usable_explain_vi(text) == (text.strip() if usable else "")


def test_unaccented_explain_replaced_by_canned_hint(client, db_session, register_and_login, fake, teacher_on, monkeypatch):
    from app.learning.error_hints import get_error_hint

    monkeypatch.setattr("app.services.teacher.get_visible_error_hint", get_error_hint)  # coi như gợi ý đã duyệt
    h, sid, _ = _start(client, db_session, register_and_login, teacher_on, "q-unaccent@example.com",
                       scenario="asking_directions")
    bad = {"wrong": "near of the park", "right": "near the park", "code": "preposition",
           "explain_vi": "Tu near khong di kem voi gioi tu of nhe."}
    good = {"wrong": "How many minute", "right": "How many minutes", "code": "plural_countable",
            "explain_vi": "Sau How many, danh từ đếm được phải ở dạng số nhiều nhé."}
    fake.queue(jr("Yes, it is near the park. How far is it on foot?", [bad, good]))
    body = _turn(client, h, sid, "Is it near of the park? How many minute?")
    explains = {c["code"]: c["explain_vi"] for c in body["corrections"]}
    assert explains["preposition"] == get_error_hint("preposition").hint_l2_vi  # không dấu → gợi ý soạn sẵn
    assert explains["plural_countable"] == good["explain_vi"]  # có dấu → giữ nguyên lời giải thích của LLM


def _script():
    import importlib
    import sys as _sys

    from app.core.config import PROJECT_ROOT

    _sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
    return importlib.import_module("check_teacher_gemini")


def test_check_script_refuses_main_db_and_large_budget(capsys, monkeypatch):
    import app.llm as llm_pkg

    mod = _script()
    monkeypatch.setattr(llm_pkg, "build_llm_service", lambda *a, **k: (_ for _ in ()).throw(AssertionError("real LLM forbidden")))
    monkeypatch.setattr(mod, "build_real_llm", lambda *a, **k: (_ for _ in ()).throw(AssertionError("real LLM forbidden")))
    assert mod.main(["--db", "ai_language_tutor", "--dry-run"]) == 2
    assert mod.main(["--db", "copy", "--dry-run"]) == 2  # G1: DB chưa khai báo trong ALLOWED_COPY_DBS cũng bị chặn
    assert mod.main(["--db", "ai_language_tutor_mig_copy", "--budget", "9", "--dry-run"]) == 2
    assert mod.main(["--db", "ai_language_tutor_mig_copy", "--budget", "0", "--dry-run"]) == 2
    assert mod.main(["--db", "ai_language_tutor_mig_copy", "--pause", "5", "--dry-run"]) == 2
    assert mod.main(["--db", "ai_language_tutor_mig_copy", "--dry-run"]) == 0
    assert "8 lượt, trần 8 lời gọi thật" in capsys.readouterr().out


def test_check_script_budget_blocks_extra_calls():
    mod = _script()

    class Inner:
        model = "m"

        def __init__(self):
            self.calls = 0

        def generate(self, request):
            self.calls += 1
            return "ok"

    inner = Inner()
    llm = mod.BudgetLLM(inner, 2)
    assert llm.generate(None) == "ok" and llm.generate(None) == "ok"
    with pytest.raises(LLMQuotaExhaustedError):
        llm.generate(None)
    assert inner.calls == 2 and llm.used == 2 and llm.model == "m"


# ---------- Lượt 7: trả lời câu hỏi của người học ----------

# Nguyên văn lần chạy Gemini 2026-12-10, lượt 3: người học hỏi giá, giáo viên không trả lời.
GEMINI_UNANSWERED = 'Oh, you want to pay! You can say "How much is it?" Would you like a juice or dessert?'


@pytest.mark.parametrize(("learner", "reply", "kind"), [
    ("Can I have the bill? How much is it?", GEMINI_UNANSWERED, "price"),
    ("\"How much is it?\"", "Good question! Are you happy?", "price"),
    ("How much are two bowls of noodles", "Two bowls of noodles! Are you ready to pay?", "price"),  # số lượng không phải giá
    ("How much is it?", "It is five dollars. Do you want dessert?", ""),
    ("How much is it?", "That is 5 dollars. Do you want dessert?", ""),
    ("How much is it?", "It's $5. Do you want dessert?", ""),
    ("How much is it?", "Is it five dollars? Do you want dessert?", "price"),  # giáo viên hỏi lại, chưa trả lời
    ("What desserts do you have?", "Dessert is nice! Do you like it?", "dessert_options"),
    ("What desserts do you have?", "We have ice cream. Do you like it?", ""),
    ("What drinks do you have?", "Drinks are nice. Anything else?", "drink_options"),
    ("What do you recommend?", "Good. Anything else?", "food_options"),
    ("I want rice.", "Good. Anything else?", ""),
    ("Can I have water?", "Good. Anything else?", ""),
])
def test_unanswered_question_when_ordering(learner, reply, kind):
    assert logic.unanswered_question(learner, reply, "ordering_food") == kind


@pytest.mark.parametrize(("learner", "reply", "kind"), [
    ("Where is the library?", "The library is nice! Do you like books?", "way"),
    ("Where's the park?", "That's right! Do you like parks?", "way"),  # "right" ở đây không phải chỉ đường
    ("How can I get to the park?", "Go straight. Is that clear?", ""),
    ("How far is it?", "It is a nice walk. Is that OK?", "distance"),
    ("How far is it?", "It is ten minutes. Is that OK?", ""),
    ("Where are you from?", "I live here. Is that OK?", ""),
])
def test_unanswered_question_when_asking_directions(learner, reply, kind):
    assert logic.unanswered_question(learner, reply, "asking_directions") == kind


def test_scenarios_without_prepared_answers_are_left_alone():
    assert logic.unanswered_question("How much is it?", "Nice. Who cooks?", "family") == ""


def test_prepared_answer_sits_before_the_final_question_and_fits():
    assert logic.add_prepared_answer("Sure! Anything else?", "price", "ordering_food", 40) == "Sure! It is five dollars. Anything else?"
    out = logic.add_prepared_answer("Very nice. " * 12 + "Anything else?", "price", "ordering_food", 25)
    assert len(out.split()) <= 25 and out.endswith("It is five dollars. Anything else?")


def test_prepared_answers_are_recognised_as_answers():
    from app.teacher.scenarios import PREPARED_ANSWERS
    asks = {"price": "How much is it?", "distance": "How far is it?", "way": "Where is the park?", "dessert_options": "What desserts do you have?",
            "drink_options": "What drinks do you have?", "food_options": "What do you have?"}
    for scenario, answers in PREPARED_ANSWERS.items():
        for kind, answer in answers.items():
            assert logic.unanswered_question(asks[kind], "Hi. Is that OK?", scenario) == kind
            assert logic.unanswered_question(asks[kind], f"{answer} Is that OK?", scenario) == "", (scenario, kind)
            assert logic.question_count(answer) == 0 and not PERSONAL_WORDS.search(answer)


def test_unanswered_price_is_added_without_an_extra_llm_call(client, db_session, register_and_login, fake, teacher_on):
    h, sid, uid = _start(client, db_session, register_and_login, teacher_on, "q-price@example.com")
    fake.queue(jr("Oh, you want to pay! Are you happy with your food?"))
    body = _turn(client, h, sid, "How much is it?")
    assert body["reply"] == "Oh, you want to pay! It is five dollars. Are you happy with your food?"
    assert len(fake.calls) == 1 and _usage(db_session, uid) == ["chat"]
    state = client.get(f"{API}/sessions/{sid}", headers=h).json()
    assert state["turns"][-1]["content"] == body["reply"]  # câu đã lưu trùng câu đã trả


def test_answered_price_is_left_untouched(client, db_session, register_and_login, fake, teacher_on):
    h, sid, _ = _start(client, db_session, register_and_login, teacher_on, "q-price2@example.com")
    fake.queue(jr("It is eight dollars. Are you happy with your food?"))
    assert _turn(client, h, sid, "How much is it?")["reply"] == "It is eight dollars. Are you happy with your food?"


def test_fallback_turn_also_answers(client, db_session, register_and_login, fake, teacher_on):
    h, sid, _ = _start(client, db_session, register_and_login, teacher_on, "q-price3@example.com")
    fake.queue(jr("Nice."), jr("Nice."))
    body = _turn(client, h, sid, "How much is it?")
    assert body["question_check"] == "fallback" and len(fake.calls) == 2
    assert body["reply"].startswith("Nice. It is five dollars. ") and logic.question_count(body["reply"]) == 1


@pytest.mark.parametrize("age", ["adult", "child"])
def test_prompt_tells_teacher_to_answer_questions(client, db_session, register_and_login, fake, teacher_on, age):
    h, sid, _ = _start(client, db_session, register_and_login, teacher_on, f"q-ans-{age}@example.com", age=age)
    fake.queue(jr("It is five dollars. Are you happy?"))
    _turn(client, h, sid, "How much is it?")
    assert "ANSWER it first" in fake.calls[0].request.system_prompt
