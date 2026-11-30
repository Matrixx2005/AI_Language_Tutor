"""C5 (Tuần 6A): hồ sơ người học trong prompt gia sư + "giải thích lỗi của tớ" (attempt_id). DB test, FakeLLM, Qdrant :memory:."""
import pytest
from qdrant_client import QdrantClient

from app.api.deps import get_llm, get_retriever_for
from app.api.routes.exercises import get_grader_llm
from app.core.config import get_settings
from app.core.languages import get_language_config
from app.exercises.validators import content_hash
from app.llm.errors import LLMTimeoutError
from app.llm.fake import Fail, FakeLLM, Reply
from app.llm.service import LLMService
from app.models import Exercise
from app.retrieval.corpus import corpus_chunks
from app.retrieval.dense import DenseRetriever
from app.retrieval.embedder import HashingEmbedder
from app.retrieval.service import build_retriever
from app.services.learning import LEARNER_CONTEXT_MAX_CHARS

CFG = get_language_config("en")


@pytest.fixture
def setup(client, db_session):
    dense = DenseRetriever(QdrantClient(":memory:"), HashingEmbedder(dim=64))
    dense.index(corpus_chunks("en", include_keywords=False), "en")
    client.app.dependency_overrides[get_retriever_for] = lambda: (lambda mode: build_retriever(mode, get_settings(), dense=dense))
    provider = FakeLLM(default=Reply("Giải thích [1]."))
    service = LLMService(provider, model="fake-model", max_retries=0, sleep=lambda _: None)
    client.app.dependency_overrides[get_llm] = lambda: service
    client.app.dependency_overrides[get_grader_llm] = lambda: service
    payload, key = {"question": "I have ___ apple.", "options": ["a", "an", "the", "some"]}, {"answer": "an"}
    mcq = Exercise(language_code="en", level_code="A1", exercise_type="mcq", document_id="gram-en-a1-articles-003", topic="articles",
                   error_type="article", prompt_payload=payload, answer_key=key, explanation="Dùng an trước nguyên âm.",
                   content_hash=content_hash("en", "mcq", payload, CFG), validation_status="validated")
    tpayload, tkey = {"source_vi": "Tôi có một quả táo."}, {"reference": "I have an apple.", "rubric": ["an"]}
    tr = Exercise(language_code="en", level_code="A1", exercise_type="translate_vi_en", document_id="gram-en-a1-articles-003", topic="articles",
                  error_type="article", prompt_payload=tpayload, answer_key=tkey, explanation="e",
                  content_hash=content_hash("en", "translate_vi_en", tpayload, CFG), validation_status="validated")
    db_session.add_all([mcq, tr])
    db_session.flush()
    return provider, mcq, tr


def chat(client, headers, content, **extra):
    sid = client.post("/api/v1/chat/sessions", headers=headers).json()["session_id"]
    return client.post(f"/api/v1/chat/sessions/{sid}/messages", headers=headers, json={"content": content} | extra)


def submit(client, headers, ex, text):
    return client.post(f"/api/v1/exercises/{ex.exercise_id}/attempts", headers=headers, json={"answer": {"text": text}})


def test_learner_context_is_own_data_bounded_and_switchable(client, register_and_login, setup, monkeypatch):
    provider, mcq, _ = setup
    alice = register_and_login("alice@example.com")
    bob = register_and_login("bob@example.com")
    submit(client, alice, mcq, "a")  # Alice sai mạo từ → chủ đề yếu + lỗi gần đây
    assert chat(client, alice, "Hello", rag_mode="llm_only").status_code == 200
    prompt = provider.calls[-1].request.system_prompt
    block = prompt.split("Learner profile")[1]
    assert "A, an, and the" in block and "Mạo từ" in block and "Level: A1" in block
    assert len("Learner profile" + block) <= LEARNER_CONTEXT_MAX_CHARS + 2
    chat(client, bob, "Hello", rag_mode="hybrid")
    bob_block = provider.calls[-1].request.system_prompt.split("Learner profile")[1]
    assert "Mạo từ" not in bob_block and "none yet" in bob_block  # không có dữ liệu của Alice
    settings = get_settings().model_copy(update={"learner_context_in_tutor": False})
    monkeypatch.setattr("app.services.chat.get_settings", lambda: settings)
    chat(client, alice, "Hello", rag_mode="llm_only")
    assert "Learner profile" not in provider.calls[-1].request.system_prompt


def test_explain_my_attempt_uses_own_graded_attempt_and_source_lesson(client, register_and_login, setup):
    provider, mcq, _ = setup
    alice = register_and_login("alice@example.com")
    attempt = submit(client, alice, mcq, "a").json()
    response = chat(client, alice, "Vì sao tớ sai?", rag_mode="hybrid", attempt_id=attempt["attempt_id"])
    assert response.status_code == 200
    a = response.json()["assistant_message"]
    assert [s["document_id"] for s in a["sources"]] == ["gram-en-a1-articles-003"]  # đúng bài học nguồn
    prompt = provider.calls[-1].request.system_prompt
    block = prompt.split("<<<BAI_LAM_NGUOI_HOC>>>")[-1].split("<<<HET_BAI_LAM_NGUOI_HOC>>>")[0]
    assert "Learner's answer: a" in block and "Correct answer(s): an" in block and "Result: incorrect" in block
    assert "Vì sao tớ sai?" not in prompt  # câu hỏi người học vẫn chỉ ở danh sách tin
    assert chat(client, alice, "Giải thích", rag_mode="llm_only", attempt_id=attempt["attempt_id"]).status_code == 200


def test_explain_attempt_rejects_other_users_and_pending(client, register_and_login, setup):
    provider, mcq, tr = setup
    alice = register_and_login("alice@example.com")
    bob = register_and_login("bob@example.com")
    attempt_id = submit(client, alice, mcq, "a").json()["attempt_id"]
    stolen = chat(client, bob, "Giải thích", attempt_id=attempt_id)
    assert stolen.status_code == 404 and stolen.json()["error"]["code"] == "exercise_attempt_not_found"
    provider.queue(Fail(LLMTimeoutError()))
    pending_id = submit(client, alice, tr, "I have an apple.").json()["error"]["details"][0]["attempt_id"]
    calls = len(provider.calls)
    pending = chat(client, alice, "Giải thích", attempt_id=pending_id)
    assert pending.status_code == 409 and pending.json()["error"]["code"] == "attempt_not_graded"
    assert len(provider.calls) == calls and "an apple" not in pending.text  # không gọi LLM, không lộ đáp án
