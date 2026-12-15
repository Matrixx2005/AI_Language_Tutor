"""/exercises/next không đưa lại bài đã làm khi kho còn bài chưa làm (lượt học mới trong cùng ngày). 0 LLM."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from app.learning import selection as sel
from app.models import ExerciseAttempt, User
from sqlalchemy import select

from tests.test_next_exercise_exclude import _ex, _only_approved


def _attempts(user: User, exercise, *, hours_ago: float, times: int = 1) -> list[ExerciseAttempt]:
    at = datetime.now(timezone.utc) - timedelta(hours=hours_ago)
    return [
        ExerciseAttempt(
            user_id=user.user_id, language_code="en", exercise_id=exercise.exercise_id, answer={"text": "is"}, is_correct=True,
            score=1, graded_by="rule", grading_status="graded", error_types=[], feedback={},
            created_at=at + timedelta(seconds=n),
        )
        for n in range(times)
    ]


def _setup(db_session, email: str, plan: list[tuple[float, int]]):
    """Mỗi phần tử của plan = một bài đã làm (giờ trước, số lượt nộp); thêm đúng một bài chưa làm."""
    user = db_session.scalar(select(User).where(User.email == email))
    done = [_ex(f"done{i}") for i in range(len(plan))]
    new = _ex("new")
    db_session.add_all([*done, new])
    db_session.flush()
    for ex, (hours, times) in zip(done, plan):
        db_session.add_all(_attempts(user, ex, hours_ago=hours, times=times))
    db_session.flush()
    return done, new


def test_bai_dung_vai_gio_truoc_khong_quay_lai(client, register_and_login, db_session, monkeypatch):
    """12 lượt nộp sau đó (tính cả thử lại) đẩy bài cũ ra khỏi "10 lượt gần nhất" — vẫn không được đưa lại."""
    _only_approved(monkeypatch)
    headers = register_and_login("norepeat-day@example.com")
    _, new = _setup(db_session, "norepeat-day@example.com", [(5, 1)] * 8 + [(1, 6), (0.5, 6)])
    r = client.get("/api/v1/exercises/next", headers=headers)
    assert r.status_code == 200 and r.json()["exercise_id"] == str(new.exercise_id)


def test_uu_tien_bai_chua_lam_hon_bai_lam_hom_truoc(client, register_and_login, db_session, monkeypatch):
    _only_approved(monkeypatch)
    headers = register_and_login("norepeat-old@example.com")
    _, new = _setup(db_session, "norepeat-old@example.com", [(72, 1)] * 8 + [(48, 6), (47, 6)])
    r = client.get("/api/v1/exercises/next", headers=headers)
    assert r.status_code == 200 and r.json()["exercise_id"] == str(new.exercise_id)


def _pick(n: int, **kw):
    items = [sel.Item(f"e{i}", "d1", "mcq", "A1") for i in range(n)]
    args = dict(due_review_ids=[], mastery={"d1": 0.9}, recent_error_docs=set(), attempted_docs={"d1"}, current_level="A1",
                recent_exercise_ids=[], last_type=None, weak_threshold=0.3, rule_graded_types=("mcq",), prefer_rule=False)
    return {sel.choose(items, seed=s, **(args | kw))[0].exercise_id for s in range(40)}


def test_choose_thu_tu_uu_tien():
    # Hết bài chưa làm: lấy bài làm từ hôm trước, chưa lấy bài trong 24h.
    assert _pick(4, done_ids={"e0", "e1", "e2", "e3"}, done_24h_ids={"e0", "e1"}) == {"e2", "e3"}
    # Làm hết trong 24h: vẫn có bài để luyện (như trước), tránh 10 lượt gần nhất.
    assert _pick(3, done_ids={"e0", "e1", "e2"}, done_24h_ids={"e0", "e1", "e2"}, recent_exercise_ids=["e0"]) == {"e1", "e2"}
    # Chủ đề yếu cũng không lặp bài trong 24h khi còn bài khác.
    assert _pick(3, mastery={"d1": 0.1}, done_ids={"e0"}, done_24h_ids={"e0"}) == {"e1", "e2"}
    # Bài đến hạn ôn vẫn đứng đầu.
    assert _pick(3, due_review_ids=["e0"], done_ids={"e0"}) == {"e0"}
