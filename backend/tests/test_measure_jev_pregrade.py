"""Script đo ngưỡng Jev: số liệu đúng, không gọi Jev khi thiếu cờ, không in nội dung bài làm."""
import sys

import pytest

from scripts import measure_jev_pregrade as m

ROWS = [{"p": 0.97, "label": True}, {"p": 0.92, "label": False}, {"p": 0.85, "label": True},
        {"p": 0.3, "label": False}, {"p": None, "label": True}]


def test_confusion_counts_by_threshold():
    c = m.confusion(ROWS, 0.9)
    assert (c["n"], c["tp"], c["fp"], c["fn"], c["tn"]) == (4, 1, 1, 1, 1)
    assert c["precision"] == 0.5 and c["coverage"] == 0.5
    c = m.confusion(ROWS, 0.95)
    assert (c["tp"], c["fp"], c["precision"]) == (1, 0, 1.0)
    assert m.confusion(ROWS, 0.99)["precision"] is None


def test_wilson_lower_is_conservative():
    assert m.wilson_lower(0, 0) is None
    assert m.wilson_lower(10, 10) < 0.75  # 10/10 vẫn chưa đủ để tin 97%
    assert 0.95 < m.wilson_lower(990, 1000) < 0.99


def test_hash_hides_attempt_id():
    h = m.short_hash("11111111-2222-3333-4444-555555555555")
    assert len(h) == 12 and "1111" not in h


def test_no_flag_never_calls_jev(monkeypatch, capsys):
    secret = "Tôi tên là Nguyễn Văn A"
    monkeypatch.setattr(m, "load_attempts", lambda human, limit: [{"id": "x", "label": True, "source": "gemini", "source_vi": secret, "answer": secret}])
    monkeypatch.setattr("app.exercises.jev_pregrade.JevPregrader.probability", lambda *a: pytest.fail("không được gọi Jev"))
    monkeypatch.setattr(sys, "argv", ["measure_jev_pregrade.py"])
    assert m.main() == 0
    out = capsys.readouterr().out
    assert "Chưa gọi Jev" in out and secret not in out
