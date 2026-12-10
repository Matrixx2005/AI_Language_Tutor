"""Tuần 13 – Lượt 4 (G1): kiểm thử chốt chặn DB chính fail-closed cho script gọi Gemini thật.

MỌI test trong file này luôn bọc `autouse` chặn cứng `app.llm.build_llm_service`, `check_teacher_gemini.build_real_llm`
và `sqlalchemy.create_engine` để KỂ CẢ KHI ĐỘT BIẾN BỎ CHỐT CHẶN (mutation testing), script cũng tuyệt đối không bao giờ
khởi tạo Gemini thật hay chạm tới DB chính.
"""
from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

import pytest
import sqlalchemy

from app.core.config import PROJECT_ROOT, get_settings
from app.llm.errors import LLMQuotaExhaustedError
from app.llm.fake import FakeLLM, Reply
from app.llm.service import LLMService

SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


def _load_script(name: str):
    return importlib.import_module(name)


@pytest.fixture(autouse=True)
def block_real_llm_and_db_by_default(monkeypatch, tmp_path):
    """Lưới an toàn tuyệt đối khi chạy test và mutation: đếm và chặn mọi khởi tạo LLM thật / engine ngoài ý muốn."""
    import app.llm as llm_pkg

    mod = _load_script("check_teacher_gemini")
    counts = {"llm_init": 0, "llm_calls": 0, "engine_init": 0}

    def _forbid_llm(*_args, **_kwargs):
        counts["llm_init"] += 1
        raise RuntimeError("BLOCKED_REAL_LLM_INIT_IN_TEST")

    def _forbid_engine(*_args, **_kwargs):
        counts["engine_init"] += 1
        raise RuntimeError("BLOCKED_DB_ENGINE_INIT_IN_TEST")

    monkeypatch.setattr(llm_pkg, "build_llm_service", _forbid_llm)
    monkeypatch.setattr(mod, "build_real_llm", _forbid_llm)
    monkeypatch.setattr(mod, "RUNS_DIR", tmp_path / "gemini_runs")  # không ghi nhật ký vào docs/ khi test
    monkeypatch.setattr(sqlalchemy, "create_engine", _forbid_engine)
    return counts


def test_configured_main_db_and_copy_db_detection():
    mod = _load_script("check_teacher_gemini")
    settings = get_settings()
    actual_main = mod.configured_main_db(settings)
    assert actual_main == settings.postgres_db
    assert mod.is_main_db(actual_main) is True
    assert mod.is_main_db("ai_language_tutor") is True
    assert mod.is_main_db("") is True
    assert mod.is_main_db(None) is True
    assert mod.is_allowed_copy_db(actual_main) is False
    assert mod.is_allowed_copy_db("ai_language_tutor") is False
    assert mod.is_allowed_copy_db("") is False
    assert mod.is_allowed_copy_db("undeclared_copy_db") is False
    # DB bản sao đã khai báo và khác DB chính → hợp lệ
    for copy_db in ("ai_language_tutor_mig_copy", "ai_language_tutor_test"):
        assert copy_db != actual_main
        assert mod.is_main_db(copy_db, main_db=actual_main) is False
        assert mod.is_allowed_copy_db(copy_db, main_db=actual_main) is True
        # Nếu vì cấu hình sai mà postgres_db trùng tên bản sao thì cũng phải coi là DB chính và từ chối
        assert mod.is_allowed_copy_db(copy_db, main_db=copy_db) is False


def test_no_flags_refuses_before_any_llm_or_db_init(block_real_llm_and_db_by_default, capsys):
    mod = _load_script("check_teacher_gemini")
    rc = mod.main([])
    assert rc != 0 and rc == 2
    assert block_real_llm_and_db_by_default["llm_init"] == 0
    assert block_real_llm_and_db_by_default["engine_init"] == 0
    assert "TỪ CHỐI" in capsys.readouterr().err


def test_dry_run_never_calls_llm_and_never_bypasses_main_db_guard(block_real_llm_and_db_by_default, capsys):
    mod = _load_script("check_teacher_gemini")
    # --dry-run KHÔNG có --db hoặc trỏ vào DB chính → vẫn phải bị từ chối!
    assert mod.main(["--dry-run"]) == 2
    assert mod.main(["--db", mod.configured_main_db(), "--dry-run"]) == 2
    assert mod.main(["--db", "ai_language_tutor", "--dry-run"]) == 2
    assert block_real_llm_and_db_by_default["llm_init"] == 0

    # --dry-run trên DB bản sao hợp lệ → in kế hoạch, exit 0, 0 khởi tạo LLM/DB
    capsys.readouterr()
    assert mod.main(["--db", "ai_language_tutor_mig_copy", "--dry-run"]) == 0
    assert "Kế hoạch: 8 lượt" in capsys.readouterr().out
    assert block_real_llm_and_db_by_default["llm_init"] == 0
    assert block_real_llm_and_db_by_default["engine_init"] == 0


def test_main_db_rejected_even_with_explicit_consent_flag(block_real_llm_and_db_by_default, monkeypatch, capsys):
    mod = _load_script("check_teacher_gemini")
    real_main = mod.configured_main_db()
    # Kể cả khi môi trường có LLM_PROVIDER=gemini và có --i-know-real-gemini, DB chính vẫn bị chặn trước khi tạo LLM
    fake_gemini_settings = get_settings().model_copy(update={"llm_provider": "gemini"})
    monkeypatch.setattr("app.core.config.get_settings", lambda: fake_gemini_settings)

    assert mod.main(["--i-know-real-gemini"]) == 2
    assert mod.main(["--db", real_main, "--i-know-real-gemini"]) == 2
    assert mod.main(["--db", "ai_language_tutor", "--i-know-real-gemini"]) == 2
    assert mod.main(["--db", "unlisted_copy", "--i-know-real-gemini"]) == 2
    assert block_real_llm_and_db_by_default["llm_init"] == 0
    assert block_real_llm_and_db_by_default["engine_init"] == 0
    assert "TỪ CHỐI" in capsys.readouterr().err


def test_copy_db_without_consent_flag_rejected_before_llm_init(block_real_llm_and_db_by_default, monkeypatch):
    mod = _load_script("check_teacher_gemini")
    fake_gemini_settings = get_settings().model_copy(update={"llm_provider": "gemini"})
    monkeypatch.setattr("app.core.config.get_settings", lambda: fake_gemini_settings)

    assert mod.main(["--db", "ai_language_tutor_mig_copy"]) == 2
    assert block_real_llm_and_db_by_default["llm_init"] == 0
    assert block_real_llm_and_db_by_default["engine_init"] == 0


def test_budget_above_8_and_short_pause_rejected(block_real_llm_and_db_by_default, monkeypatch):
    mod = _load_script("check_teacher_gemini")
    fake_gemini_settings = get_settings().model_copy(update={"llm_provider": "gemini"})
    monkeypatch.setattr("app.core.config.get_settings", lambda: fake_gemini_settings)

    assert mod.main(["--db", "ai_language_tutor_mig_copy", "--i-know-real-gemini", "--budget", "9"]) == 2
    assert mod.main(["--db", "ai_language_tutor_mig_copy", "--i-know-real-gemini", "--budget", "0"]) == 2
    assert mod.main(["--db", "ai_language_tutor_mig_copy", "--i-know-real-gemini", "--pause", "12.9"]) == 2
    assert block_real_llm_and_db_by_default["llm_init"] == 0

    with pytest.raises(ValueError):
        mod.BudgetLLM(object(), 9)
    with pytest.raises(ValueError):
        mod.BudgetLLM(object(), 0)


def test_budget_llm_hard_cap_counts_all_calls_including_regen():
    mod = _load_script("check_teacher_gemini")
    provider = FakeLLM(default=Reply('{"reply":"Sure! What drink would you like?","corrections":[]}'))
    inner = LLMService(provider, model="fake-budget", max_retries=0, sleep=lambda _: None)
    wrapped = mod.BudgetLLM(inner, 4, sleep=lambda _s: None)
    for _ in range(4):
        wrapped.generate(
            __import__("app.llm.types", fromlist=["LLMRequest"]).LLMRequest(
                system_prompt="s",
                messages=(__import__("app.llm.types", fromlist=["ChatMessage"]).ChatMessage("user", "hi"),),
            )
        )
    assert wrapped.used == 4 and len(provider.calls) == 4
    with pytest.raises(LLMQuotaExhaustedError):
        wrapped.generate(
            __import__("app.llm.types", fromlist=["LLMRequest"]).LLMRequest(
                system_prompt="s",
                messages=(__import__("app.llm.types", fromlist=["ChatMessage"]).ChatMessage("user", "extra"),),
            )
        )
    assert len(provider.calls) == 4


def test_copy_db_with_consent_flag_runs_cleanly_with_patched_fake_llm(monkeypatch, test_engine, capsys):
    mod = _load_script("check_teacher_gemini")
    base = get_settings()
    fake_gemini_settings = base.model_copy(update={"llm_provider": "gemini", "llm_model_id": "fake-for-g1"})
    monkeypatch.setattr("app.core.config.get_settings", lambda: fake_gemini_settings)
    monkeypatch.setattr(mod.time, "sleep", lambda _s: None)

    init_calls: list[tuple[str, int]] = []
    replies = [
        Reply(json.dumps({"reply": "Great choice! What size would you like?", "corrections": []})),
        Reply(json.dumps({"reply": "Chicken noodles noted! Would you like anything to drink?", "corrections": []})),
        Reply(json.dumps({"reply": "That is ten dollars. Would you like any dessert?", "corrections": []})),
        Reply(json.dumps({"reply": "Here is your bill. Will you pay by cash or card?", "corrections": []})),
    ]
    fake_provider = FakeLLM(steps=replies)

    def _fake_build_real_llm(settings, budget: int):
        init_calls.append((settings.postgres_db, budget))
        svc = LLMService(fake_provider, model="fake-for-g1", max_retries=0, sleep=lambda _: None)
        return mod.BudgetLLM(svc, budget)

    created_urls: list[str] = []

    def _safe_engine(url, **_kw):
        assert url.database == "ai_language_tutor_test"
        created_urls.append(url.database)
        return test_engine

    monkeypatch.setattr(mod, "build_real_llm", _fake_build_real_llm)
    monkeypatch.setattr(sqlalchemy, "create_engine", _safe_engine)
    monkeypatch.setattr(test_engine, "dispose", lambda: None)

    try:
        rc = mod.main([
            "--db", "ai_language_tutor_test",
            "--i-know-real-gemini",
            "--scenario", "ordering_food",
            "--budget", "4",
            "--pause", "13",
        ])
    finally:
        # Script commit thật vào DB test: dọn sổ llm_usage của chính test này, nếu không các test đếm hạn mức sẽ đỏ.
        with test_engine.begin() as conn:
            conn.execute(sqlalchemy.text("DELETE FROM llm_usage WHERE model_id = 'fake-for-g1'"))
    with test_engine.connect() as conn:
        left = conn.execute(sqlalchemy.text("SELECT count(*) FROM llm_usage WHERE model_id = 'fake-for-g1'")).scalar()
    assert left == 0
    assert rc == 0
    assert init_calls == [("ai_language_tutor_test", 4)]
    assert created_urls == ["ai_language_tutor_test"]
    assert len(fake_provider.calls) == 4
    out = capsys.readouterr().out
    assert "Tổng lời gọi thật: 4/4" in out


def test_consent_flag_still_refused_when_provider_is_not_gemini(block_real_llm_and_db_by_default, monkeypatch):
    mod = _load_script("check_teacher_gemini")
    fake_settings = get_settings().model_copy(update={"llm_provider": "fake"})
    monkeypatch.setattr("app.core.config.get_settings", lambda: fake_settings)
    assert mod.main(["--db", "ai_language_tutor_mig_copy", "--i-know-real-gemini"]) == 2
    assert block_real_llm_and_db_by_default["llm_init"] == 0
    assert block_real_llm_and_db_by_default["engine_init"] == 0


@pytest.fixture
def generators(monkeypatch):
    """3 script sinh nội dung với MỌI tác dụng phụ bị chặn: kể cả khi đột biến bỏ chốt, không gọi LLM, không ghi DB,
    không ghi file (sổ ngân sách trong experiments/ là đường dẫn đóng băng)."""
    gen, packs, glosses = (_load_script(n) for n in ("generate_exercises", "build_story_packs", "build_vocab_glosses"))
    runs: list[dict] = []

    class Reached(Exception):
        """Script đã vượt qua chốt chặn."""

    def _record_run(**kw):
        runs.append(kw)
        raise Reached

    def _forbid(*_args, **_kwargs):
        raise Reached

    monkeypatch.setattr(gen, "run", _record_run)
    monkeypatch.setattr(gen, "make_llm", _forbid)
    monkeypatch.setattr(packs, "load_ngsl", _forbid)  # bước đầu tiên sau chốt chặn
    monkeypatch.setattr(glosses, "select_600_ngsl_words", _forbid)
    for mod in (packs, glosses):
        monkeypatch.setattr(mod, "_record_budget_delta", _forbid)
    return gen, packs, glosses, runs, Reached


@pytest.mark.parametrize("argv", [["--target", "main"], ["--target", "main", "--dry-run"], ["--provider", "gemini"]])
def test_generate_exercises_refuses_main_db_or_gemini_without_consent(generators, argv):
    gen, _, _, runs, _ = generators
    assert gen.main(argv) == 2
    assert runs == []


def test_generate_exercises_defaults_are_test_db_and_fake_provider(generators):
    gen, _, _, runs, reached = generators
    with pytest.raises(reached):
        gen.main([])
    assert runs[0]["target"] == "test" and runs[0]["provider"] == "fake"


def test_story_packs_and_glosses_refuse_gemini_without_consent(generators, capsys):
    _, packs, glosses, _, reached = generators
    for mod in (packs, glosses):
        assert mod.main(["--provider", "gemini"]) == 2
        assert "--i-know-real-gemini" in capsys.readouterr().err
        with pytest.raises(reached):  # có cờ thì mới đi tiếp
            mod.main(["--provider", "gemini", "--i-know-real-gemini"])
