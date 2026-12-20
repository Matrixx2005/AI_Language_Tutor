"""Tính lại điểm thành thạo sau chấm lại (sau đăng ký, 2026-12-20): phát lại lịch sử phải khớp app, rồi sửa đúng cặp đã chấm lại."""
from contextlib import nullcontext

import pytest
from sqlalchemy import select

from app.models import TopicMastery
from tests.test_learning_api import add, bank, submit  # noqa: F401  (bank là fixture)


@pytest.fixture
def scripts(monkeypatch, db_session, tmp_path):
    from scripts import recompute_mastery as rm
    from scripts import regrade_rule_attempts as rg

    for s in (rm, rg):
        monkeypatch.setattr(s, "open_session", lambda: nullcontext(db_session))
        monkeypatch.setattr(s, "AUDIT_DIR", tmp_path / s.__name__.rsplit(".", 1)[-1])
    return rm, rg


def _mastery(db, doc):
    return db.scalar(select(TopicMastery).where(TopicMastery.document_id == doc))


def test_replay_matches_app_then_fixes_regraded(scripts, client, register_and_login, db_session, bank, monkeypatch, capsys):
    rm, rg = scripts
    ec = add(db_session, "error_correction", {"sentence": "He are a good doctor."},
             {"accepted": ["He is a good doctor."], "wrong_span": "are", "correction": "is"},
             doc="gram-en-a1-be-001", error_type="subject_verb_agreement")
    headers = register_and_login()
    # Lịch sử đủ kiểu: nộp đầu sai, nộp lại (không tính), luồng làm lại, lỗi lưu từ chat.
    assert submit(client, headers, bank["mcq"], "the").json()["is_correct"] is False
    assert submit(client, headers, bank["mcq"], "an").json()["is_correct"] is True  # lần 2: app không tính
    assert submit(client, headers, bank["cloze"], "an").json()["is_correct"] is True
    url = f"/api/v1/exercises/{bank['past'].exercise_id}/retry-attempt"
    for i, text in enumerate(["go", "gone", "went"], start=1):
        assert client.post(url, headers=headers, json={"answer": {"text": text}, "attempt_index": i}).status_code == 201
    assert client.post("/api/v1/errors/from-analysis", headers=headers,
                       json={"error_type": "article", "document_id": "gram-en-a1-articles-003"}).status_code == 201
    with monkeypatch.context() as m:  # bộ chấm CŨ chấm oan
        m.setattr("app.exercises.grading._corrected_span_ok", lambda *a: False)
        assert submit(client, headers, ec, "is").json()["is_correct"] is False

    capsys.readouterr()
    assert rm.main(["--check"]) == 0, capsys.readouterr().out  # phát lại khớp mọi dòng app đã ghi
    assert "khớp 3/3" in capsys.readouterr().out
    before = _mastery(db_session, ec.document_id)
    old = (float(before.mastery), before.attempts, before.correct)
    assert old[1:] == (1, 0)

    assert rg.main(["--apply"]) == 0  # chấm lại: đúng, nhưng mastery vẫn là của bài sai
    capsys.readouterr()
    assert rm.main([]) == 0 and "cần sửa: 1" in capsys.readouterr().out
    assert float(_mastery(db_session, ec.document_id).mastery) == pytest.approx(old[0])  # xem trước: không ghi

    assert rm.main(["--apply"]) == 0
    after = _mastery(db_session, ec.document_id)
    assert (after.attempts, after.correct) == (1, 1) and float(after.mastery) > old[0]
    assert after.last_correct_at is not None
    [audit] = list(rm.AUDIT_DIR.iterdir())
    assert "He are" not in audit.read_text(encoding="utf-8")

    # Kết quả bằng đúng giá trị app ghi nếu bài được chấm đúng ngay từ đầu.
    other = register_and_login("b@example.com")
    assert submit(client, other, ec, "is").json()["is_correct"] is True
    rows = db_session.scalars(select(TopicMastery).where(TopicMastery.document_id == ec.document_id)).all()
    assert len({round(float(r.mastery), 6) for r in rows}) == 1

    capsys.readouterr()
    assert rm.main(["--apply"]) == 0 and "cần sửa: 0" in capsys.readouterr().out  # chạy lại: không còn gì
    assert len(list(rm.AUDIT_DIR.iterdir())) == 1
