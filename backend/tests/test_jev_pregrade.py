"""Jev chấm sơ bộ câu dịch: chỉ bỏ qua Gemini khi rất chắc đúng; lỗi/không chắc → False."""
import httpx2
import pytest
from sqlalchemy import select

from app.exercises import jev_pregrade
from app.exercises.jev_pregrade import JevPregrader
from app.llm.fake import FakeLLM, Reply
from app.models import User
from app.services import learning
from tests.test_learning_api import GRADE_OK, bank, submit, use_llm  # noqa: F401  (bank là fixture)


def make(reply, calls=None):
    def handler(request):
        if calls is not None:
            calls.append(request)
        if isinstance(reply, Exception):
            raise reply
        return reply if isinstance(reply, httpx2.Response) else httpx2.Response(200, json=reply)
    return JevPregrader("k", "jev-1.16.0", 1.0, 0.9, httpx2.Client(transport=httpx2.MockTransport(handler)))


def ans(p):
    return {"answers": {"is_correct": {"noul": p}}}


def test_confident_correct():
    assert make(ans(0.95)).is_confidently_correct("Tôi đi học", "I go to school") is True


@pytest.mark.parametrize("p", [0.89, 0.5, 0.0])
def test_not_confident(p):
    assert make(ans(p)).is_confidently_correct("a", "b") is False


@pytest.mark.parametrize("reply", [httpx2.Response(401), httpx2.Response(529), httpx2.ReadTimeout("x"),
                                   httpx2.Response(200, text="<html>"), {"answers": {}}])
def test_errors_fall_back(reply):
    assert make(reply).is_confidently_correct("a", "b") is False


def test_empty_answer_no_call():
    calls = []
    assert make(ans(1.0), calls).is_confidently_correct("a", "  ") is False and not calls


def test_cooldown_after_error():
    calls = []
    g = make(httpx2.Response(529), calls)
    g.is_confidently_correct("a", "b"); g.is_confidently_correct("a", "b")
    assert len(calls) == 1


def test_no_answer_key_sent():
    calls = []
    make(ans(1.0), calls).is_confidently_correct("câu", "ans")
    body = calls[0].read().decode()
    assert "reference" not in body and "accepted" not in body


# ---------- Tích hợp với _grade_pending_with_llm (DB test, FakeLLM, không gọi Jev/Gemini thật) ----------


class StubPregrader:
    def __init__(self, verdict: bool):
        self.verdict, self.calls = verdict, 0

    def is_confidently_correct(self, source_vi, answer):
        self.calls += 1
        return self.verdict


@pytest.fixture
def after_grade_calls(monkeypatch):
    calls = []
    real = learning.after_grade

    def spy(db, user, attempt, ex, score):
        calls.append(score)
        return real(db, user, attempt, ex, score)

    monkeypatch.setattr(learning, "after_grade", spy)
    return calls


def use_pregrader(monkeypatch, pregrader):
    monkeypatch.setattr("app.services.exercises.get_pregrader", lambda: pregrader)


def test_confident_jev_skips_llm(client, register_and_login, bank, monkeypatch, after_grade_calls):
    stub = StubPregrader(True)
    use_pregrader(monkeypatch, stub)
    provider = use_llm(client, FakeLLM(default=Reply(GRADE_OK)))
    headers = register_and_login()
    r = submit(client, headers, bank["translate"], "I own an apple.")
    assert r.status_code == 201, r.text
    body = r.json()
    assert stub.calls == 1 and provider.calls == []
    assert body["graded_by"] == "rule" and body["is_correct"] is True and body["score"] == 1.0
    assert body["feedback"]["source"] == "jev_pregrade"
    assert after_grade_calls == [1.0]
    # chấm lại bài đã chấm: idempotent, không gọi Jev hay LLM nữa
    again = client.post(f"/api/v1/exercises/attempts/{body['attempt_id']}/regrade", headers=headers)
    assert again.status_code in (200, 201) and stub.calls == 1 and provider.calls == []


def test_unsure_jev_keeps_gemini_path(client, register_and_login, bank, monkeypatch, after_grade_calls):
    stub = StubPregrader(False)
    use_pregrader(monkeypatch, stub)
    provider = use_llm(client, FakeLLM(default=Reply(GRADE_OK)))
    r = submit(client, register_and_login(), bank["translate"], "I own an apple.")
    assert r.status_code == 201, r.text
    assert stub.calls == 1 and len(provider.calls) == 1
    assert r.json()["graded_by"] == "llm" and "source" not in (r.json()["feedback"] or {})
    assert after_grade_calls == [1.0]


def test_flag_off_behaves_as_before(client, register_and_login, bank, monkeypatch, after_grade_calls):
    monkeypatch.setenv("JEV_PREGRADE_ENABLED", "false")
    monkeypatch.setenv("TYPESAFE_API_KEY", "k-test")
    jev_pregrade.get_pregrader.cache_clear()
    try:
        assert jev_pregrade.get_pregrader() is None  # tắt cờ → không tạo pregrader dù có key
        provider = use_llm(client, FakeLLM(default=Reply(GRADE_OK)))
        r = submit(client, register_and_login(), bank["translate"], "I own an apple.")
        assert r.status_code == 201 and r.json()["graded_by"] == "llm" and len(provider.calls) == 1
        assert "source" not in (r.json()["feedback"] or {}) and after_grade_calls == [1.0]
    finally:
        jev_pregrade.get_pregrader.cache_clear()


def test_enabled_without_key_is_off(monkeypatch):
    monkeypatch.setenv("JEV_PREGRADE_ENABLED", "true")
    monkeypatch.setenv("TYPESAFE_API_KEY", "")
    jev_pregrade.get_pregrader.cache_clear()
    try:
        assert jev_pregrade.get_pregrader() is None
    finally:
        jev_pregrade.get_pregrader.cache_clear()


def test_other_exercise_types_never_reach_jev(client, register_and_login, bank, monkeypatch):
    stub = StubPregrader(True)
    use_pregrader(monkeypatch, stub)
    use_llm(client, FakeLLM(default=Reply(GRADE_OK)))
    headers = register_and_login()
    for name, text in (("mcq", "an"), ("cloze", "an")):
        assert submit(client, headers, bank[name], text).status_code == 201
    assert stub.calls == 0


@pytest.mark.parametrize("age_group", ["child", "teen"])
def test_minors_never_reach_jev(client, register_and_login, bank, monkeypatch, db_session, age_group):
    stub = StubPregrader(True)
    use_pregrader(monkeypatch, stub)
    provider = use_llm(client, FakeLLM(default=Reply(GRADE_OK)))
    email = f"jev-{age_group}@example.com"
    headers = register_and_login(email=email, age_group="child" if age_group == "child" else "adult")
    if age_group == "teen":  # API đăng ký không nhận teen; đặt thẳng trong DB test
        db_session.scalar(select(User).where(User.email == email)).profile.age_group = "teen"
        db_session.flush()
    r = submit(client, headers, bank["translate"], "I own an apple.")
    assert r.status_code == 201, r.text
    assert stub.calls == 0 and len(provider.calls) == 1 and r.json()["graded_by"] == "llm"
