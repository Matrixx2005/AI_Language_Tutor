"""Tuần 13 – Lượt 4 (G3): Placement chặn nộp thiếu câu, không tính câu bỏ trống là sai, không lộ đáp án."""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import func, select

from app.models import PlacementResult, Question
from app.services.question_bank import load_questions, read_placement_file

ATTEMPTS = "/api/v1/placement/attempts"
FORBIDDEN_KEYS = {"correct_answer", "explanation", "is_correct", "level_code", "topic", "answer_summary"}


@pytest.fixture
def bank(db_session) -> list[Question]:
    load_questions(db_session, read_placement_file(), "placement_v1")
    return list(db_session.scalars(select(Question).order_by(Question.external_id)))


def _keys_deep(value) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in _keys_deep(v)}
    if isinstance(value, list):
        return {k for v in value for k in _keys_deep(v)}
    return set()


def _full_answers(db_session, attempt_json: dict, n_correct: int) -> dict[str, str]:
    rows = {str(q.question_id): q for q in db_session.scalars(select(Question))}
    out: dict[str, str] = {}
    for idx, q_item in enumerate(attempt_json["questions"]):
        qid = q_item["question_id"]
        q = rows[qid]
        out[qid] = q.correct_answer if idx < n_correct else next(o for o in q.options if o != q.correct_answer)
    return out


def test_incomplete_submission_rejected_no_partial_record_and_no_answer_leak(client, register_and_login, bank, db_session):
    headers = register_and_login("g3-incomplete@example.com")
    attempt = client.post(ATTEMPTS, headers=headers).json()
    aid = attempt["attempt_id"]
    questions = attempt["questions"]
    rows = {str(q.question_id): q for q in bank}

    # Nộp thiếu 2 câu (câu vị trí 3 bỏ khỏi dict, câu vị trí 10 gửi None, câu vị trí 15 gửi "")
    partial = _full_answers(db_session, attempt, 20)
    q3_id = questions[2]["question_id"]
    q10_id = questions[9]["question_id"]
    q15_id = questions[14]["question_id"]
    del partial[q3_id]
    partial[q10_id] = None  # type: ignore[assignment]
    partial[q15_id] = ""

    resp = client.post(f"{ATTEMPTS}/{aid}/submit", headers=headers, json={"answers": partial})
    assert resp.status_code == 422
    body = resp.json()
    err = body["error"]
    assert err["code"] == "incomplete_answers"
    assert err["details"] == [
        {"question_id": q3_id, "position": 3},
        {"question_id": q10_id, "position": 10},
        {"question_id": q15_id, "position": 15},
    ]

    # Không lộ bất kỳ trường đáp án nào hay giá trị correct_answer của các câu thiếu
    assert not (_keys_deep(body) & FORBIDDEN_KEYS)
    for qid in (q3_id, q10_id, q15_id):
        for detail in err["details"]:
            assert set(detail.keys()) == {"question_id", "position"}
            assert rows[qid].correct_answer not in [str(v) for v in detail.values()]

    # Không có bản ghi hoàn thành nào được tạo / cập nhật
    completed_count = db_session.scalar(
        select(func.count()).select_from(PlacementResult).where(PlacementResult.status == "completed")
    )
    assert completed_count == 0
    row = db_session.get(PlacementResult, uuid.UUID(aid))
    assert row is not None and row.status == "in_progress"
    assert row.score is None and row.level_code is None and row.answer_summary is None


@pytest.mark.parametrize(
    ("n_correct", "expected_level", "expected_percent"),
    [
        (0, "A1", 0.0),
        (11, "A1", 36.7),
        (12, "A2", 40.0),
        (20, "A2", 66.7),
        (21, "B1", 70.0),
        (30, "B1", 100.0),
    ],
)
def test_complete_submission_regression_unchanged(
    client, register_and_login, bank, db_session, n_correct: int, expected_level: str, expected_percent: float
):
    headers = register_and_login(f"g3-reg-{n_correct}@example.com")
    attempt = client.post(ATTEMPTS, headers=headers).json()
    answers = _full_answers(db_session, attempt, n_correct)
    resp = client.post(f"{ATTEMPTS}/{attempt['attempt_id']}/submit", headers=headers, json={"answers": answers})
    assert resp.status_code == 200, resp.text
    res = resp.json()["result"]
    assert res["score"] == n_correct
    assert res["max_score"] == 30
    assert res["percent"] == expected_percent
    assert res["suggested_level_code"] == expected_level
