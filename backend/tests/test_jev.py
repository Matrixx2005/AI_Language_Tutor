"""Jev chọn bài học: định dạng gọi API, quay về cách cũ khi lỗi, không gửi câu của trẻ em, không lộ key. Không gọi mạng."""
import json
import logging

import httpx2
import pytest

from app.api.deps import get_llm, get_retriever_for
from app.core.config import get_settings
from app.llm.errors import LLMConfigError
from app.llm.fake import FakeLLM
from app.llm.providers import create_provider
from app.llm.service import LLMService
from app.retrieval.jev import JevError, JevLessonPicker, JevSettings, get_lesson_picker

KEY = "bi-mat-123"
ARTICLES, PLURALS = "gram-en-a1-articles-003", "gram-en-a1-plurals-004"
SESSIONS = "/api/v1/chat/sessions"


def picker(reply, seen=None):
    def handler(request):
        if seen is not None:
            seen.append(request)
        if isinstance(reply, Exception):
            raise reply
        return reply if isinstance(reply, httpx2.Response) else httpx2.Response(200, json=reply)

    return JevLessonPicker(KEY, "jev-1.16.0", 1.0, httpx2.Client(transport=httpx2.MockTransport(handler)))


def answer(choice=ARTICLES, covered=0.9, **probabilities):
    return {"model": "jev-1.16.0", "answers": {
        "lesson": {"type": "choice", "choice": choice, "confidence": 0.9, "probabilities": {choice: 0.8, **probabilities}},
        "covered": {"type": "noul", "noul": covered}}}


def test_request_shape_and_ranked_lessons():
    seen = []
    docs = picker(answer(**{PLURALS: 0.15, "gram-en-a1-be-001": 0.02}), seen).find_lessons("Khi nào dùng an?", "en")
    assert [d.document_id for d in docs] == [ARTICLES, PLURALS] and [d.rank for d in docs] == [1, 2] and docs[0].text
    body = json.loads(seen[0].content)
    assert seen[0].headers["authorization"] == f"Bearer {KEY}" and body["state"]["question"] == "Khi nào dùng an?"
    assert len(body["questions"]["lesson"]["criteria"]) == 33 and body["questions"]["covered"]["type"] == "noul"


def test_no_lesson_when_question_is_not_covered():
    assert picker(answer(covered=0.05)).find_lessons("chào bạn", "en") == []


@pytest.mark.parametrize("reply", [
    httpx2.Response(401, json={"detail": "x"}), httpx2.Response(529), httpx2.ReadTimeout("chậm"),
    httpx2.Response(200, text="<html>"), {"answers": {}}, {"answers": []}, answer(choice="khong-co-bai-nay"),
])
def test_every_failure_becomes_jev_error(reply):
    with pytest.raises(JevError) as caught:
        picker(reply).find_lessons("câu riêng tư", "en")
    assert KEY not in str(caught.value) and "riêng tư" not in str(caught.value)


def test_after_a_failure_it_pauses_instead_of_making_everyone_wait():
    seen = []
    p = picker(httpx2.Response(500), seen)
    for _ in range(3):
        with pytest.raises(JevError):
            p.pick("x", "en")
    assert len(seen) == 1


def test_no_key_means_off_and_key_is_not_in_repr():
    get_lesson_picker.cache_clear()
    assert get_lesson_picker() is None  # conftest để trống key
    assert KEY not in repr(JevSettings(typesafe_api_key=KEY)) + repr(picker(answer()))


@pytest.fixture
def chat(client, register_and_login, monkeypatch):
    """Gia sư với RAG bật, LLM giả và Jev giả; retriever cũ luôn hỏng để thấy rõ khi nào nó được gọi."""
    state = {"seen": [], "llm": FakeLLM()}

    def broken(mode):
        state["old"] = mode
        raise RuntimeError("Qdrant tắt")

    patched = get_settings().model_copy(update={"rag_mode": "hybrid", "llm_provider": "gemini", "tutor_v2_enabled": True})
    monkeypatch.setattr("app.services.chat.get_settings", lambda: patched)
    client.app.dependency_overrides[get_retriever_for] = lambda: broken
    client.app.dependency_overrides[get_llm] = lambda: LLMService(state["llm"], model="fake", max_retries=0, sleep=lambda _: None)

    def ask(reply, content="Khi nào dùng an?", age_group="adult", **body):
        monkeypatch.setattr("app.services.chat.get_lesson_picker", lambda: picker(reply, state["seen"]))
        h = register_and_login(f"jev-{len(state['seen'])}-{age_group}-{len(state['llm'].calls)}@example.com", age_group=age_group)
        sid = client.post(SESSIONS, headers=h).json()["session_id"]
        r = client.post(f"{SESSIONS}/{sid}/messages", headers=h, json={"content": content, **body})
        assert r.status_code == 200, r.text
        return r.json()["assistant_message"]

    state["ask"] = ask
    return state


def test_tutor_uses_the_lesson_jev_picked_without_old_search(chat):
    a = chat["ask"](answer(), content="Khi nào dùng an? Mail mình la.ban@example.com")
    assert a["rag_mode"] == "jev" and [s["document_id"] for s in a["sources"]] == [ARTICLES] and "old" not in chat
    assert b"la.ban@example.com" not in chat["seen"][0].content


def test_uncovered_question_is_answered_directly(chat):
    a = chat["ask"](answer(covered=0.01), content="big và large", tutor_mode="compare")
    assert (a["rag_mode"], a["sources"], a["rag_fallback"]) == ("llm_only", None, False) and "old" not in chat


def test_jev_down_falls_back_to_old_search(chat, caplog):
    with caplog.at_level(logging.INFO):
        a = chat["ask"](httpx2.Response(429), content="Câu riêng tư về an?")
    assert chat["old"] == "dense" and a["rag_fallback"] is True
    assert "jev_fallback reason=http_429" in caplog.text and "riêng tư" not in caplog.text and KEY not in caplog.text


def test_children_and_explicit_modes_never_reach_jev(chat):
    chat["ask"](answer(), age_group="child")
    chat["ask"](answer(), rag_mode="llm_only")
    chat["ask"](answer(), content="encourage", tutor_mode="vocab")
    assert chat["seen"] == []


def test_key_pasted_into_llm_provider_is_never_shown(client, monkeypatch):
    patched = get_settings().model_copy(update={"llm_provider": KEY})
    monkeypatch.setattr("app.api.routes.system.get_settings", lambda: patched)
    r = client.get("/api/v1/system/status")
    assert r.json()["llm_provider"] == "invalid" and KEY not in r.text
    with pytest.raises(LLMConfigError) as caught:
        create_provider(patched)
    assert KEY not in str(caught.value) and "GEMINI_API_KEY" in str(caught.value)
