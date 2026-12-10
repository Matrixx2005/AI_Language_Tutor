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
def safety_net(mod, monkeypatch, tmp_path):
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
    monkeypatch.setattr(mod, "RUNS_DIR", tmp_path / "gemini_runs")  # không ghi nhật ký vào docs/ khi test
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
        with test_engine.connect() as conn:
            before = set(conn.execute(sqlalchemy.text("SELECT usage_id FROM llm_usage")).scalars())
        try:
            rc = mod.main(["--db", "ai_language_tutor_test", "--i-know-real-gemini", "--scenario", "ordering_food", *extra])
        finally:
            # Script commit thật vào DB test: xóa ĐÚNG các dòng sổ mới phát sinh (kể cả dòng lỗi không có model_id),
            # nếu không các test đếm hạn mức sẽ đỏ.
            with test_engine.begin() as conn:
                for row_id in set(conn.execute(sqlalchemy.text("SELECT usage_id FROM llm_usage")).scalars()) - before:
                    conn.execute(sqlalchemy.text("DELETE FROM llm_usage WHERE usage_id = :i"), {"i": row_id})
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


# ---------- H4: nhật ký JSONL ----------

FIELDS = {"run", "scenario", "age_group", "user_ref", "session_ref", "turn", "learner", "reply", "action", "llm_calls", "corrections",
          "explain_vi", "model_id", "started_at", "finished_at"}
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.\w+")
KEY_RE = re.compile(r"AIza[\w-]{10,}|sk-[\w-]{10,}")
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)


def _records(mod):
    files = sorted(mod.RUNS_DIR.glob("*.jsonl"))
    assert len(files) == 1, files
    text = files[0].read_text(encoding="utf-8")
    return files[0], text, [json.loads(line) for line in text.splitlines()]


def test_jsonl_has_every_field_for_every_turn(mod, run_tool):
    fix = {"wrong": "a apple juice", "right": "an apple juice", "code": "article", "explain_vi": "Dùng an trước nguyên âm."}
    replies = [j("An apple juice, great! What size would you like?", [fix]), j("No question here."),
               j("It is ten dollars. Do you want them hot or mild?"), j("Sure! Would you like some fruit?"),
               j("Here it is. Will you pay by cash or card?")]
    rc, _, _ = run_tool(replies, "--budget", "8")
    assert rc == 0
    path, _, rows = _records(mod)
    assert re.fullmatch(r"teacher_\d{8}T\d{6}Z\.jsonl", path.name)
    assert [r["turn"] for r in rows] == [1, 2, 3, 4]
    for r in rows:
        assert FIELDS <= set(r), FIELDS - set(r)
        assert r["scenario"] == "ordering_food" and r["model_id"] == MODEL and r["run"] == path.stem
        assert r["learner"] in mod.PLAN[1][2] and r["reply"]
        assert r["started_at"] <= r["finished_at"]
        assert re.fullmatch(r"[0-9a-f]{8}", r["user_ref"]) and re.fullmatch(r"[0-9a-f]{8}", r["session_ref"])
    assert rows[0]["action"] == "ok" and rows[0]["llm_calls"] == 1
    assert rows[0]["corrections"] == [fix] and rows[0]["explain_vi"] == ["Dùng an trước nguyên âm."]
    assert rows[1]["llm_calls"] == 2 and rows[1]["action"] == "regen"


def test_jsonl_records_provider_errors_without_reply(mod, run_tool):
    rc, provider, _ = run_tool([j("Nice! What size would you like?")], "--budget", "1")  # hết ngân sách từ lượt 2
    assert rc == 0 and len(provider.calls) == 1
    _, _, rows = _records(mod)
    assert [r["action"] for r in rows] == ["ok", "error", "error", "error"]
    assert all(r["reply"] is None and r["error_code"] and r["llm_calls"] == 0 for r in rows[1:])


def test_jsonl_never_contains_email_api_key_or_real_user_id(mod, run_tool, monkeypatch):
    key = "AIza" + "B" * 35
    secret = f"My email is real.person@example.com and key {key}, id 0b8f3c1e-1111-4222-8333-123456789abc"
    monkeypatch.setattr(mod, "PLAN", (("adult", "ordering_food", (secret, "rice")),))
    seen: list[str] = []
    from app.services import teacher as svc

    real = svc.create_session

    def _spy(db, user, *args, **kw):
        seen.append(str(user.user_id))
        out = real(db, user, *args, **kw)
        seen.append(out["session_id"])
        return out

    monkeypatch.setattr(svc, "create_session", _spy)
    rc, _, _ = run_tool([j(f"You said {secret}. What size would you like?")], "--budget", "4")
    assert rc == 0 and len(seen) == 2
    _, text, rows = _records(mod)
    assert len(rows) == 2
    assert not EMAIL_RE.search(text) and not KEY_RE.search(text) and not UUID_RE.search(text)
    for real_id in seen:
        assert real_id not in text and real_id.split("-")[0] not in text


def test_scrub_masks_nested_values(mod):
    out = mod.scrub({"a": ["x@y.com", {"b": "sk-" + "c" * 20}], "n": 3, "t": "Giữ nguyên tiếng Việt 10:30"})
    assert out == {"a": ["[email]", {"b": "[key]"}], "n": 3, "t": "Giữ nguyên tiếng Việt 10:30"}


def test_dry_run_and_refusals_write_no_file(mod):
    assert mod.main(["--db", "ai_language_tutor_mig_copy", "--dry-run"]) == 0
    assert mod.main(["--db", "ai_language_tutor_mig_copy", "--dry-run", "--i-know-real-gemini"]) == 0
    assert mod.main(["--db", "ai_language_tutor", "--i-know-real-gemini"]) == 2
    assert not mod.RUNS_DIR.exists()


def test_two_runs_in_the_same_second_do_not_overwrite(mod, tmp_path):
    from datetime import datetime, timezone

    now = datetime(2026, 12, 10, 1, 2, 3, tzinfo=timezone.utc)
    logs = [mod.RunLog(tmp_path / "r", now) for _ in range(3)]
    for n, log in enumerate(logs):
        log.write(n=n)
        log.close()
    assert [log.path.name for log in logs] == ["teacher_20261210T010203Z.jsonl", "teacher_20261210T010203Z_2.jsonl",
                                               "teacher_20261210T010203Z_3.jsonl"]
    assert [json.loads(log.path.read_text(encoding="utf-8"))["n"] for log in logs] == [0, 1, 2]
