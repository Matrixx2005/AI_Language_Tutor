"""Tuần 15 (A6 + B4): script xuất log chọn bài — ẩn danh, chỉ mô tả, có nhãn "chưa phải bằng chứng". DB test, 0 LLM."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

from app.core import limits as limits_module
from app.models import User
from scripts import export_selection_log as xs
from tests.test_selection_log import API, _events, _setup


def _row(**kw) -> xs.Row:
    base = dict(user_hash="u1", created_at="2026-12-21T00:00:00+00:00", source="exercises_next", reason_code="weak_topic",
                exercise_id="e", document_id="d", exercise_type="mcq", level_code="A1", mastery_at_pick=None, mastery_next_pick=None,
                candidate_count=3, answered=False, first_try_correct=None, elapsed_ms=None, elapsed_capped=False, used_hint=None)
    return xs.Row(**{**base, **kw})


def test_summarize_is_descriptive_and_labelled():
    rows = [
        _row(answered=True, first_try_correct=True, mastery_at_pick=0.2, mastery_next_pick=0.4, elapsed_ms=10_000, used_hint=False),
        _row(answered=True, first_try_correct=False, mastery_at_pick=0.4, elapsed_ms=30_000, used_hint=True),
        _row(),
        _row(user_hash="u2", reason_code="new_topic", exercise_type="cloze", answered=True, first_try_correct=True,
             elapsed_ms=600_000, elapsed_capped=True, used_hint=False),
    ]
    s = xs.summarize(rows)
    assert "CHƯA PHẢI bằng chứng" in s["label"]
    assert s["events"] == 4 and s["users"] == 2
    weak = s["by_reason"]["weak_topic"]
    assert weak == {"picks": 3, "superseded": 0, "answered_rate": round(2 / 3, 4), "first_try_correct_rate": 0.5, "mastery_before_mean": 0.3,
                    "mastery_after_mean": 0.4, "mastery_pairs": 1}
    assert s["by_type"]["mcq"]["elapsed_median_ms"] == 20_000 and s["by_type"]["mcq"]["hint_use_rate"] == 0.5
    assert s["by_type"]["cloze"]["elapsed_capped"] == 1
    assert xs.summarize([])["by_reason"] == {}


def test_hash_hides_user_id_and_depends_on_salt():
    h1, h2 = xs.hash_user("abc", b"muoi-1"), xs.hash_user("abc", b"muoi-2")
    assert h1 != h2 and len(h1) == 16 and "abc" not in h1
    assert xs.hash_user("abc", b"muoi-1") == h1  # ổn định với cùng muối


def test_collect_and_csv_are_anonymous(client, register_and_login, db_session, monkeypatch, tmp_path):
    headers, _, uid = _setup(client, register_and_login, db_session, monkeypatch, "xs-user@example.com", n=1)
    ex_id = client.get(f"{API}/exercises/next", headers=headers).json()["exercise_id"]
    (ev,) = _events(db_session, uid)
    ev.created_at = limits_module.utcnow() - timedelta(seconds=12)
    db_session.flush()
    client.post(f"{API}/exercises/{ex_id}/retry-attempt", headers=headers, json={"answer": {"text": "are"}, "attempt_index": 1})
    client.post(f"{API}/exercises/{ex_id}/retry-attempt", headers=headers, json={"answer": {"text": "is"}, "attempt_index": 2})
    client.get(f"{API}/exercises/next", headers=headers)

    rows = xs.collect(db_session, b"muoi-test")
    mine = [r for r in rows if r.user_hash == xs.hash_user(uid, b"muoi-test")]
    assert len(mine) == 2
    first = mine[0]
    assert first.answered and first.first_try_correct is False and first.used_hint is True
    assert 12_000 <= first.elapsed_ms < 20_000 and first.mastery_next_pick is not None

    out = tmp_path / "log.csv"
    xs.write_csv(rows, out)
    text = out.read_text(encoding="utf-8")
    email = db_session.scalar(select(User.email).where(User.user_id == uid))
    assert str(uid) not in text and email not in text and "muoi-test" not in text
    assert "answer" not in text.splitlines()[0].split(",")


def test_done_rate_excludes_superseded_unanswered_rows():
    """Tuần 17 (A3): 5 lần tải lại rồi làm 1 lần → 4 dòng bị thay thế không vào mẫu số; tỉ lệ được làm = 1/1."""
    rows = [_row(superseded=True) for _ in range(4)] + [_row(answered=True, first_try_correct=True)]
    s = xs.summarize(rows)
    assert s["by_reason"]["weak_topic"]["answered_rate"] == 1.0
    assert s["by_reason"]["weak_topic"]["superseded"] == 4 and s["superseded_share"] == 0.8
    # Dòng bị thay thế NHƯNG vẫn được gắn bài nộp (A2) thì vẫn tính là được làm.
    s2 = xs.summarize([_row(superseded=True, answered=True), _row()])
    assert s2["by_reason"]["weak_topic"]["answered_rate"] == 0.5
    assert xs.summarize([])["superseded_share"] is None
