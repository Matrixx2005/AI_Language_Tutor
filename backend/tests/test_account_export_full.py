"""Xuất dữ liệu phải chạy với người học ĐÃ có thành thạo chủ đề và thẻ ôn (trước đây đọc nhầm tên cột -> lỗi 500)."""
from __future__ import annotations

import inspect
import re
import uuid

from sqlalchemy import inspect as sa_inspect
from sqlalchemy import select

from app import models as M
from app.models import Exercise, ReviewItem, TopicMastery, User
from app.services import account


def test_export_with_mastery_and_review_rows(client, register_and_login, db_session):
    headers = register_and_login("export-full@example.com")
    user = db_session.scalar(select(User).where(User.email == "export-full@example.com"))
    ex = Exercise(language_code="en", level_code="A1", exercise_type="mcq", document_id="gram-en-a1-be-001", topic="be",
                  error_type="verb_form", prompt_payload={"question": "She ___ happy.", "options": ["is", "are", "am", "be"]},
                  answer_key={"answer": "is"}, explanation="x", content_hash=f"exp-{uuid.uuid4().hex[:8]}",
                  validation_status="validated", review_status="approved")
    db_session.add(ex)
    db_session.flush()
    db_session.add(TopicMastery(user_id=user.user_id, language_code="en", document_id="gram-en-a1-be-001", mastery=0.4, attempts=5, correct=2))
    db_session.add(ReviewItem(user_id=user.user_id, language_code="en", exercise_id=ex.exercise_id, document_id="gram-en-a1-be-001",
                              error_type="verb_form", box=2, lapses=1, last_result="wrong"))
    db_session.flush()

    r = client.get("/api/v1/account/export", headers=headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["topic_mastery"] == [{"document_id": "gram-en-a1-be-001", "language_code": "en", "mastery": 0.4, "attempts": 5,
                                      "correct": 2, "last_attempt_at": None}]
    (rev,) = body["review_items"]
    assert rev["exercise_id"] == str(ex.exercise_id) and rev["box"] == 2 and rev["lapses"] == 1 and rev["last_result"] == "wrong"
    assert "password_hash" not in r.text


def test_export_only_reads_real_columns():
    """Chặn tái phát: mọi `biến.thuộc_tính` trong hàm xuất phải là cột/quan hệ thật của model tương ứng."""
    src = inspect.getsource(account.export_account_data)
    models = {"cs": ["ChatSession"], "m": ["ChatMessageRow", "TopicMastery"], "a": ["ExerciseAttempt"], "e": ["ErrorEvent"],
              "r": ["ReviewItem"], "p": ["PlacementResult", "StoryPackAttempt"], "f": ["Feedback"], "v": ["VocabProgress"],
              "d": ["DictationAttempt"], "fl": ["DictationFlag"], "ts": ["TeacherSession"], "t": ["TeacherTurn"],
              "dp": ["DailyPlanCompletion"], "user": ["User"], "profile": ["LearnerProfile"]}
    missing = []
    for var, attr in re.findall(r"\b(cs|m|a|e|r|p|f|v|d|fl|ts|t|dp|user|profile)\.(\w+)", src):
        if not any(attr in sa_inspect(getattr(M, n)).attrs.keys() for n in models[var]):
            missing.append(f"{var}.{attr}")
    assert missing == []
