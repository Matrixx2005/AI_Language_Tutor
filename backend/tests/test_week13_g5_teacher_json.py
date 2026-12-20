"""Tuần 13 – Lượt 4 (G5): Giáo viên ảo dùng lần sinh lại duy nhất cho JSON hỏng, giải thích có dấu, mô tả mã lỗi (FakeLLM)."""
from __future__ import annotations

import json
import logging
import uuid

import pytest
from sqlalchemy import func, select

from app.api.deps import get_llm
from app.core.config import get_settings
from app.core.languages import get_language_config
from app.core.limits import AppLimits
from app.learning.error_hints import get_error_hint
from app.llm.fake import FakeLLM, Reply
from app.llm.service import LLMService
from app.models import ErrorEvent, LearnerProfile, LlmUsage, TeacherSession, User
from app.teacher import logic

API = "/api/v1/teacher"


def jr(reply: str, corrections=()) -> Reply:
    return Reply(json.dumps({"reply": reply, "corrections": list(corrections)}, ensure_ascii=False))


@pytest.fixture
def fake(client):
    provider = FakeLLM(default=jr("Sure! What else would you like?"), consumes_quota=True)
    service = LLMService(provider, model="fake-g5", max_retries=0, sleep=lambda _: None)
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


def _start_session(client, db_session, register_and_login, teacher_on, email: str, age: str = "adult", scenario: str = "ordering_food"):
    teacher_on()
    h = register_and_login(email, age_group=age)
    user = db_session.scalar(select(User).where(User.email == email))
    r = client.post(f"{API}/sessions", headers=h, json={"scenario_id": scenario})
    assert r.status_code == 201, r.text
    return h, r.json()["session_id"], user.user_id


def test_broken_json_first_valid_second_recovers_corrections_in_two_calls(
    client, db_session, register_and_login, fake, teacher_on, caplog
):
    """Mô phỏng đúng ca Gọi món 1 ở L3-4: lần 1 JSON bị cắt nhưng reply cứu được vẫn có câu hỏi cuối '?' →
    G5 vẫn phải nhận diện structured=False (json_broken) và sinh lại đúng 1 lần để cứu corrections."""
    caplog.set_level(logging.INFO, logger="app.teacher")
    h, sid, uid = _start_session(client, db_session, register_and_login, teacher_on, "g5-recover@example.com")

    broken_with_question = Reply(
        '{"reply": "Apple juice is cold! What size would you like?", "corrections": [{"wrong": "a apple',
        truncated=True,
    )
    recovered = jr(
        'Oh, you would like an apple juice and two bowls of noodles! "Can I have a large juice, please?" What size would you like?',
        [
            {"wrong": "a apple", "right": "an apple", "code": "article", "explain_vi": "Dùng an trước nguyên âm như apple."},
            {"wrong": "two noodle", "right": "two bowls of noodles", "code": "plural_countable", "explain_vi": "Sau số hai, danh từ đếm được cần ở dạng số nhiều."},
        ],
    )
    fake.queue(broken_with_question, recovered, jr("Should never be called 3rd time?"))

    secret_msg = "I want a apple juice and two noodle"
    resp = client.post(f"{API}/sessions/{sid}/turn", headers=h, json={"content": secret_msg})
    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert len(fake.calls) == 2
    assert body["structured"] is True
    assert body["question_check"] == "regen"
    assert body["regen_reason"] == "json_broken"
    assert [c["code"] for c in body["corrections"]] == ["article", "plural_countable"]
    assert "invalid or incomplete JSON" in fake.calls[1].request.system_prompt

    # ErrorEvent chỉ ghi cho lời gọi cuối (2 lỗi → 2 dòng, không nhân đôi)
    err_count = db_session.scalar(select(func.count()).select_from(ErrorEvent).where(ErrorEvent.user_id == uid))
    assert err_count == 2
    assert db_session.get(TeacherSession, uuid.UUID(sid)).error_events_added == 2

    # Log nội bộ có lý do json_broken và KHÔNG ghi nội dung tin nhắn người học
    assert "reason=json_broken" in caplog.text
    assert secret_msg not in caplog.text


def test_broken_json_on_both_calls_uses_safe_plain_fallback_without_json_leak_or_third_call(
    client, db_session, register_and_login, fake, teacher_on
):
    h, sid, uid = _start_session(client, db_session, register_and_login, teacher_on, "g5-both-broken@example.com")
    fake.queue(
        Reply('{"reply": "Apple juice is nice.", "corrections": [{"wrong": "a apple"'),
        Reply('{"reply": "Apple juice is sweet! What size?", "corrections": [{"wrong": "a apple"'),
        jr("Third call must never happen?"),
    )
    resp = client.post(f"{API}/sessions/{sid}/turn", headers=h, json={"content": "I want a apple"})
    assert resp.status_code == 200
    body = resp.json()

    assert len(fake.calls) == 2
    assert body["structured"] is False
    assert body["question_check"] == "fallback"
    assert body["corrections"] == []
    assert logic.question_count(body["reply"]) == 1
    for bad in ("{", "}", "[", "]", '"reply"', '"corrections"', '"wrong"'):
        assert bad not in body["reply"]
    assert db_session.scalar(select(func.count()).select_from(ErrorEvent).where(ErrorEvent.user_id == uid)) == 0


def test_both_broken_json_and_missing_question_uses_single_combined_regen(
    client, db_session, register_and_login, fake, teacher_on, caplog
):
    caplog.set_level(logging.INFO, logger="app.teacher")
    h, sid, uid = _start_session(client, db_session, register_and_login, teacher_on, "g5-combined@example.com")
    # Lần 1 vừa JSON hỏng vừa không có câu hỏi
    fake.queue(
        Reply('{"reply": "Chicken noodles are very tasty.", "corrections": [{"wrong": "x"'),
        jr(
            "Chicken noodles are very tasty! Would you like anything to drink?",
            [{"wrong": "How much it cost", "right": "How much does it cost", "code": "missing_be_auxiliary",
              "explain_vi": "Thêm trợ động từ does vào câu hỏi với động từ thường."}],
        ),
        jr("Third call must never happen?"),
    )
    resp = client.post(f"{API}/sessions/{sid}/turn", headers=h, json={"content": "How much it cost?"})
    assert resp.status_code == 200
    body = resp.json()

    assert len(fake.calls) == 2
    assert body["regen_reason"] == "both"
    assert body["question_check"] == "regen"
    regen_prompt = fake.calls[1].request.system_prompt
    assert "had no question" in regen_prompt and "invalid/incomplete JSON" in regen_prompt
    assert "reason=both" in caplog.text
    assert db_session.scalar(select(func.count()).select_from(ErrorEvent).where(ErrorEvent.user_id == uid)) == 1


def test_unaccented_explain_fallback_unknown_code_dropped_and_no_duplicate_error_events_on_regen(
    client, db_session, register_and_login, fake, teacher_on, monkeypatch
):
    monkeypatch.setattr("app.services.teacher.get_visible_error_hint", get_error_hint)  # coi như gợi ý đã duyệt
    h, sid, uid = _start_session(client, db_session, register_and_login, teacher_on, "g5-explain@example.com")
    # Lần 1: JSON hợp lệ có 1 sửa lỗi nhưng thiếu câu hỏi (question_check) → sinh lại lần 2 có 1 mã hợp lệ (không dấu) + 1 mã lạ
    fake.queue(
        jr("It is ten dollars.", [
            {"wrong": "How much it cost", "right": "How much does it cost", "code": "missing_be_auxiliary",
             "explain_vi": "Thêm trợ động từ does."},
        ]),
        jr("It is ten dollars. Would you like to pay by cash or card?", [
            {"wrong": "How much it cost", "right": "How much does it cost", "code": "missing_be_auxiliary",
             "explain_vi": "Them tu does vao cau hoi voi dong tu thuong."},
            {"wrong": "a bill", "right": "the bill", "code": "invented_code_xyz",
             "explain_vi": "Dùng the bill."},
        ]),
    )
    resp = client.post(f"{API}/sessions/{sid}/turn", headers=h, json={"content": "How much it cost?"})
    assert resp.status_code == 200
    body = resp.json()

    assert len(fake.calls) == 2
    assert body["regen_reason"] == "question_check"
    assert len(body["corrections"]) == 1
    corr = body["corrections"][0]
    assert corr["code"] == "missing_be_auxiliary"
    # Không dấu → phải được thay bằng gợi ý có dấu chuẩn từ error_hints
    assert corr["explain_vi"] == get_error_hint("missing_be_auxiliary").hint_l2_vi
    assert logic.usable_explain_vi(corr["explain_vi"]) != ""
    # Không ghi ErrorEvent ở lần 1 rồi ghi thêm ở lần 2 (tổng đúng 1 dòng)
    assert db_session.scalar(select(func.count()).select_from(ErrorEvent).where(ErrorEvent.user_id == uid)) == 1


@pytest.mark.parametrize("age", ["adult", "child"])
def test_teacher_prompts_include_diacritics_rule_and_taxonomy_code_descriptions(
    client, db_session, register_and_login, fake, teacher_on, age: str
):
    h, sid, _ = _start_session(client, db_session, register_and_login, teacher_on, f"g5-prompt-{age}@example.com", age=age)
    client.post(f"{API}/sessions/{sid}/turn", headers=h, json={"content": "Hello"})
    sys_prompt = fake.calls[-1].request.system_prompt
    assert "explain_vi must be written in Vietnamese WITH diacritics" in sys_prompt
    cfg = get_language_config("en")
    for err in cfg.error_taxonomy:
        assert f"{err.id} ({err.name_vi})" in sys_prompt
