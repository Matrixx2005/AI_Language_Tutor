"""Tuần 17 (Phần B — sau đăng ký): log gợi ý bài học và DailyPlan, chống ghi trùng bằng mã băm, gắn bài nộp (B4).
0 LLM, DB test (ai_language_tutor_test), rollback sau mỗi test."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core import limits as limits_module
from app.core.config import get_settings
from app.learning.recommendations import load_lesson_graph
from app.models import SelectionEvent
from app.services import selection_log
from tests.test_daily_plan_snapshot import DOCS, _ex as _plan_ex, _only_exercises
from tests.test_selection_log import API, PASSWORD, _events, _setup

GRAPH = frozenset(n.lesson_id for n in load_lesson_graph())


def _rows(db, uid, source):
    return [e for e in _events(db, uid) if e.source == source]


def _shown(db, uid, lessons, *, reason="next_in_path", now=None, source="recommendation"):
    items = [selection_log.ShownItem(reason_code=reason, lesson_id=lid) for lid in lessons]
    return selection_log.record_shown(db, user_id=uid, language_code="en", source=source, items=items, candidate_count=len(GRAPH),
                                      seed=1, valid_lessons=GRAPH, now=now)


# ---------- B2: gợi ý ----------


def test_reloading_recommendations_logs_one_batch(client, register_and_login, db_session, monkeypatch):
    headers, _, uid = _setup(client, register_and_login, db_session, monkeypatch, "shown-reload@example.com")
    bodies = [client.get(f"{API}/learn/recommendations", headers=headers).json() for _ in range(5)]
    recs = bodies[0]["recommendations"]
    assert recs and all(b["recommendations"] == recs for b in bodies)
    rows = _rows(db_session, uid, "recommendation")
    assert len(rows) == len(recs)  # 5 lần tải → MỘT bộ dòng
    assert {r.lesson_id for r in rows} == {r["lesson_id"] for r in recs} and all(r.lesson_id in GRAPH for r in rows)
    assert {r.reason_code for r in rows} == {r["reason_code"] for r in recs}
    assert len({r.payload_hash for r in rows}) == 1 and len(rows[0].payload_hash) == 64
    assert all(r.exercise_id is None and r.superseded_at is None and r.attempt_id is None for r in rows)


def test_hash_is_order_insensitive_and_changes_with_content():
    a = selection_log.ShownItem(reason_code="fix_weak", lesson_id="gram-en-a1-be-001")
    b = selection_log.ShownItem(reason_code="next_in_path", lesson_id="gram-en-a1-articles-003")
    assert selection_log.payload_hash([a, b]) == selection_log.payload_hash([b, a])
    assert selection_log.payload_hash([a, b]) != selection_log.payload_hash([a])
    a2 = selection_log.ShownItem(reason_code="review_due", lesson_id="gram-en-a1-be-001")
    assert selection_log.payload_hash([a, b]) != selection_log.payload_hash([a2, b])  # cùng bài, khác lý do → khác


def test_changed_recommendations_write_new_batch_and_supersede_old(client, register_and_login, db_session, monkeypatch):
    _, _, uid = _setup(client, register_and_login, db_session, monkeypatch, "shown-change@example.com")
    assert _shown(db_session, uid, ["gram-en-a1-be-001", "gram-en-a1-articles-003"])
    assert not _shown(db_session, uid, ["gram-en-a1-articles-003", "gram-en-a1-be-001"])  # cùng bộ → không ghi
    assert _shown(db_session, uid, ["gram-en-a1-plurals-004"])
    assert _shown(db_session, uid, ["gram-en-a1-be-001", "gram-en-a1-articles-003"])  # A → B → A: lần gần nhất là B → ghi
    rows = _rows(db_session, uid, "recommendation")
    assert len(rows) == 5
    live = [r for r in rows if r.superseded_at is None]
    assert {r.lesson_id for r in live} == {"gram-en-a1-be-001", "gram-en-a1-articles-003"} and len(live) == 2


def test_dedupe_is_per_local_day_in_bangkok(client, register_and_login, db_session, monkeypatch):
    _, _, uid = _setup(client, register_and_login, db_session, monkeypatch, "shown-tz@example.com")
    patched = get_settings().model_copy(update={"user_timezone": "Asia/Bangkok"})
    monkeypatch.setattr(selection_log, "get_settings", lambda: patched)
    base = limits_module.utcnow().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=1)
    before_midnight = base.replace(hour=16, minute=58)  # 23:58 giờ Bangkok (UTC+7)
    assert before_midnight.tzinfo is not None and before_midnight.utcoffset() == timedelta(0)
    lessons = ["gram-en-a1-be-001"]
    assert _shown(db_session, uid, lessons, now=before_midnight)
    assert not _shown(db_session, uid, lessons, now=before_midnight + timedelta(minutes=1, seconds=30))  # 23:59:30 → cùng ngày
    assert _shown(db_session, uid, lessons, now=before_midnight + timedelta(minutes=3))  # 00:01 hôm sau → ngày mới, ghi lại
    assert len(_rows(db_session, uid, "recommendation")) == 2


def test_utc_midnight_is_not_a_new_day_in_bangkok(client, register_and_login, db_session, monkeypatch):
    _, _, uid = _setup(client, register_and_login, db_session, monkeypatch, "shown-tz2@example.com")
    patched = get_settings().model_copy(update={"user_timezone": "Asia/Bangkok"})
    monkeypatch.setattr(selection_log, "get_settings", lambda: patched)
    d = limits_module.utcnow().date() - timedelta(days=1)
    before = datetime(d.year, d.month, d.day, 23, 59, tzinfo=UTC)  # 06:59 Bangkok
    assert _shown(db_session, uid, ["gram-en-a1-be-001"], now=before)
    assert not _shown(db_session, uid, ["gram-en-a1-be-001"], now=before + timedelta(minutes=2))  # 07:01 cùng ngày Bangkok


def test_lesson_outside_graph_is_rejected(client, register_and_login, db_session, monkeypatch, caplog):
    _, _, uid = _setup(client, register_and_login, db_session, monkeypatch, "shown-bad@example.com")
    assert not _shown(db_session, uid, ["gram-en-a1-be-001", "khong-co-trong-do-thi"])
    assert not _shown(db_session, uid, ["x" * 81])
    assert _rows(db_session, uid, "recommendation") == []
    assert "invalid_lesson" in caplog.text and "khong-co-trong-do-thi" not in caplog.text
    # Nguồn không phải "hiện ra" cũng bị từ chối
    assert not _shown(db_session, uid, ["gram-en-a1-be-001"], source="exercises_next")


def test_logging_errors_do_not_break_pages(client, register_and_login, db_session, monkeypatch, topics_unreviewed):
    _only_exercises(monkeypatch)
    headers = register_and_login("shown-boom@example.com")
    db_session.add_all([_plan_ex(d, f"x{i}") for i, d in enumerate(DOCS)])
    db_session.flush()
    from tests.test_selection_log import _uid

    uid = _uid(db_session, "shown-boom@example.com")

    def boom(*a, **k):
        raise RuntimeError("hỏng")

    monkeypatch.setattr(selection_log, "payload_hash", boom)
    assert client.get(f"{API}/learn/recommendations", headers=headers).status_code == 200
    today = client.get(f"{API}/today", headers=headers)
    assert today.status_code == 200 and today.json()["steps"]
    assert _events(db_session, uid) == []


# ---------- B3: DailyPlan ----------


def test_daily_plan_logged_once_with_plan_step(client, register_and_login, db_session, monkeypatch, topics_unreviewed):
    _only_exercises(monkeypatch)
    headers = register_and_login("shown-plan@example.com")
    db_session.add_all([_plan_ex(d, f"p{i}") for i, d in enumerate(DOCS)])
    db_session.flush()
    from tests.test_selection_log import _uid

    uid = _uid(db_session, "shown-plan@example.com")
    plans = [client.get(f"{API}/today", headers=headers).json() for _ in range(3)]
    ex_steps = [s for s in plans[0]["steps"] if s["kind"] in ("exercise", "review") and not str(s["ref_id"]).startswith("v-")]
    rows = _rows(db_session, uid, "daily_plan")
    assert ex_steps and len(rows) == len(ex_steps)  # 3 lần tải → 1 lần ghi
    assert {str(r.exercise_id) for r in rows} == {s["ref_id"] for s in ex_steps}
    assert all(r.reason_code == "plan_step" and r.document_id in DOCS for r in rows)
    assert all(r.lesson_id is None or r.lesson_id in GRAPH for r in rows)
    assert len({r.payload_hash for r in rows}) == 1


# ---------- B4: gắn bài nộp ----------


def _graph_ex(db_session, uid_tag):
    from tests.test_selection_log import _ex

    ex = _ex(uid_tag, doc="gram-en-a1-be-001")
    db_session.add(ex)
    db_session.flush()
    return ex


def test_attempt_links_to_next_row_and_recommendation_row(client, register_and_login, db_session, monkeypatch):
    headers, rows, uid = _setup(client, register_and_login, db_session, monkeypatch, "shown-link@example.com", n=1)
    assert _shown(db_session, uid, ["gram-en-a1-be-001", "gram-en-a1-articles-003"])
    ex_id = client.get(f"{API}/exercises/next", headers=headers).json()["exercise_id"]
    assert client.post(f"{API}/exercises/{ex_id}/attempts", headers=headers, json={"answer": {"text": "is"}}).status_code == 201
    events = _events(db_session, uid)
    nxt = [e for e in events if e.source == "exercises_next"]
    rec = {e.lesson_id: e for e in events if e.source == "recommendation"}
    assert len(nxt) == 1 and nxt[0].attempt_id is not None
    assert rec["gram-en-a1-be-001"].attempt_id == nxt[0].attempt_id  # cùng một bài nộp gắn vào cả hai nguồn
    assert rec["gram-en-a1-articles-003"].attempt_id is None  # bài học khác → không gắn


def test_recommendation_row_is_linked_once_and_never_to_other_user(client, register_and_login, db_session, monkeypatch):
    headers_a, rows, uid_a = _setup(client, register_and_login, db_session, monkeypatch, "shown-la@example.com", n=1)
    _, _, uid_b = _setup(client, register_and_login, db_session, monkeypatch, "shown-lb@example.com", n=0)
    assert _shown(db_session, uid_a, ["gram-en-a1-be-001"])
    assert _shown(db_session, uid_b, ["gram-en-a1-be-001"])  # dòng người khác MỚI hơn: phải không bị chọn
    ex_id = rows[0].exercise_id
    for k in range(2):
        r = client.post(f"{API}/exercises/{ex_id}/attempts", headers=headers_a, json={"answer": {"text": "is"}})
        assert r.status_code == 201
    mine = _rows(db_session, uid_a, "recommendation")
    assert len(mine) == 1 and mine[0].attempt_id is not None
    first_attempt = mine[0].attempt_id
    db_session.expire_all()
    assert db_session.get(SelectionEvent, mine[0].event_id).attempt_id == first_attempt  # lần nộp 2 không ghi đè
    assert all(e.attempt_id is None for e in _rows(db_session, uid_b, "recommendation"))


def test_retry_attempt_does_not_link_shown_rows(client, register_and_login, db_session, monkeypatch):
    headers, rows, uid = _setup(client, register_and_login, db_session, monkeypatch, "shown-retry@example.com", n=1)
    ex_id = rows[0].exercise_id
    assert _shown(db_session, uid, ["gram-en-a1-be-001"])
    client.post(f"{API}/exercises/{ex_id}/retry-attempt", headers=headers, json={"answer": {"text": "are"}, "attempt_index": 1})
    assert _shown(db_session, uid, ["gram-en-a1-be-001", "gram-en-a1-articles-003"])  # bộ mới, có lại bài be-001
    client.post(f"{API}/exercises/{ex_id}/retry-attempt", headers=headers, json={"answer": {"text": "is"}, "attempt_index": 2})
    linked = [e for e in _rows(db_session, uid, "recommendation") if e.attempt_id is not None]
    assert len(linked) == 1  # chỉ lần nộp đầu được gắn


# ---------- B6: xuất / xóa ----------


def test_export_and_delete_cover_shown_rows(client, register_and_login, db_session, monkeypatch):
    headers, _, uid = _setup(client, register_and_login, db_session, monkeypatch, "shown-export@example.com", n=1)
    assert _shown(db_session, uid, ["gram-en-a1-be-001"])
    client.get(f"{API}/exercises/next", headers=headers)
    client.get(f"{API}/exercises/next", headers=headers)
    exp = client.get(f"{API}/account/export", headers=headers)
    assert exp.status_code == 200
    rows = exp.json()["selection_events"]
    assert {"lesson_id", "superseded_at"} <= set(rows[0])
    assert "payload_hash" not in rows[0] and "seed" not in rows[0]
    assert any(r["lesson_id"] == "gram-en-a1-be-001" for r in rows)
    assert sum(1 for r in rows if r["superseded_at"]) == 1
    _, _, uid_b = _setup(client, register_and_login, db_session, monkeypatch, "shown-export-b@example.com", n=0)
    assert _shown(db_session, uid_b, ["gram-en-a1-be-001"])
    assert client.post(f"{API}/account/delete", headers=headers, json={"password": PASSWORD}).status_code == 204
    assert _events(db_session, uid) == []
    assert len(_rows(db_session, uid_b, "recommendation")) == 1  # dữ liệu người khác giữ nguyên


def test_sql_error_inside_shown_log_keeps_session_usable(client, register_and_login, db_session, monkeypatch):
    _, rows, uid = _setup(client, register_and_login, db_session, monkeypatch, "shown-sql@example.com", n=1)
    from sqlalchemy import text

    def bad_sql(db, **k):
        db.execute(text("SELECT * FROM bang_khong_ton_tai"))

    monkeypatch.setattr(selection_log, "supersede_older", bad_sql)
    assert not _shown(db_session, uid, ["gram-en-a1-be-001"])
    # Giao dịch chính không bị "aborted": vẫn đọc được bài tập vừa thêm (chưa commit) trong cùng phiên.
    assert db_session.scalar(select(SelectionEvent.event_id).where(SelectionEvent.user_id == uid).limit(1)) is None
    assert db_session.get(type(rows[0]), rows[0].exercise_id) is not None
