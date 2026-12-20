"""Chấm lại bài sai chấm bằng luật (sau đăng ký, 2026-12-20): chỉ đổi sai → đúng khi bộ chấm hiện tại nhận, xóa lỗi oan."""
from contextlib import nullcontext

import pytest
from sqlalchemy import func, select

from app.models import ErrorEvent, ExerciseAttempt, TopicMastery
from tests.test_learning_api import add, bank, submit  # noqa: F401  (bank là fixture)


@pytest.fixture
def script(monkeypatch, db_session, tmp_path):
    from scripts import regrade_rule_attempts as s

    monkeypatch.setattr(s, "open_session", lambda: nullcontext(db_session))
    monkeypatch.setattr(s, "AUDIT_DIR", tmp_path / "audit")
    return s


def test_regrade_fixes_only_now_correct_attempts(script, client, register_and_login, db_session, bank, monkeypatch, capsys):
    ec = add(db_session, "error_correction", {"sentence": "He are a good doctor."},
             {"accepted": ["He is a good doctor."], "wrong_span": "are", "correction": "is"}, error_type="subject_verb_agreement")
    headers = register_and_login()
    # Bộ chấm CŨ (chưa có lối tắt "chỉ gõ từ đã sửa") → bài bị chấm sai khi nộp.
    with monkeypatch.context() as m:
        m.setattr("app.exercises.grading._corrected_span_ok", lambda *a: False)
        oan = submit(client, headers, ec, "is").json()
    that = submit(client, headers, bank["mcq"], "the").json()  # sai thật
    assert oan["is_correct"] is False and that["is_correct"] is False
    s = script

    events = lambda aid: db_session.scalar(select(func.count()).select_from(ErrorEvent).where(ErrorEvent.attempt_id == aid))  # noqa: E731
    assert events(oan["attempt_id"]) == 1
    assert s.main([]) == 0 and "error_correction/corrected_span: 1" in capsys.readouterr().out
    assert db_session.get(ExerciseAttempt, oan["attempt_id"]).is_correct is False  # xem trước: không ghi

    assert s.main(["--apply"]) == 0
    fixed, wrong = db_session.get(ExerciseAttempt, oan["attempt_id"]), db_session.get(ExerciseAttempt, that["attempt_id"])
    assert (fixed.is_correct, fixed.score, fixed.error_types) == (True, 1.0, [])
    assert fixed.feedback["regraded"]["reason"] == "corrected_span"
    assert events(oan["attempt_id"]) == 0 and events(that["attempt_id"]) == 1
    assert wrong.is_correct is False
    mastery = db_session.scalar(select(TopicMastery).where(TopicMastery.document_id == ec.document_id))
    assert mastery.correct <= mastery.attempts
    [audit] = list(script.AUDIT_DIR.iterdir())
    assert "He are" not in audit.read_text(encoding="utf-8")

    history = client.get("/api/v1/exercises/history", headers=headers).json()
    assert {h["attempt_id"]: h["is_correct"] for h in history}[oan["attempt_id"]] is True
    capsys.readouterr()
    assert s.main(["--apply"]) == 0 and "cho là ĐÚNG: 0 — không có" in capsys.readouterr().out  # chạy lại: không còn gì
    assert len(list(script.AUDIT_DIR.iterdir())) == 1
