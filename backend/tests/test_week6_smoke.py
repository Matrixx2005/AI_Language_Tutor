"""Smoke test Tuần 6A với Gemini THẬT — mặc định BỎ QUA. Đặt RUN_WEEK6_SMOKE=1.

2 lời gọi trên DB TEST: (1) LLM chấm 1 bài dịch qua API → llm_usage(purpose=grading, ok) + lịch ôn + mastery;
(2) hỏi gia sư với attempt_id (hybrid, Qdrant :memory: + HashingEmbedder, không rewrite) → llm_usage(purpose=chat, ok),
nguồn = bài học của bài tập. max_retries=0, không model dự phòng. Chỉ in metadata, không in key, không in nội dung trả lời.
"""
import os

import pytest

pytestmark = pytest.mark.skipif(os.environ.get("RUN_WEEK6_SMOKE") != "1", reason="smoke Tuần 6 gọi Gemini thật; đặt RUN_WEEK6_SMOKE=1")


def test_real_grading_and_tutor_with_attempt_are_recorded(client, register_and_login, db_session):
    from qdrant_client import QdrantClient
    from sqlalchemy import select

    from app.api.deps import get_llm, get_retriever_for
    from app.api.routes.exercises import get_grader_llm
    from app.core.config import get_settings
    from app.core.languages import get_language_config
    from app.exercises.validators import content_hash
    from app.llm import build_llm_service
    from app.models import Exercise, LlmUsage, ReviewItem, TopicMastery
    from app.retrieval.corpus import corpus_chunks
    from app.retrieval.dense import DenseRetriever
    from app.retrieval.embedder import HashingEmbedder
    from app.retrieval.service import build_retriever

    settings = get_settings().model_copy(update={"llm_provider": "gemini", "llm_max_retries": 0, "llm_fallback_model_ids": ""})
    llm = build_llm_service(settings)
    dense = DenseRetriever(QdrantClient(":memory:"), HashingEmbedder(dim=64))
    dense.index(corpus_chunks("en", include_keywords=False), "en")
    client.app.dependency_overrides[get_grader_llm] = lambda: llm
    client.app.dependency_overrides[get_llm] = lambda: llm
    client.app.dependency_overrides[get_retriever_for] = lambda: (lambda mode: build_retriever(mode, get_settings(), dense=dense))

    doc = "gram-en-a2-present-perfect-011"
    payload, key = {"source_vi": "Tôi chưa bao giờ đi máy bay."}, {"reference": "I have never traveled by plane.", "rubric": ["thì hiện tại hoàn thành"]}
    ex = Exercise(language_code="en", level_code="A2", exercise_type="translate_vi_en", document_id=doc, topic="present perfect",
                  error_type="tense_form", prompt_payload=payload, answer_key=key, explanation="Dùng have never + V3.",
                  content_hash=content_hash("en", "translate_vi_en", payload, get_language_config("en")), validation_status="validated")
    db_session.add(ex)
    db_session.flush()
    headers = register_and_login("week6-smoke@example.com")

    r = client.post(f"/api/v1/exercises/{ex.exercise_id}/attempts", headers=headers, json={"answer": {"text": "I never go by plane."}})
    body = r.json()
    print(f"\n[week6-smoke grade] status={r.status_code} graded_by={body.get('graded_by')} is_correct={body.get('is_correct')} "
          f"error_types={body.get('error_types')}")
    assert r.status_code == 201 and body["graded_by"] == "llm" and body["is_correct"] is False
    assert db_session.scalar(select(ReviewItem).where(ReviewItem.exercise_id == ex.exercise_id)).box == 1
    assert db_session.scalar(select(TopicMastery).where(TopicMastery.document_id == doc)) is not None

    sid = client.post("/api/v1/chat/sessions", headers=headers).json()["session_id"]
    chat = client.post(f"/api/v1/chat/sessions/{sid}/messages", headers=headers,
                       json={"content": "Vì sao câu của tớ chưa đúng?", "rag_mode": "hybrid", "attempt_id": body["attempt_id"]})
    msg = chat.json().get("assistant_message", {})
    print(f"[week6-smoke chat] status={chat.status_code} sources={[s['document_id'] for s in msg.get('sources', [])]} "
          f"len={len(msg.get('content', ''))}")
    assert chat.status_code in (200, 201) and msg["sources"][0]["document_id"] == doc

    usage = [(u.purpose, u.status, u.calls) for u in db_session.scalars(select(LlmUsage).order_by(LlmUsage.ts))]
    print(f"[week6-smoke llm_usage] {usage}")
    assert ("grading", "ok", 1) in usage and ("chat", "ok", 1) in usage
