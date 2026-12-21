"""Tuần 15 (Phần C — sau đăng ký): độ chắc chắn của mastery + điều kiện lên cấp theo số lần làm mỗi chủ đề. 0 LLM."""
from __future__ import annotations

import math

import pytest
import yaml

from app.core import languages as lang_mod
from app.core.languages import UnknownLanguageError, get_language_config
from app.learning import mastery as m

CFG = get_language_config("en").learning
LEVELS = ("A1", "A2", "B1")


def test_confidence_values():
    assert m.confidence(0, 3) == 0.0
    assert m.confidence(1, 3) == pytest.approx(0.25)
    assert m.confidence(3, 3) == pytest.approx(0.5)
    assert m.confidence(9, 3) == pytest.approx(0.75)
    vals = [m.confidence(n, 3) for n in range(50)]
    assert vals == sorted(vals) and all(0 <= v < 1 for v in vals)  # tăng dần, không bao giờ tới 1


@pytest.mark.parametrize("k", [0, -1, math.inf, math.nan, "3", None, True])
def test_confidence_rejects_invalid_k(k):
    with pytest.raises(ValueError):
        m.confidence(3, k)


@pytest.mark.parametrize("attempts", [-1, 1.5, "2", None, True])
def test_confidence_rejects_invalid_attempts(attempts):
    with pytest.raises(ValueError):
        m.confidence(attempts, 3)


def test_config_defaults_are_loaded_from_side_file():
    assert CFG.confidence_k == 3.0 and CFG.level_up_min_topic_attempts == 3
    raw = yaml.safe_load((lang_mod.LANGUAGES_DIR / "en_personalization.yaml").read_text(encoding="utf-8"))
    assert raw == {"mastery": {"confidence_k": 3}, "level_up": {"min_topic_attempts": 3}}


@pytest.mark.parametrize("bad", [
    {"mastery": {"confidence_k": 0}}, {"mastery": {"confidence_k": -2}}, {"mastery": {"confidence_k": "abc"}},
    {"level_up": {"min_topic_attempts": 0}}, {"level_up": {"min_topic_attempts": 2.5}}, {"level_up": {"min_topic_attempts": True}},
])
def test_invalid_personalization_file_is_rejected(tmp_path, monkeypatch, bad):
    (tmp_path / "en_personalization.yaml").write_text(yaml.safe_dump(bad), encoding="utf-8")
    monkeypatch.setattr(lang_mod, "LANGUAGES_DIR", tmp_path)
    with pytest.raises(UnknownLanguageError):
        lang_mod._apply_personalization(CFG, "en")


def test_missing_personalization_file_keeps_defaults(tmp_path, monkeypatch):
    monkeypatch.setattr(lang_mod, "LANGUAGES_DIR", tmp_path)
    cfg = lang_mod._apply_personalization(CFG, "en")
    assert cfg.confidence_k == 3.0 and cfg.level_up_min_topic_attempts == 3


def test_level_up_needs_enough_attempts_per_topic():
    # 6 chủ đề mastery cao, tổng 18 bài (≥ 15) — nhưng 1 chủ đề chỉ có 1 lần làm (đúng may mắn) → chỉ còn 5 chủ đề vững.
    topics = [m.TopicState(f"d{i}", "A1", 0.9, 4) for i in range(5)] + [m.TopicState("lucky", "A1", 0.9, 1)]
    assert sum(t.attempts for t in topics) >= CFG.level_up_min_attempts
    assert m.level_up_suggestion(topics, "A1", LEVELS, CFG) is None
    enough = topics[:5] + [m.TopicState("lucky", "A1", 0.9, 3)]
    assert m.level_up_suggestion(enough, "A1", LEVELS, CFG)["strong_topics"] == 6


def test_update_and_decay_unchanged_by_week15():
    # Hai công thức cũ giữ nguyên (ví dụ tính tay trong docs/PERSONALIZATION.md).
    assert m.update(0.3, 1.0, "mcq", CFG) == pytest.approx(0.405)
    assert m.update(0.3, 0.0, "translate_vi_en", CFG) == pytest.approx(0.21)


def test_dashboard_reports_confidence_and_getting_familiar(client, register_and_login, db_session, monkeypatch):
    from tests.test_selection_log import API, _setup

    headers, rows, _ = _setup(client, register_and_login, db_session, monkeypatch, "conf-dash@example.com", n=4)
    for i, ex in enumerate(rows):
        assert client.post(f"{API}/exercises/{ex.exercise_id}/attempts", headers=headers, json={"answer": {"text": "is"}}).status_code == 201
        (item,) = client.get(f"{API}/dashboard", headers=headers).json()["mastery"]
        n = i + 1
        assert item["attempts"] == n
        assert item["mastery_confidence"] == pytest.approx(n / (n + 3), abs=1e-4)
        assert item["getting_familiar"] is (n < 3)
        assert set(item) == {"document_id", "title", "level", "mastery", "attempts", "mastery_confidence", "getting_familiar"}
