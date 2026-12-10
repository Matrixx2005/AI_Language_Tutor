"""Tuần 13 – Lượt 5 (H3, H4): nghỉ giữa các lời gọi Gemini thật và ghi log JSONL của scripts/check_teacher_gemini.py.

Mọi test dùng FakeLLM; `build_llm_service` và `build_real_llm` bị chặn cứng nên kể cả khi đột biến cũng không gọi Gemini thật.
"""
from __future__ import annotations

import importlib
import json
import re
import sys

import pytest
import sqlalchemy

from app.core.config import PROJECT_ROOT, get_settings
from app.llm.errors import LLMQuotaExhaustedError
from app.llm.fake import FakeLLM, Reply
from app.llm.service import LLMService
from app.llm.types import ChatMessage, LLMRequest

SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
MODEL = "fake-for-l5"
REQUEST = LLMRequest(system_prompt="s", messages=(ChatMessage("user", "hi"),))


def j(reply: str, corrections=()) -> Reply:
    return Reply(json.dumps({"reply": reply, "corrections": list(corrections)}))


class FakeClock:
    """Đồng hồ giả: `sleep` và mỗi lời gọi LLM làm thời gian trôi; không chờ thật."""

    def __init__(self, call_seconds: float = 0.0):
        self.now, self.call_seconds = 100.0, call_seconds
        self.sleeps: list[float] = []
        self.calls: list[tuple[float, float]] = []  # (bắt đầu, kết thúc) của từng lời gọi

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds

    def gaps(self) -> list[float]:
        return [round(b[0] - a[1], 6) for a, b in zip(self.calls, self.calls[1:])]


class TimedLLM:
    """Bọc LLMService giả để ghi giờ bắt đầu/kết thúc từng lời gọi theo đồng hồ giả."""

    def __init__(self, inner, clock: FakeClock):
        self.inner, self.clock = inner, clock

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def generate(self, request):
        start = self.clock.now
        self.clock.now += self.clock.call_seconds
        try:
            return self.inner.generate(request)
        finally:
            self.clock.calls.append((start, self.clock.now))


@pytest.fixture
def mod():
    return importlib.import_module("check_teacher_gemini")


@pytest.fixture(autouse=True)
def safety_net(mod, monkeypatch):
    import app.llm as llm_pkg

    counts = {"llm": 0, "engine": 0}

    def _no_llm(*_a, **_k):
        counts["llm"] += 1
        raise RuntimeError("BLOCKED_REAL_LLM_INIT_IN_TEST")

    def _no_engine(*_a, **_k):
        counts["engine"] += 1
        raise RuntimeError("BLOCKED_DB_ENGINE_INIT_IN_TEST")

    monkeypatch.setattr(llm_pkg, "build_llm_service", _no_llm)
    monkeypatch.setattr(mod, "build_real_llm", _no_llm)
    monkeypatch.setattr(sqlalchemy, "create_engine", _no_engine)
    return counts


def _service(clock: FakeClock, replies):
    provider = FakeLLM(steps=list(replies), default=j("Sure! Anything else you need?"))
    return provider, TimedLLM(LLMService(provider, model=MODEL, max_retries=0, sleep=lambda _: None), clock)


def test_first_call_never_waits_and_next_calls_wait_13s_from_end_of_previous_call(mod):
    clock = FakeClock(call_seconds=5.0)
    _, svc = _service(clock, [])
    llm = mod.BudgetLLM(svc, 4, clock=clock.monotonic, sleep=clock.sleep)
    llm.generate(REQUEST)
    assert clock.sleeps == []  # lời gọi đầu tiên không nghỉ
    llm.generate(REQUEST)
    llm.generate(REQUEST)
    assert len(clock.sleeps) == 2
    assert all(gap >= 13.0 for gap in clock.gaps()), clock.gaps()


def test_pause_only_tops_up_time_already_passed_and_counts_failed_calls(mod):
    clock = FakeClock()
    llm = mod.BudgetLLM(_service(clock, [])[1], 4, clock=clock.monotonic, sleep=clock.sleep)
    llm.generate(REQUEST)
    clock.now += 10
    llm.generate(REQUEST)
    assert clock.sleeps == [pytest.approx(3.0)]
    clock.now += 60
    llm.generate(REQUEST)
    assert len(clock.sleeps) == 1  # đã quá 13 giây thì không nghỉ thêm

    class Broken:
        def generate(self, _request):
            raise RuntimeError("provider down")

    bad = mod.BudgetLLM(Broken(), 4, clock=clock.monotonic, sleep=clock.sleep)
    for _ in range(2):
        with pytest.raises(RuntimeError):
            bad.generate(REQUEST)
    assert clock.sleeps[-1] == pytest.approx(13.0)  # lời gọi lỗi vẫn tính là một lời gọi


def test_pause_threshold_is_13_and_cap_8_stays(mod):
    assert mod.MIN_PAUSE_SECONDS == 13.0 and mod.MAX_BUDGET == 8
    with pytest.raises(ValueError):
        mod.BudgetLLM(object(), 4, pause=12.9)
    with pytest.raises(ValueError):
        mod.BudgetLLM(object(), 9)
    clock = FakeClock()
    provider, svc = _service(clock, [])
    llm = mod.BudgetLLM(svc, 8, clock=clock.monotonic, sleep=clock.sleep)
    for _ in range(8):
        llm.generate(REQUEST)
    with pytest.raises(LLMQuotaExhaustedError):
        llm.generate(REQUEST)
    assert len(provider.calls) == 8 and len(clock.sleeps) == 7  # bị chặn ở trần thì không nghỉ, không gọi


def test_main_db_still_refused(mod, safety_net, monkeypatch):
    settings = get_settings().model_copy(update={"llm_provider": "gemini"})
    monkeypatch.setattr("app.core.config.get_settings", lambda: settings)
    for db in ("ai_language_tutor", mod.configured_main_db(), ""):
        assert mod.main(["--db", db, "--i-know-real-gemini", "--budget", "4"]) == 2
    assert safety_net == {"llm": 0, "engine": 0}


@pytest.fixture
def run_tool(mod, monkeypatch, test_engine):
    """Chạy trọn main() trên DB TEST với FakeLLM + đồng hồ giả; tự dọn sổ llm_usage của test."""
    def _run(replies, *extra, clock=None):
        clock = clock or FakeClock()
        provider, svc = _service(clock, replies)
        settings = get_settings().model_copy(update={"llm_provider": "gemini", "llm_model_id": MODEL})
        monkeypatch.setattr("app.core.config.get_settings", lambda: settings)
        monkeypatch.setattr(mod, "build_real_llm", lambda _s, budget: mod.BudgetLLM(
            svc, budget, clock=clock.monotonic, sleep=clock.sleep))

        def _engine(url, **_kw):
            assert url.database == "ai_language_tutor_test"
            return test_engine

        monkeypatch.setattr(sqlalchemy, "create_engine", _engine)
        monkeypatch.setattr(test_engine, "dispose", lambda: None)
        try:
            rc = mod.main(["--db", "ai_language_tutor_test", "--i-know-real-gemini", "--scenario", "ordering_food", *extra])
        finally:
            with test_engine.begin() as conn:
                conn.execute(sqlalchemy.text("DELETE FROM llm_usage WHERE model_id = :m"), {"m": MODEL})
        return rc, provider, clock
    return _run


def test_regen_inside_one_turn_also_waits_13_seconds(run_tool):
    replies = [j("Great choice."),  # không có câu hỏi → sinh lại ngay trong lượt 1
               j("Great choice! What size would you like?"),
               j("Chicken noodles noted! Do you want them hot or mild?"),
               j("Ten dollars, please. Would you like some fruit?")]
    rc, provider, clock = run_tool(replies, "--budget", "4", clock=FakeClock(call_seconds=2.0))
    assert rc == 0 and len(provider.calls) == 4
    assert "had no question" in provider.calls[1].request.system_prompt  # lời gọi 2 đúng là lần sinh lại của lượt 1
    assert len(clock.gaps()) == 3 and all(gap >= 13.0 for gap in clock.gaps()), clock.gaps()
