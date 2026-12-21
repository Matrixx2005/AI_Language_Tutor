"""Tuần 16 (sau đăng ký): pilot Jev chọn bài học cho Gia sư — chia nhánh theo câu hỏi, ghi kết quả hỏi Jev, mù với người học.
0 lời gọi mạng: Jev giả bằng httpx2.MockTransport, LLM giả (FakeLLM). DB test, rollback sau mỗi test."""
from __future__ import annotations

import logging
import uuid

import httpx2
import pytest
from pydantic import SecretStr, ValidationError
from sqlalchemy import select

from app.api.deps import get_llm, get_retriever_for
from app.core.config import Settings, get_settings
from app.core.limits import AppLimits
from app.llm.errors import LLMError
from app.llm.fake import FakeLLM
from app.llm.service import LLMService
from app.models import ChatMessageRow
from app.services.tutor_pilot import assign_arm
from tests.test_jev import answer, picker

SESSIONS = "/api/v1/chat/sessions"
SALT = "muoi-pilot-thu-0123456789"


# ---------- Hàm chia nhánh (thuần) ----------


def test_split_is_deterministic_balanced_and_salted():
    ids = [uuid.UUID(int=i * 7919 + 1) for i in range(10_000)]
    arms = [assign_arm("split", i, SALT) for i in ids]
    assert arms == [assign_arm("split", i, SALT) for i in ids]  # tất định
    share = arms.count("jev") / len(arms)
    assert 0.47 < share < 0.53 and set(arms) == {"jev", "control"}
    other = [assign_arm("split", i, "muoi-khac-9876543210abc") for i in ids]
    assert sum(a != b for a, b in zip(arms, other)) > 4000  # đổi muối → đổi cách chia


def test_off_and_forced_modes():
    mid = uuid.uuid4()
    assert assign_arm("off", mid, SALT) is None
    assert assign_arm("jev", mid, "") == "jev" and assign_arm("control", mid, "") == "control"
    with pytest.raises(ValueError):
        assign_arm("bat", mid, SALT)


def test_split_requires_a_salt():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, tutor_pilot_jev="split")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, tutor_pilot_jev="split", tutor_pilot_salt="ngan")
    assert Settings(_env_file=None, tutor_pilot_jev="split", tutor_pilot_salt=SALT).tutor_pilot_jev == "split"
    assert Settings(_env_file=None).tutor_pilot_jev == "off"  # mặc định: không có pilot


def test_eval_path_always_forces_pilot_off(monkeypatch):
    from scripts import eval_freeze

    on = get_settings().model_copy(update={"tutor_pilot_jev": "split", "tutor_pilot_salt": SecretStr(SALT)})
    monkeypatch.setattr("app.core.config.get_settings", lambda: on)
    assert eval_freeze.eval_settings().tutor_pilot_jev == "off"


# ---------- Luồng Gia sư ----------


class BrokenLLM(FakeLLM):
    def generate(self, request, *, model, timeout_seconds):
        raise LLMError("hết giờ")


@pytest.fixture
def tutor(client, register_and_login, db_session, monkeypatch):
    """Gia sư với máy tự chọn RAG, LLM giả, Jev giả; retriever cũ luôn hỏng để thấy rõ khi nào đường cũ được dùng."""
    state = {"seen": [], "old": [], "reply": answer(), "mode": "off", "llm": FakeLLM()}

    def broken(mode):
        state["old"].append(mode)
        raise RuntimeError("Qdrant tắt")

    def settings():
        return get_settings().model_copy(update={
            "rag_mode": "hybrid", "llm_provider": "gemini", "tutor_v2_enabled": True,
            "tutor_pilot_jev": state["mode"], "tutor_pilot_salt": SecretStr(SALT)})

    monkeypatch.setattr("app.services.chat.get_settings", settings)
    monkeypatch.setattr("app.services.chat.get_lesson_picker", lambda: picker(state["reply"], state["seen"]))
    client.app.dependency_overrides[get_retriever_for] = lambda: broken
    client.app.state.limits = AppLimits(get_settings().model_copy(update={"chat_user_per_minute": 1000, "chat_user_per_day": 1000}))
    client.app.dependency_overrides[get_llm] = lambda: LLMService(state["llm"], model="fake", max_retries=0, sleep=lambda _: None)

    def start(age_group="adult"):
        h = register_and_login(f"pilot-{uuid.uuid4().hex[:8]}@example.com", age_group=age_group)
        return h, client.post(SESSIONS, headers=h).json()["session_id"]

    def ask(h, sid, content="Khi nào dùng an?", expect=200, **body):
        r = client.post(f"{SESSIONS}/{sid}/messages", headers=h, json={"content": content, **body})
        assert expect is None or r.status_code == expect, r.text
        return r

    def rows(sid):
        db_session.expire_all()
        return list(db_session.scalars(select(ChatMessageRow).where(ChatMessageRow.session_id == sid)
                                       .order_by(ChatMessageRow.created_at)))

    state.update(start=start, ask=ask, rows=rows)
    return state


def _assistant(rows):
    return [r for r in rows if r.role == "assistant"]


def test_flag_off_behaves_as_before_and_records_outcome(tutor):
    h, sid = tutor["start"]()
    a = tutor["ask"](h, sid).json()["assistant_message"]
    assert a["rag_mode"] == "jev" and len(tutor["seen"]) == 1 and tutor["old"] == []
    (row,) = _assistant(tutor["rows"](sid))
    assert row.pilot_arm is None and row.jev_outcome == "used"


def test_control_arm_never_asks_jev_and_uses_old_path(tutor):
    tutor["mode"] = "control"
    h, sid = tutor["start"]()
    tutor["ask"](h, sid)
    assert tutor["seen"] == [] and tutor["old"] == ["dense"]
    (row,) = _assistant(tutor["rows"](sid))
    assert (row.pilot_arm, row.jev_outcome) == ("control", "not_asked")


@pytest.mark.parametrize("reply, outcome, rag_mode, old_used", [
    (answer(), "used", "jev", False),
    (answer(covered=0.01), "empty", "llm_only", False),
    (httpx2.Response(500), "error", "llm_only", True),
    (httpx2.TimeoutException("chậm"), "error", "llm_only", True),
])
def test_jev_arm_records_each_outcome(tutor, reply, outcome, rag_mode, old_used):
    tutor["mode"], tutor["reply"] = "jev", reply
    h, sid = tutor["start"]()
    a = tutor["ask"](h, sid).json()["assistant_message"]
    (row,) = _assistant(tutor["rows"](sid))
    assert (row.pilot_arm, row.jev_outcome) == ("jev", outcome)
    assert a["rag_mode"] == rag_mode and bool(tutor["old"]) is old_used  # lỗi → vẫn quay về đường cũ như trước


def test_split_follows_the_hash_of_each_user_message(tutor):
    tutor["mode"] = "split"
    h, sid = tutor["start"]()
    for i in range(12):
        tutor["ask"](h, sid, content=f"Khi nào dùng an? ({i})")
    rows = tutor["rows"](sid)
    users, assistants = [r for r in rows if r.role == "user"], _assistant(rows)
    expected = [assign_arm("split", u.message_id, SALT) for u in users]
    assert [a.pilot_arm for a in assistants] == expected
    assert set(expected) == {"jev", "control"}  # 12 câu: xác suất cùng một nhánh ≈ 0,05%
    assert len(tutor["seen"]) == expected.count("jev")  # chỉ nhánh jev gọi Jev
    assert all(a.jev_outcome == ("used" if a.pilot_arm == "jev" else "not_asked") for a in assistants)


def test_children_and_teens_are_never_in_the_pilot(tutor):
    tutor["mode"] = "split"
    for group in ("child",):  # đăng ký chỉ cho chọn child/adult; teen cũng bị chặn bởi cùng điều kiện age_group == "adult"
        h, sid = tutor["start"](age_group=group)
        tutor["ask"](h, sid)
        (row,) = _assistant(tutor["rows"](sid))
        assert (row.pilot_arm, row.jev_outcome) == (None, "not_asked")
    assert tutor["seen"] == []


def test_ineligible_questions_are_not_assigned(tutor, monkeypatch):
    tutor["mode"] = "split"
    h, sid = tutor["start"]()
    tutor["ask"](h, sid, rag_mode="llm_only")  # người học tự chọn chế độ → máy không tự chọn, không hỏi Jev
    tutor["ask"](h, sid, content="encourage", tutor_mode="vocab")  # chế độ không cần Jev
    monkeypatch.setattr("app.services.chat.get_lesson_picker", lambda: None)  # không có key
    tutor["ask"](h, sid)
    assert all((r.pilot_arm, r.jev_outcome) == (None, "not_asked") for r in _assistant(tutor["rows"](sid)))
    assert tutor["seen"] == []


def test_learner_never_sees_the_arm(client, tutor):
    tutor["mode"] = "split"
    h, sid = tutor["start"]()
    for i in range(4):
        body = tutor["ask"](h, sid, content=f"Khi nào dùng an? {i}").text
        assert "pilot" not in body and "jev_outcome" not in body and "control" not in body
    history = client.get(f"{SESSIONS}/{sid}/messages", headers=h)
    assert history.status_code == 200 and "pilot" not in history.text and "jev_outcome" not in history.text


def test_failed_llm_turn_still_records_arm(tutor):
    tutor["mode"], tutor["llm"] = "jev", BrokenLLM()
    h, sid = tutor["start"]()
    r = tutor["ask"](h, sid, expect=None)
    assert r.status_code >= 500 or r.status_code == 429
    (row,) = _assistant(tutor["rows"](sid))
    assert row.status == "error" and (row.pilot_arm, row.jev_outcome) == ("jev", "used")  # lượt lỗi vẫn đếm được theo nhánh


def test_log_has_arm_but_no_content(tutor, caplog):
    tutor["mode"] = "jev"
    h, sid = tutor["start"]()
    with caplog.at_level(logging.INFO):
        tutor["ask"](h, sid, content="Câu rất riêng tư về an")
    assert "jev=used pilot_arm=jev" in caplog.text and "riêng tư" not in caplog.text and SALT not in caplog.text


def test_own_export_contains_arm(client, tutor):
    tutor["mode"] = "control"
    h, sid = tutor["start"]()
    tutor["ask"](h, sid)
    msgs = client.get("/api/v1/account/export", headers=h).json()["chats"][0]["messages"]
    assistant = [m for m in msgs if m["role"] == "assistant"][0]
    assert assistant["pilot_arm"] == "control" and assistant["jev_outcome"] == "not_asked"
    assert "pilot_arm" not in [m for m in msgs if m["role"] == "user"][0]
