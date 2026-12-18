"""Trang Từ vựng: bộ theo chủ đề, học – ôn – kiểm tra, lịch ôn, từ tự lưu, quyền riêng tư."""
from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.core import limits as limits_module
from app.core.config import get_settings
from app.core.limits import local_day_bounds
from app.models import User, VocabProgress, VocabQuiz, VocabUserWord

API = "/api/v1/vocab"


@pytest.fixture
def show_all(monkeypatch):
    patched = get_settings().model_copy(update={"show_unreviewed_content": True})
    monkeypatch.setattr("app.services.week10.get_settings", lambda: patched)


@pytest.fixture
def clock(monkeypatch):
    """Tua sang ngày khác mà không chờ thật."""
    state = {"now": limits_module.utcnow()}
    monkeypatch.setattr(limits_module, "utcnow", lambda: state["now"])
    return state


def _user(db, email):
    return db.scalar(select(User).where(User.email == email))


def _add(db, user, word, *, box=1, due_days=0, lapses=0, age_days=1):
    now = limits_module.utcnow()
    start, _ = local_day_bounds(now, get_settings().user_timezone)
    row = VocabProgress(user_id=user.user_id, language_code="en", word=word, box=box, lapses=lapses,
                        due_at=None if due_days is None else start + timedelta(days=due_days), created_at=start - timedelta(days=age_days))
    db.add(row)
    db.flush()
    return row


def _row(db, user, word):
    db.expire_all()
    return db.scalar(select(VocabProgress).where(VocabProgress.user_id == user.user_id, VocabProgress.word == word))


def _quiz(client, headers, **body):
    r = client.post(f"{API}/quiz", headers=headers, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _answer(client, headers, quiz, question, answer):
    r = client.post(f"{API}/quiz/{quiz['quiz_id']}/answer", headers=headers, json={"question_id": question["id"], "answer": answer})
    assert r.status_code == 200, r.text
    return r.json()


def _right_option(db, quiz, question):
    stored = db.scalar(select(VocabQuiz).where(VocabQuiz.quiz_id == quiz["quiz_id"]))
    return next(q["answer_id"] for q in stored.questions if q["id"] == question["id"])


def test_home_lists_topic_sets_and_learning_moves_progress(client, register_and_login, db_session, show_all, clock):
    h = register_and_login("v-home@example.com")
    home = client.get(f"{API}/home", headers=h).json()
    travel = next(s for s in home["sets"] if s["id"] == "travel")
    assert travel == {"id": "travel", "title_vi": "Du lịch", "kind": "topic", "icon": "plane", "level": "A1–B1", "total": 30, "started": 0, "mastered": 0, "percent": 0}
    assert home["sets"][0]["kind"] == "topic" and home["summary"]["due_today"] == 0

    cards = client.get(f"{API}/new?limit=5&set_id=travel", headers=h).json()
    assert [c["word"] for c in cards] == ["airport", "passport", "ticket", "flight", "luggage"]
    for c in cards:
        out = client.post(f"{API}/review", headers=h, json={"word": c["word"], "remembered": True}).json()
        assert out["box"] == 1
    # Từ mới (dù bấm "nhớ rồi") đến hạn ngay ngày mai, và hôm nay đã hết hạn mức 5 từ.
    assert client.get(f"{API}/new?set_id=food", headers=h).json() == []
    assert client.get(f"{API}/due", headers=h).json() == []
    clock["now"] += timedelta(days=1)
    home = client.get(f"{API}/home", headers=h).json()
    assert home["summary"]["due_today"] == home["recent_due"] == 5
    assert next(s for s in home["sets"] if s["id"] == "travel")["percent"] == 3

    detail = client.get(f"{API}/sets/travel", headers=h).json()
    assert len(detail["words"]) == 30
    first = detail["words"][0]
    assert first["word"] == "airport" and first["status"] == "learning" and first["due_today"] and first["example"]["vi"]
    assert detail["words"][10]["status"] == "new"
    assert client.get(f"{API}/sets/nope", headers=h).status_code == 404


def test_due_quiz_moves_schedule_once(client, register_and_login, db_session, show_all, clock):
    h = register_and_login("v-due@example.com")
    user = _user(db_session, "v-due@example.com")
    for w in ("ticket", "airport"):
        _add(db_session, user, w, box=1)
    quiz = _quiz(client, h, kind="due")
    assert [x["type"] for x in quiz["questions"]] == ["en_vi", "en_vi"] and "answer" not in str(quiz)
    asked = {x["text"]: x for x in quiz["questions"]}

    good = _answer(client, h, quiz, asked["ticket"], _right_option(db_session, quiz, asked["ticket"]))
    assert good["status"] == "correct" and good["counted"] and good["word"]["box"] == 2 and good["answer"] == "vé"
    # Gửi lặp: không lên hộp hai lần.
    again = _answer(client, h, quiz, asked["ticket"], _right_option(db_session, quiz, asked["ticket"]))
    assert again["counted"] is False and again["word"]["box"] == 2

    right = _right_option(db_session, quiz, asked["airport"])
    bad = _answer(client, h, quiz, asked["airport"], next(o["id"] for o in asked["airport"]["options"] if o["id"] != right))
    assert bad["status"] == "wrong" and bad["answer"] == "sân bay" and bad["answer_id"] == right and bad["word"]["lapses"] == 1
    # Làm lại trong cùng lượt đến khi đúng chỉ là luyện tập; từ sai vẫn quay lại ngày mai.
    retry = _answer(client, h, quiz, asked["airport"], right)
    assert retry["status"] == "correct" and not retry["counted"] and retry["word"]["box"] == 1
    clock["now"] += timedelta(days=1)
    assert [c["word"] for c in client.get(f"{API}/due", headers=h).json()] == ["airport"]


def test_typing_slip_gets_one_retry_and_is_not_a_lapse(client, register_and_login, db_session, show_all):
    h = register_and_login("v-type@example.com")
    user = _user(db_session, "v-type@example.com")
    _add(db_session, user, "passport", box=4)
    _add(db_session, user, "luggage", box=3, due_days=-1)
    quiz = _quiz(client, h, kind="due")
    cloze, typed = quiz["questions"]
    assert cloze["type"] == "cloze" and cloze["hint"].startswith("l") and typed["type"] == "type"

    first = _answer(client, h, quiz, typed, "pasport")
    assert first == {"status": "near", "final": False, "counted": False}  # chưa lộ đáp án
    assert _answer(client, h, quiz, typed, "passport")["word"]["box"] == 5

    _answer(client, h, quiz, cloze, "lugage")
    second = _answer(client, h, quiz, cloze, "luggagge")
    assert second["final"] and second["status"] == "near" and second["answer"] == "luggage"
    assert second["word"]["box"] == 3 and second["word"]["lapses"] == 0 and not second["word"]["due_today"]


def test_early_correct_answer_does_not_push_schedule(client, register_and_login, db_session, show_all):
    h = register_and_login("v-early@example.com")
    user = _user(db_session, "v-early@example.com")
    before = _add(db_session, user, "ticket", box=2, due_days=2).due_at
    quiz = _quiz(client, h, kind="set", set_id="travel")
    question = quiz["questions"][0]
    _answer(client, h, quiz, question, _right_option(db_session, quiz, question))
    row = _row(db_session, user, "ticket")
    assert row.box == 2 and row.due_at == before
    empty = client.post(f"{API}/quiz", headers=h, json={"kind": "set", "set_id": "food"})
    assert empty.status_code == 409 and empty.json()["error"]["code"] == "vocab_set_not_started"


def test_check_after_learning_matches_new_words_and_mixes_old_ones(client, register_and_login, db_session, show_all):
    h = register_and_login("v-check@example.com")
    user = _user(db_session, "v-check@example.com")
    for w, lapses in (("map", 3), ("hotel", 0), ("beach", 1), ("island", 0)):
        _add(db_session, user, w, box=2, due_days=1, lapses=lapses)
    words = [c["word"] for c in client.get(f"{API}/new?limit=3&set_id=travel", headers=h).json()]
    for w in words:
        client.post(f"{API}/review", headers=h, json={"word": w, "remembered": False})
    quiz = _quiz(client, h, kind="check", words=words)
    match, *old = quiz["questions"]
    assert match["type"] == "match" and [p["word"] for p in match["pairs"]] == words
    assert len(old) == 3 and old[0]["text"] == "bản đồ"  # từ quên nhiều nhất trước
    # Câu nối chỉ để luyện: không nhận câu trả lời tính điểm.
    assert client.post(f"{API}/quiz/{quiz['quiz_id']}/answer", headers=h, json={"question_id": match["id"], "answer": "x"}).status_code == 404


def test_yesterday_words_come_first_and_session_is_capped(client, register_and_login, db_session, show_all):
    h = register_and_login("v-cap10@example.com")
    user = _user(db_session, "v-cap10@example.com")
    daily = [w["word"] for w in client.get(f"{API}/sets/daily", headers=h).json()["words"]]
    for w in daily[:12]:
        _add(db_session, user, w, box=2, due_days=-5)
    _add(db_session, user, "ticket", box=1)
    quiz = _quiz(client, h, kind="due")
    assert len(quiz["questions"]) == 10 and quiz["questions"][0]["text"] == "ticket"


def test_hard_words_quiz(client, register_and_login, db_session, show_all):
    h = register_and_login("v-hard@example.com")
    user = _user(db_session, "v-hard@example.com")
    _add(db_session, user, "ticket", box=1, due_days=1, lapses=2)
    _add(db_session, user, "map", box=1, due_days=1, lapses=1)
    assert client.get(f"{API}/home", headers=h).json()["hard"] == 1
    assert len(_quiz(client, h, kind="hard")["questions"]) == 1
    rows = {w["word"]: w for w in client.get(f"{API}/words", headers=h).json()}
    assert rows["ticket"]["hard"] and not rows["map"]["hard"]


def test_own_words_learn_review_delete(client, register_and_login, db_session, show_all):
    h = register_and_login("v-own@example.com")
    user = _user(db_session, "v-own@example.com")

    def add(**body):
        return client.post(f"{API}/words", headers=h, json=body)

    assert add(word="Grasshopper", meaning_vi="con châu chấu", example_en="A grasshopper jumped on my hand.").json()["status"] == "new"
    assert add(word="umbrella").status_code == 201  # có sẵn trong danh mục: không cần gõ nghĩa
    assert add(word="grasshopper", meaning_vi="x").status_code == 409
    for body, code in (({"word": "zebra crossing"}, "vocab_meaning_required"), ({"word": "con mèo"}, "vocab_word_invalid"),
                       ({"word": "friend", "meaning_vi": "gọi 0912345678"}, "vocab_word_private"), ({"word": "shit", "meaning_vi": "x"}, "vocab_word_not_allowed")):
        r = add(**body)
        assert r.status_code == 422 and r.json()["error"]["code"] == code, r.text

    home = client.get(f"{API}/home", headers=h).json()
    assert home["sets"][0]["id"] == "mine" and home["sets"][0]["total"] == 2
    assert [c["word"] for c in client.get(f"{API}/new?set_id=mine", headers=h).json()] == ["grasshopper", "umbrella"]
    for w in ("grasshopper", "umbrella"):
        assert client.post(f"{API}/review", headers=h, json={"word": w, "remembered": True}).status_code == 200
    assert client.delete(f"{API}/words/grasshopper", headers=h).status_code == 204
    assert client.delete(f"{API}/words/umbrella", headers=h).status_code == 204
    assert client.delete(f"{API}/words/umbrella", headers=h).status_code == 404
    assert _row(db_session, user, "grasshopper") is None and _row(db_session, user, "umbrella") is not None


def test_child_sees_kids_sets_first_and_cannot_save_unlisted_words(client, register_and_login, db_session, show_all):
    h = register_and_login("v-kid@example.com", age_group="child")
    assert client.get(f"{API}/home", headers=h).json()["sets"][0]["kind"] == "kids"
    assert client.get(f"{API}/new?limit=2", headers=h).json()[0]["word"] == "cat"
    for word in ("beer", "grasshopper"):
        r = client.post(f"{API}/words", headers=h, json={"word": word, "meaning_vi": "x"})
        assert r.status_code == 422 and r.json()["error"]["code"] == "vocab_word_not_allowed"
    assert client.post(f"{API}/words", headers=h, json={"word": "umbrella"}).status_code == 201


def test_unreviewed_sets_are_hidden_when_flags_are_off(client, register_and_login, db_session, topics_unreviewed):
    h = register_and_login("v-off@example.com", age_group="child")
    home = client.get(f"{API}/home", headers=h).json()
    assert home["sets"] == [] and client.get(f"{API}/new?set_id=travel", headers=h).json() == []
    assert client.get(f"{API}/sets/travel", headers=h).status_code == 404


def test_approved_topic_words_are_shown_to_children_when_flags_are_off(client, register_and_login, db_session):
    h = register_and_login("v-approved@example.com", age_group="child")
    assert {s["kind"] for s in client.get(f"{API}/home", headers=h).json()["sets"]} >= {"topic", "kids"}
    assert len(client.get(f"{API}/sets/kids-animals", headers=h).json()["words"]) == 10


def test_quiz_is_private_exported_and_deleted_with_the_account(client, register_and_login, db_session, show_all):
    a, b = register_and_login("v-a@example.com"), register_and_login("v-b@example.com")
    user = _user(db_session, "v-a@example.com")
    _add(db_session, user, "ticket")
    client.post(f"{API}/words", headers=a, json={"word": "umbrella"})
    quiz = _quiz(client, a, kind="due")
    url = f"{API}/quiz/{quiz['quiz_id']}/answer"
    assert client.post(url, headers=b, json={"question_id": "q0", "answer": "0"}).status_code == 404
    assert client.get(f"{API}/words", headers=b).json() == []
    assert client.get("/api/v1/account/export", headers=a).json()["vocab_user_words"][0]["word"] == "umbrella"
    r = client.post("/api/v1/account/delete", headers=a, json={"password": "mat-khau-an-toan"})
    assert r.status_code < 300, r.text
    assert db_session.scalar(select(func.count()).select_from(VocabQuiz)) == 0
    assert db_session.scalar(select(func.count()).select_from(VocabUserWord)) == 0


def test_english_ui_keeps_meanings_and_translates_titles(client, register_and_login, db_session, show_all):
    h = {**register_and_login("v-en@example.com"), "X-UI-Language": "en"}
    home = client.get(f"{API}/home", headers=h).json()
    titles = [s["title_vi"] for s in home["sets"]]
    assert "Travel" in titles and "Common words 1" in titles and "Colours" in titles
    user = _user(db_session, "v-en@example.com")
    _add(db_session, user, "sour")
    quiz = _quiz(client, h, kind="due")
    assert "chua" in [o["text"] for o in quiz["questions"][0]["options"]]


def test_learning_another_set_completes_the_new_word_steps_of_today(client, register_and_login, db_session, show_all):
    h = register_and_login("v-plan@example.com")
    steps = [s for s in client.get("/api/v1/today", headers=h).json()["steps"] if s["kind"] == "vocab"]
    assert steps and all(s["target_path"] == "/vocab" for s in steps)
    for c in client.get(f"{API}/new?set_id=travel", headers=h).json():
        client.post(f"{API}/review", headers=h, json={"word": c["word"], "remembered": True})
    plan = client.get("/api/v1/today", headers=h).json()
    assert all(s["completed"] for s in plan["steps"] if s["kind"] == "vocab")
    assert plan["completed_steps"] == sum(s["completed"] for s in plan["steps"])
