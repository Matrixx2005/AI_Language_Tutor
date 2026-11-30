"""E2E Tuần 6A qua HTTP (DB test, FakeLLM, Qdrant :memory:): placement → trình độ → /next có lý do → làm đúng/sai (quy tắc + LLM giả)
→ lịch ôn → /review/due → ôn đúng → lên hộp → /dashboard khớp → hỏi gia sư với attempt_id → không lộ đáp án trước khi chấm."""
import json
from datetime import datetime, timedelta, timezone

import pytest
from qdrant_client import QdrantClient
from sqlalchemy import select

from app.api.deps import get_llm, get_retriever_for
from app.api.routes.exercises import get_grader_llm
from app.core.config import get_settings
from app.core.languages import get_language_config
from app.exercises.validators import content_hash
from app.llm.errors import LLMTimeoutError
from app.llm.fake import Fail, FakeLLM, Reply
from app.llm.service import LLMService
from app.models import Exercise, Question, ReviewItem
from app.retrieval.corpus import corpus_chunks
from app.retrieval.dense import DenseRetriever
from app.retrieval.embedder import HashingEmbedder
from app.retrieval.service import build_retriever
from app.services.question_bank import load_questions, read_placement_file

CFG = get_language_config("en")
API = "/api/v1"
FORBIDDEN = {"answer_key", "accepted", "reference", "rubric", "explanation", "correct_answers"}


def keys_deep(value) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in keys_deep(v)}
    if isinstance(value, list):
        return {k for v in value for k in keys_deep(v)}
    return set()


@pytest.fixture
def world(client, db_session):
    load_questions(db_session, read_placement_file(), "placement_v1")
    bank = {}
    specs = [("mcq", "A2", "gram-en-a2-past-simple-006", "tense_form", {"question": "Yesterday I ___ home.", "options": ["go", "went", "gone", "going"]}, {"answer": "went"}),
             ("cloze", "A2", "gram-en-a2-past-simple-006", "tense_form", {"sentence": "She ___ to Hue last year."}, {"accepted": ["went"]}),
             ("translate_vi_en", "A2", "gram-en-a2-past-simple-006", "tense_form", {"source_vi": "Hôm qua tôi đã đi chợ."},
              {"reference": "I went to the market yesterday.", "rubric": ["quá khứ đơn went"]})]
    for t, lvl, doc, et, payload, key in specs:
        ex = Exercise(language_code="en", level_code=lvl, exercise_type=t, document_id=doc, topic="past simple", error_type=et,
                      prompt_payload=payload, answer_key=key, explanation="Quá khứ của go là went.",
                      content_hash=content_hash("en", t, payload, CFG), validation_status="validated")
        db_session.add(ex)
        bank[t] = ex
    db_session.flush()
    dense = DenseRetriever(QdrantClient(":memory:"), HashingEmbedder(dim=64))
    dense.index(corpus_chunks("en", include_keywords=False), "en")
    client.app.dependency_overrides[get_retriever_for] = lambda: (lambda mode: build_retriever(mode, get_settings(), dense=dense))
    provider = FakeLLM(default=Reply("Giải thích [1]."))
    service = LLMService(provider, model="fake-model", max_retries=0, sleep=lambda _: None)
    client.app.dependency_overrides[get_llm] = lambda: service
    client.app.dependency_overrides[get_grader_llm] = lambda: service
    return bank, provider


def test_week6_learning_loop_end_to_end(client, register_and_login, world, db_session):
    bank, provider = world
    h = register_and_login("e2e6@example.com")
    # Placement → đúng 12/30 → A2 → áp dụng
    attempt = client.post(f"{API}/placement/attempts", headers=h).json()
    rows = {str(q.question_id): q for q in db_session.scalars(select(Question))}
    answers = {q["question_id"]: (rows[q["question_id"]].correct_answer if i < 12 else next(o for o in rows[q["question_id"]].options
               if o != rows[q["question_id"]].correct_answer)) for i, q in enumerate(attempt["questions"])}
    assert client.post(f"{API}/placement/attempts/{attempt['attempt_id']}/submit", headers=h, json={"answers": answers}).json()["result"]["suggested_level_code"] == "A2"
    assert client.post(f"{API}/placement/attempts/{attempt['attempt_id']}/apply", headers=h).json()["current_level_code"] == "A2"

    nxt = client.get(f"{API}/exercises/next", headers=h).json()
    assert nxt["reason"]["code"] in {"new_topic", "weak_topic", "practice"} and not (keys_deep(nxt) & FORBIDDEN)

    def submit(ex, text):
        return client.post(f"{API}/exercises/{ex.exercise_id}/attempts", headers=h, json={"answer": {"text": text}})

    wrong = submit(bank["mcq"], "go").json()                               # SAI (quy tắc)
    assert wrong["is_correct"] is False and wrong["solution"]["correct_answers"] == ["went"]
    assert submit(bank["cloze"], "went").json()["is_correct"] is True       # ĐÚNG (quy tắc)
    provider.queue(Reply(json.dumps({"verdict": "partially", "score": 0.5, "errors": [{"error_type": "tense_form", "span": "go", "correction": "went"}],
                                     "feedback_vi": "Gần đúng"})))
    llm = submit(bank["translate_vi_en"], "Yesterday I go to the market.").json()  # LLM chấm (giả lập)
    assert llm["graded_by"] == "llm" and llm["is_correct"] is False

    items = {str(i.exercise_id): i for i in db_session.scalars(select(ReviewItem))}
    assert set(items) == {str(bank["mcq"].exercise_id), str(bank["translate_vi_en"].exercise_id)}
    assert client.get(f"{API}/review/due", headers=h).json() == []  # đến hạn từ ngày mai
    for i in items.values():
        i.due_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db_session.flush()
    due = client.get(f"{API}/review/due", headers=h).json()
    assert len(due) == 2 and all(d["reason"]["code"] == "review_due" for d in due)
    assert submit(bank["mcq"], "went").json()["is_correct"] is True        # ôn đúng
    db_session.refresh(items[str(bank["mcq"].exercise_id)])
    assert items[str(bank["mcq"].exercise_id)].box == 2

    dash = client.get(f"{API}/dashboard", headers=h).json()
    assert dash["total_attempts"] == 4 and dash["first_attempts"] == 3 and dash["done_today"] == 4
    assert dash["accuracy_by_type"] == {"cloze": 1.0, "mcq": 0.0, "translate_vi_en": 0.0}  # lần làm đầu
    assert dash["stars"] == 1 and dash["streak_days"] == 1
    assert {e["error_type"] for e in dash["top_errors"]} == {"tense_form"} and dash["review"]["active"] == 2
    assert [m["document_id"] for m in dash["mastery"]] == ["gram-en-a2-past-simple-006"]

    # Hỏi gia sư về bài làm SAI đã chấm → ngữ cảnh có bài làm + đáp án, nguồn là bài học của bài đó.
    sid = client.post(f"{API}/chat/sessions", headers=h).json()["session_id"]
    answer = client.post(f"{API}/chat/sessions/{sid}/messages", headers=h,
                         json={"content": "Vì sao tớ sai?", "rag_mode": "hybrid", "attempt_id": wrong["attempt_id"]}).json()
    assert answer["assistant_message"]["sources"][0]["document_id"] == "gram-en-a2-past-simple-006"
    assert "Correct answer(s): went" in provider.calls[-1].request.system_prompt

    # Bài LLM lỗi → pending → không lộ đáp án (API, lịch sử, dashboard, gia sư)
    provider.queue(Fail(LLMTimeoutError()))
    pending = submit(bank["translate_vi_en"], "I went market.")
    pending_id = pending.json()["error"]["details"][0]["attempt_id"]
    hist = client.get(f"{API}/exercises/history", headers=h).json()
    assert next(a for a in hist if a["attempt_id"] == pending_id)["solution"] is None
    explain = client.post(f"{API}/chat/sessions/{sid}/messages", headers=h, json={"content": "Giải thích", "attempt_id": pending_id})
    assert explain.status_code == 409 and "went to the market" not in explain.text
