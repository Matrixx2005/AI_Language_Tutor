"""Máy tự chọn cách trả lời khi người học không chọn chế độ (app/retrieval/auto.py)."""
import pytest

from app.api.deps import get_llm, get_retriever_for
from app.core.config import get_settings
from app.llm.fake import FakeLLM
from app.llm.service import LLMService
from app.retrieval.auto import EXPLAIN_MIN_SCORE, OTHER_MIN_SCORE, choose_rag_mode
from app.retrieval.types import RetrievalError, RetrievedDoc

SESSIONS = "/api/v1/chat/sessions"


@pytest.mark.parametrize("tutor_mode, content, mode, min_score", [
    ("explain", "Khi nào dùng present perfect?", "dense", EXPLAIN_MIN_SCORE),
    ("explain", "chào bạn", "llm_only", None),
    ("explain", "Hi", "llm_only", None),
    ("explain", "Hi, when do I use the present perfect tense?", "dense", EXPLAIN_MIN_SCORE),
    ("explain", "his và him dùng thế nào?", "dense", EXPLAIN_MIN_SCORE),
    ("explain", "encourage nghĩa là gì", "dense", OTHER_MIN_SCORE),
    ("compare", "must và have to", "dense", OTHER_MIN_SCORE),
    ("vocab", "encourage", "llm_only", None),
    ("check_translation", "Tôi đi chợ – I go to the market", "llm_only", None),
    ("analyze_text", "She go to school.", "llm_only", None),
    ("explain_attempt", "Vì sao?", "dense", None),
])
def test_choice_by_button_and_question(tutor_mode, content, mode, min_score):
    assert tuple(choose_rag_mode(tutor_mode, content))[:2] == (mode, min_score)


@pytest.fixture
def auto(client, monkeypatch):
    """RAG bật (hybrid như .env mẫu), retriever giả trả điểm đặt sẵn và ghi lại chế độ được hỏi."""
    state = {"score": 0.7, "asked": [], "broken": False}

    class Retriever:
        def search(self, query, language_code, top_k, level=None):
            return [RetrievedDoc(document_id="gram-en-a1-be-001", title="Be", level="A1", score=state["score"], text="am/is/are", rank=1, chunk_id="x#1")]

    def retriever_for(mode):
        if state["broken"]:
            raise RetrievalError("hỏng")
        state["asked"].append(mode)
        return Retriever()

    def configure(**over):
        patched = get_settings().model_copy(update={"rag_mode": "hybrid", "tutor_v2_enabled": True, **over})
        for target in ("app.services.chat.get_settings", "app.api.routes.chat.get_settings"):
            monkeypatch.setattr(target, lambda: patched)

    state["configure"], state["llm"] = configure, FakeLLM()
    configure()
    client.app.dependency_overrides[get_retriever_for] = lambda: retriever_for
    client.app.dependency_overrides[get_llm] = lambda: LLMService(state["llm"], model="fake", max_retries=0, sleep=lambda _: None)
    return state


def ask(client, headers, content, **body):
    sid = client.post(SESSIONS, headers=headers).json()["session_id"]
    r = client.post(f"{SESSIONS}/{sid}/messages", headers=headers, json={"content": content, **body})
    assert r.status_code == 200, r.text
    return r.json()["assistant_message"]


def test_grammar_question_uses_lessons_found_by_meaning(client, register_and_login, auto):
    a = ask(client, register_and_login(), "Khi nào dùng am, is, are?")
    assert a["rag_mode"] == "dense" and len(a["sources"]) == 1 and auto["asked"] == ["dense"]


def test_unrelated_lessons_are_dropped(client, register_and_login, auto):
    auto["score"] = 0.47
    h = register_and_login()
    a = ask(client, h, "big và large khác gì?", tutor_mode="compare")
    assert (a["rag_mode"], a["sources"], a["rag_fallback"]) == ("llm_only", None, False)
    assert len(auto["llm"].calls) == 1  # không ép AI viết lại để có trích dẫn
    assert ask(client, h, "Trạng từ chỉ cách thức tạo thế nào?")["rag_mode"] == "dense"  # ngữ pháp: ngưỡng thấp hơn


def test_word_question_answers_directly_without_search(client, register_and_login, auto):
    a = ask(client, register_and_login(), "encourage", tutor_mode="vocab")
    assert a["rag_mode"] == "llm_only" and a["rag_fallback"] is False and auto["asked"] == []


def test_explicit_mode_and_switch_off_keep_old_behaviour(client, register_and_login, auto):
    h = register_and_login()
    auto["score"] = 0.1
    assert ask(client, h, "encourage", tutor_mode="vocab", rag_mode="hybrid")["rag_mode"] == "hybrid"
    auto["configure"](rag_auto=False)
    assert ask(client, h, "Khi nào dùng am?")["rag_mode"] == "hybrid" and auto["asked"] == ["hybrid", "hybrid"]
    auto["configure"](rag_mode="llm_only")  # máy chủ chưa bật RAG: không tự bật
    assert ask(client, h, "Khi nào dùng am?")["rag_mode"] == "llm_only" and len(auto["asked"]) == 2


def test_search_down_still_answers_and_is_flagged(client, register_and_login, auto):
    auto["broken"] = True
    a = ask(client, register_and_login(), "Khi nào dùng am, is, are?")
    assert (a["rag_mode"], a["rag_fallback"]) == ("llm_only", True)


def test_picker_is_hidden_unless_enabled(client, register_and_login, auto):
    h = register_and_login()
    assert client.get("/api/v1/chat/rag-config", headers=h).json()["show_picker"] is False
    auto["configure"](rag_mode_picker=True)
    assert client.get("/api/v1/chat/rag-config", headers=h).json()["show_picker"] is True
