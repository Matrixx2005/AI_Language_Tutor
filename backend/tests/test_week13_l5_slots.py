"""Tuần 13 – Lượt 5 (H5): giáo viên bám ngữ cảnh bằng "ô thông tin" đã nói. DB test + FakeLLM (0 LLM thật).
Sau đăng ký, KHÔNG thuộc thí nghiệm.
"""
import json
import re

import pytest
from sqlalchemy import select

from app.api.deps import get_llm
from app.core.config import PROJECT_ROOT, get_settings
from app.core.limits import AppLimits
from app.llm.fake import FakeLLM, Reply
from app.llm.service import LLMService
from app.models import LearnerProfile, TeacherTurn, User
from app.teacher import logic
from app.teacher.scenarios import BY_ID, CLOSING_QUESTIONS, FREE_TOPIC_ID, SCENARIOS, SLOTS, STEP_QUESTIONS, STEP_SLOTS, guide_for, remaining_steps

API = "/api/v1/teacher"
FOOD = "ordering_food"
BLOCK = "Already told by the learner (do NOT ask about these again):"
PERSONAL = re.compile(r"\b(name|age|old|address|phone|e-?mail|password|birthday)\b", re.I)


def jr(reply, corrections=()):
    return Reply(json.dumps({"reply": reply, "corrections": list(corrections)}))


# ---------- covered_slots (hàm thuần) ----------

@pytest.mark.parametrize(("texts", "expected"), [
    (["I want a apple juice and two noodle"], {"drink": "apple juice", "food": "noodles"}),  # câu trong Lượt 4
    (["two noodles, please"], {"food": "noodles"}),
    (["two noodle"], {"food": "noodles"}),  # số ít khớp từ khai báo số nhiều
    (["Three eggs please!"], {"food": "egg"}),  # số nhiều khớp từ khai báo số ít
    (["I want water"], {"drink": "water"}),
    (["I WANT WATER."], {"drink": "water"}),
    (["I'd like orange juice"], {"drink": "orange juice"}),
    (["Yes, chicken noodles, please."], {"food": "chicken noodles"}),
    (["I want rice", "Sorry, noodles please"], {"food": "noodles"}),  # đổi ý: tin sau thắng
    (["I want rice", "and tea"], {"food": "rice", "drink": "tea"}),
    (["No dessert, thank you. Can I have the bill, please?"], {"dessert": "dessert", "payment": "bill"}),
    ([], {}), ([""], {}), (["(no answer)"], {}), (["Hello, how are you"], {}),
])
def test_covered_slots(texts, expected):
    assert logic.covered_slots(texts, FOOD) == expected


@pytest.mark.parametrize("text", [
    "The price is good",        # rice trong price
    "I see a teacher here",     # tea trong teacher
    "I like steak and steam",   # tea trong steak / steam
    "We are on a cardboard box",  # card trong cardboard
    "The watermelon is big",    # water trong watermelon
    "My payment",               # pay trong payment
])
def test_covered_slots_never_matches_inside_another_word(text):
    assert logic.covered_slots([text], FOOD) == {}


def test_learner_questions_do_not_count_as_answers_except_requests_and_directions():
    assert logic.covered_slots(["What desserts do you have?"], FOOD) == {}
    assert logic.covered_slots(["Can I have water?"], FOOD) == {"drink": "water"}
    assert logic.covered_slots(["Excuse me, where the library is?"], "asking_directions") == {"place": "library"}
    assert logic.covered_slots(["How many minute to walk there?"], "asking_directions") == {}


def test_covered_slots_is_deterministic_and_empty_for_scenarios_without_slots():
    texts = ["I want a apple juice and two noodle", "cash please"]
    assert len({json.dumps(logic.covered_slots(list(texts), FOOD)) for _ in range(20)}) == 1
    assert logic.covered_slots(texts, FREE_TOPIC_ID) == {} and logic.covered_slots(texts, "unknown") == {}


def test_slot_data_uses_allowed_words_and_never_personal_information():
    extra = {"tea", "coffee", "ice", "cream", "fruit", "cake", "cash", "card", "pay", "orange", "apple",  # gọi món
             "colour", "on", "foot", "walk", "bus", "stop"}
    for scenario_id, slots in SLOTS.items():
        scenario = BY_ID[scenario_id]
        allowed = {w for words in scenario.words.values() for phrase in words for w in logic._tokens(phrase)}
        allowed |= {w for g in scenario.goals for phrase in g.words for w in logic._tokens(phrase)}
        for slot in slots:
            assert slot.keywords and slot.topics
            for phrase in slot.keywords:
                assert set(logic._tokens(phrase)) <= allowed | extra, (scenario_id, phrase)
            for phrase in (slot.name, *slot.keywords, *slot.topics):
                assert not PERSONAL.search(phrase), (scenario_id, phrase)
    assert set(SLOTS) <= {s.scenario_id for s in SCENARIOS}


# ---------- câu hỏi hỏi lại ô đã trả lời ----------

TOLD = {"drink": "apple juice", "food": "noodles"}


@pytest.mark.parametrize(("question", "slot"), [
    ("What would you like to drink?", "drink"),
    ("Which drinks do you like?", "drink"),
    ("Would you like water or tea?", "drink"),  # gợi ý món khác cùng ô
    ("What would you like to eat?", "food"),
    ("What size juice would you like?", ""),  # nhắc đúng món đã gọi: câu hỏi tiếp hợp lệ
    ("Would you like chicken noodles or beef noodles?", ""),
    ("Oh, would you like a juice or dessert?", "drink"),  # nguyên văn Gemini: trùng một phần với apple juice
    ("Would you like your apple juice cold?", ""),
    ("Would you like a dessert?", ""),  # ô chưa trả lời
    ("Do you want it spicy or not spicy?", ""),
])
def test_asks_covered_slot(question, slot):
    assert logic.asks_covered_slot(question, TOLD, FOOD) == slot
    assert logic.asks_covered_slot(question, {}, FOOD) == ""


def test_enforce_marks_question_about_covered_slot_as_repeat():
    def check(reply, covered):
        return logic.enforce_single_final_question(reply, [], max_words=40, covered=covered, scenario_id=FOOD)

    r = check("Noodles, great! What would you like to drink?", TOLD)
    assert (r.action, r.reason) == (logic.ACTION_NEEDS_REGEN, "repeat_slot")
    r = check("Do you want it spicy? What would you like to drink?", TOLD)  # nhiều câu hỏi: xét câu hỏi cuối
    assert (r.action, r.reason) == (logic.ACTION_NEEDS_REGEN, "repeat_slot")
    assert check("Noodles, great! What would you like to drink?", {}).action == logic.ACTION_OK
    assert "already told you" in logic.regen_instruction("repeat_slot", [])


# ---------- câu hỏi soạn sẵn ----------

@pytest.mark.parametrize("age", ["adult", "child"])
def test_fallback_skips_steps_of_covered_slots_and_asked_questions(age):
    steps = STEP_QUESTIONS[FOOD][1 if age == "child" else 0]
    assert logic.fallback_question(FOOD, 0, [], age, {"food": "noodles"}) == steps[1]
    assert logic.fallback_question(FOOD, 0, [], age, TOLD) == steps[2]
    assert logic.fallback_question(FOOD, 1, [steps[2]], age, TOLD) == steps[3]  # bước đã hỏi + ô đã nói đều bỏ qua
    assert logic.fallback_question(FOOD, 0, [], age, {}) == steps[0]


def test_fallback_closes_when_all_slots_are_covered():
    everything = {"drink": "water", "food": "rice", "dessert": "cake", "payment": "bill"}
    assert logic.all_slots_covered(everything, FOOD)
    assert not logic.all_slots_covered({}, FREE_TOPIC_ID)  # kịch bản không có ô thì không bao giờ "đủ ô"
    assert logic.fallback_question(FOOD, 1, [], "adult", everything) == CLOSING_QUESTIONS[0]
    assert logic.fallback_question(FOOD, 1, [CLOSING_QUESTIONS[0]], "child", everything) == CLOSING_QUESTIONS[1]


def test_fallback_never_asks_personal_information_in_any_state():
    for s in SCENARIOS:
        for age in ("adult", "child"):
            for covered in ({}, {x.name: x.keywords[0] for x in SLOTS[s.scenario_id]}):
                for step in range(6):
                    q = logic.fallback_question(s.scenario_id, step, [], age, covered)
                    assert not PERSONAL.search(q), q
                    assert logic.asks_covered_slot(q, covered, s.scenario_id) == ""


# ---------- prompt ----------

def test_told_block_text():
    assert logic.told_block({}) == ""
    assert logic.told_block(TOLD) == f"\n{BLOCK} drink=apple juice; food=noodles"


@pytest.mark.parametrize("name", ["teacher_v1", "teacher_child_v1"])
def test_prompts_ask_for_natural_phrases(name):
    text = (PROJECT_ROOT / "prompts" / "en" / f"{name}.md").read_text(encoding="utf-8")
    rule = "When you correct, say the natural phrase an English speaker would use (e.g. 'two bowls of noodles'), not a word-by-word fix."
    assert text.count(rule) == 1


# ---------- luồng dịch vụ qua HTTP (FakeLLM) ----------

@pytest.fixture
def fake(client):
    provider = FakeLLM(default=jr("OK."))
    client.app.dependency_overrides[get_llm] = lambda: LLMService(provider, model="fake-model", max_retries=0, sleep=lambda _: None)
    return provider


@pytest.fixture
def start(client, db_session, register_and_login, monkeypatch):
    def _start(email, age="adult", scenario=FOOD):
        settings = get_settings().model_copy(update={"teacher_enabled": True, "teacher_per_minute": 0})
        client.app.state.limits = AppLimits(settings)
        monkeypatch.setattr("app.services.teacher.get_settings", lambda: settings)
        h = register_and_login(email)
        user = db_session.scalar(select(User).where(User.email == email))
        db_session.get(LearnerProfile, user.user_id).age_group = age
        db_session.commit()
        sid = client.post(f"{API}/sessions", headers=h, json={"scenario_id": scenario}).json()["session_id"]

        def say(content):
            r = client.post(f"{API}/sessions/{sid}/turn", headers=h, json={"content": content})
            assert r.status_code == 200, r.text
            return r.json()
        return say
    return _start


def test_prompt_block_absent_then_present_and_survives_later_turns(fake, start):
    say = start("l5-block@example.com")
    fake.queue(jr("Hello! Is it your first time here?"))
    say("Hello waiter")
    assert BLOCK not in fake.calls[-1].request.system_prompt  # chưa nói ô nào → không có khối
    fake.queue(jr("An apple juice and noodles! Do you want them hot or mild?"))
    say("I want a apple juice and two noodle")
    assert f"{BLOCK} drink=apple juice; food=noodles" in fake.calls[-1].request.system_prompt
    fake.queue(jr("Not spicy, sure! Would you like a dessert?"))
    say("Not spicy please")
    assert f"{BLOCK} drink=apple juice; food=noodles" in fake.calls[-1].request.system_prompt  # tính lại từ lượt đã lưu
    assert len(fake.calls) == 3  # không thêm lời gọi nào


def test_question_about_covered_slot_is_regenerated_exactly_once(fake, start):
    say = start("l5-regen@example.com")
    fake.queue(jr("Noodles, yum! What would you like to drink?"),
               jr("An apple juice and noodles, yum! Do you want them spicy?"))
    body = say("I want a apple juice and two noodle")
    assert body["reply"] == "An apple juice and noodles, yum! Do you want them spicy?"
    assert body["question_check"] == "regen" and len(fake.calls) == 2
    assert BLOCK in fake.calls[1].request.system_prompt and "already told you" in fake.calls[1].request.system_prompt


@pytest.mark.parametrize(("age", "limit"), [("adult", 40), ("child", 25)])
def test_regen_still_about_covered_slot_uses_fallback_with_two_calls(fake, start, age, limit):
    say = start(f"l5-fb-{age}@example.com", age=age)
    long = "That is a really lovely choice and I will bring it to your table very soon my friend."
    fake.queue(jr(f"{long} What would you like to drink?"), jr(f"{long} {long} Which drink do you want?"),
               jr("SHOULD NOT BE CALLED. Is it ok?"))
    body = say("I want a apple juice and two noodle")
    steps = STEP_QUESTIONS[FOOD][1 if age == "child" else 0]
    assert len(fake.calls) == 2  # trần 2 lời gọi/lượt, không bao giờ sinh lại lần thứ hai
    assert body["question_check"] == "fallback" and body["reply"].endswith(steps[2])  # bỏ bước đồ uống
    assert len(body["reply"].split()) <= limit
    assert not PERSONAL.search(body["reply"])


def test_fallback_reaches_closing_question_when_everything_was_told(fake, start):
    say = start("l5-close@example.com")
    body = say("I want rice, water, cake and I pay cash.")  # FakeLLM mặc định "OK." không có câu hỏi
    assert len(fake.calls) == 2 and body["reply"].endswith(CLOSING_QUESTIONS[0])


def test_stuck_learner_may_hear_the_last_question_again(fake, start):
    say = start("l5-stuck@example.com")
    fake.queue(jr("Water, sure! What size drink would you like? Is a small one fine?"))
    say("I want rice")
    fake.queue(jr('Bạn có thể nói: "A small one." What would you like to eat?'))
    before = len(fake.calls)
    body = say("")  # bí → được hỏi lại, kể cả câu thuộc ô đã nói
    assert len(fake.calls) == before + 1 and body["question_check"] == "ok"


def test_failed_turns_do_not_fill_slots(client, db_session, fake, start):
    from app.llm.errors import LLMError
    from app.llm.fake import Fail

    say = start("l5-err@example.com")
    fake.queue(Fail(LLMError("down")))
    with pytest.raises(AssertionError):
        say("I want water")
    assert db_session.scalar(select(TeacherTurn.status).where(TeacherTurn.content == "I want water")) == "error"
    fake.queue(jr("Rice, sure! What would you like to drink?"))
    assert say("I want rice")["question_check"] == "ok"
    assert "drink=" not in fake.calls[-1].request.system_prompt


# ---------- bổ sung sau Lượt 5: bỏ bước đã xong khỏi prompt, kiểm câu mẫu theo ô ----------

def test_step_slots_match_guides_and_slots():
    for scenario_id, owners in STEP_SLOTS.items():
        assert len(owners) == len(guide_for(scenario_id)[1])
        assert {o for o in owners if o} <= {s.name for s in SLOTS[scenario_id]}
    for s in SCENARIOS:
        assert remaining_steps(s.scenario_id, {}) == guide_for(s.scenario_id)[1]
    assert remaining_steps(FREE_TOPIC_ID, {"drink": "tea"}) == guide_for(FREE_TOPIC_ID)[1]
    assert remaining_steps(FOOD, TOLD) == ("size or taste (spicy, big, small)", "dessert or anything else", "the bill and paying")


@pytest.mark.parametrize(("sentence", "expected"), [
    ('"Can I have some water, please" is a good choice.', True),  # nguyên văn Gemini ở Lượt 5, lượt 2
    ('"Can I have a drink, please" is a nice way to ask.', True),  # nguyên văn Gemini ở Lượt 5, lượt 3
    ('You can say: "Can I have some water, please?"', True),
    ("Try: Can I have some tea.", True),
    ('You can say "I would like some rice, please."', True),  # nguyên văn Gemini: đã gọi mì mà mời nói cơm
    ('You can say: "Chicken noodles, please."', False),
    ('You can say: "I would like an apple juice."', False),  # nhắc đúng món đã gọi
    ('"I would like big noodles" is easy to say.', False),
    ('You can say: "Can I have the bill, please?"', False),  # ô chưa nói
    ("Your drink is coming soon.", False),  # lời nhận xét thường, không phải câu mẫu
])
def test_suggests_covered_slot(sentence, expected):
    assert logic.suggests_covered_slot(sentence, TOLD, FOOD) is expected
    assert logic.suggests_covered_slot(sentence, {}, FOOD) is False


def test_model_sentence_about_covered_slot_is_dropped_without_regen():
    def run(reply):
        return logic.enforce_single_final_question(reply, [], max_words=40, covered=TOLD, scenario_id=FOOD)

    r = run('Nice! "Can I have some water, please" is a good choice. Do you want it spicy?')
    assert (r.reply, r.action, r.reason) == ("Nice! Do you want it spicy?", logic.ACTION_TRIMMED, "model_slot")
    r = run('Nice! You can say: "I want tea." Is it big? Do you want it spicy? (Cố lên nhé!)')
    assert r.reply == "Nice! Do you want it spicy? (Cố lên nhé!)" and r.action == logic.ACTION_TRIMMED
    assert run('Nice! You can say: "Not spicy, please." Do you want it spicy?').action == logic.ACTION_OK


def test_fallback_reply_drops_model_sentence_about_covered_slot():
    out = logic.fallback_reply('Perfect! "Can I have a drink, please" is nice.', "Would you like a dessert?", 40, TOLD, FOOD)
    assert out == "Perfect! Would you like a dessert?"


def test_service_drops_finished_steps_and_stale_model_sentences(fake, start):
    say = start("l5-steps@example.com")
    steps = lambda: re.search(r"Conversation steps[^\n]*: ([^\n]*)", fake.calls[-1].request.system_prompt).group(1)  # noqa: E731
    fake.queue(jr("Hello! Is it your first time here?"))
    say("Hello waiter")
    assert steps().startswith("main dish -> drink ->")
    fake.queue(jr('Yum! "Can I have some water, please" is a good choice. Do you want it spicy?'))
    body = say("I want a apple juice and two noodle")
    assert body["reply"] == "Yum! Do you want it spicy?" and body["question_check"] == "trimmed"
    assert len(fake.calls) == 2  # không tốn lần sinh lại
    assert steps() == "size or taste (spicy, big, small) -> dessert or anything else -> the bill and paying"


def test_service_fallback_drops_stale_model_sentence(fake, start):
    say = start("l5-fbmodel@example.com")
    bad = jr('Perfect! "Can I have some water, please" is a good choice. What would you like to drink?')
    fake.queue(bad, bad)
    body = say("I want a apple juice and two noodle")
    assert body["question_check"] == "fallback" and body["reply"] == "Perfect! Do you want it spicy or not spicy?"
