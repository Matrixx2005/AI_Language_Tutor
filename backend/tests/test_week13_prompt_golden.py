"""Tuần 13 (A2): PERSONALIZED_CONTEXT=false → system prompt gia sư GIỐNG TỪNG KÝ TỰ so với trước khi thêm thẻ ngữ cảnh.

Golden `golden/week13_chat_prompt_flag_off.json` được chụp ở commit 77b86fe (TRƯỚC khi sửa chat.py) bằng:
  UPDATE_GOLDEN=1 python -m pytest backend/tests/test_week13_prompt_golden.py
Không cập nhật golden sau khi đã sửa chat.py — lệch nghĩa là hành vi cờ tắt đã đổi.
"""
import json
import os
import re
from pathlib import Path

import pytest

from app.api.deps import get_llm
from app.api.routes.exercises import get_grader_llm
from app.core.config import get_settings
from app.core.languages import get_language_config
from app.exercises.validators import content_hash
from app.llm.fake import FakeLLM, Reply
from app.llm.service import LLMService
from app.models import Exercise, LearnerProfile, User

GOLDEN = Path(__file__).parent / "golden" / "week13_chat_prompt_flag_off.json"
CANARY_LINE = re.compile(r"\n<!-- internal:[^>]*-->$")
CFG = get_language_config("en")
CASES = [  # (tên, tutor_prompt_version, learner_context_in_tutor, age_group)
    ("v1_ctx_adult", "v1", True, "adult"),
    ("v1_noctx_adult", "v1", False, "adult"),
    ("v2_ctx_adult", "product_v2", True, "adult"),
    ("v2_ctx_child", "product_v2", True, "child"),
]


@pytest.fixture
def provider(client, db_session):
    fake = FakeLLM(default=Reply("OK."))
    service = LLMService(fake, model="fake-model", max_retries=0, sleep=lambda _: None)
    client.app.dependency_overrides[get_llm] = lambda: service
    client.app.dependency_overrides[get_grader_llm] = lambda: service
    payload, key = {"question": "I have ___ apple.", "options": ["a", "an", "the", "some"]}, {"answer": "an"}
    ex = Exercise(language_code="en", level_code="A1", exercise_type="mcq", document_id="gram-en-a1-articles-003", topic="articles",
                  error_type="article", prompt_payload=payload, answer_key=key, explanation="Dùng an trước nguyên âm.",
                  content_hash=content_hash("en", "mcq", payload, CFG), validation_status="validated")
    db_session.add(ex)
    db_session.flush()
    return fake, ex


def _capture(client, db_session, register_and_login, monkeypatch, fake, ex, version, ctx, age, **extra):
    settings = get_settings().model_copy(update={"tutor_prompt_version": version, "learner_context_in_tutor": ctx, **extra})
    monkeypatch.setattr("app.services.chat.get_settings", lambda: settings)
    email = f"golden-{version}-{ctx}-{age}@example.com".lower().replace("_", "-")
    headers = register_and_login(email)
    user = db_session.query(User).filter(User.email == email).one()
    profile = db_session.get(LearnerProfile, user.user_id)
    profile.age_group = age
    db_session.flush()
    assert client.post(f"/api/v1/exercises/{ex.exercise_id}/attempts", headers=headers, json={"answer": {"text": "a"}}).status_code in (200, 201)
    sid = client.post("/api/v1/chat/sessions", headers=headers).json()["session_id"]
    r = client.post(f"/api/v1/chat/sessions/{sid}/messages", headers=headers, json={"content": "Hello", "rag_mode": "llm_only"})
    assert r.status_code == 200, r.text
    return CANARY_LINE.sub("", fake.calls[-1].request.system_prompt)


@pytest.mark.parametrize(("name", "version", "ctx", "age"), CASES)
def test_flag_off_prompt_identical_to_before(client, db_session, register_and_login, monkeypatch, provider, name, version, ctx, age):
    fake, ex = provider
    extra = {} if os.environ.get("UPDATE_GOLDEN") else {"personalized_context": False}
    prompt = _capture(client, db_session, register_and_login, monkeypatch, fake, ex, version, ctx, age, **extra)
    if os.environ.get("UPDATE_GOLDEN"):
        data = json.loads(GOLDEN.read_text(encoding="utf-8")) if GOLDEN.exists() else {}
        data[name] = prompt
        GOLDEN.parent.mkdir(exist_ok=True)
        GOLDEN.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        pytest.skip("đã ghi golden")
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    assert prompt == golden[name]
