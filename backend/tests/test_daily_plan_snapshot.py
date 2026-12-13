"""Quy tắc huy hiệu "Bài hôm nay": kế hoạch được chốt trong ngày, chỉ bước TRONG kế hoạch mới tính (0 LLM)."""
from __future__ import annotations

import uuid

from app.core.config import get_settings
from app.models import DailyPlanCompletion, DailyPlanSnapshot, Exercise
from sqlalchemy import func, select

DOCS = ("gram-en-a1-be-001", "gram-en-a1-articles-003", "gram-en-a1-present-simple-002")


def _only_exercises(monkeypatch) -> None:
    """Tắt nội dung Tuần 10 chưa duyệt để kế hoạch chỉ gồm bài tập — kết quả tất định."""
    patched = get_settings().model_copy(update={
        "show_unreviewed_exercises": False, "show_unreviewed_content": False, "show_unreviewed_content_adults": False,
    })
    for mod in ("app.services.week10", "app.services.exercises", "app.services.learning"):
        monkeypatch.setattr(f"{mod}.get_settings", lambda: patched)


def _ex(doc: str, tag: str) -> Exercise:
    return Exercise(
        language_code="en", level_code="A1", exercise_type="mcq", document_id=doc, topic=f"Chủ đề {tag}",
        error_type="verb_form",
        prompt_payload={"question": f"She ___ happy ({tag}).", "options": ["is", "are", "am", "be"]},
        answer_key={"answer": "is"}, explanation="She đi với is.",
        content_hash=f"snap-{tag}-{uuid.uuid4().hex[:8]}", validation_status="validated", review_status="approved",
    )


def _attempt(client, headers, eid: str, text: str = "are") -> None:
    assert client.post(f"/api/v1/exercises/{eid}/attempts", headers=headers, json={"answer": {"text": text}}).status_code == 201


def test_plan_is_pinned_for_the_day_and_done_steps_stay_and_count(client, register_and_login, db_session, monkeypatch):
    _only_exercises(monkeypatch)
    headers = register_and_login("snap-stable@example.com")
    db_session.add_all([_ex(d, f"s{i}") for i, d in enumerate(DOCS)])
    db_session.flush()

    first = client.get("/api/v1/today", headers=headers).json()
    order = [s["step_id"] for s in first["steps"]]
    assert order and first["completed_steps"] == 0
    step = first["steps"][0]
    _attempt(client, headers, step["ref_id"])  # trả lời sai: mastery/lỗi đổi — trước đây làm kế hoạch xếp lại

    again = client.get("/api/v1/today", headers=headers).json()
    assert [s["step_id"] for s in again["steps"]] == order, "kế hoạch trong ngày không được đổi"
    assert next(s for s in again["steps"] if s["step_id"] == step["step_id"])["completed"] is True
    assert again["completed_steps"] == 1
    assert db_session.scalar(select(func.count()).select_from(DailyPlanSnapshot)) == 1


def test_badge_needs_plan_steps_not_any_activity(client, register_and_login, db_session, monkeypatch):
    _only_exercises(monkeypatch)
    headers = register_and_login("snap-badge@example.com")
    db_session.add_all([_ex(d, f"b{i}") for i, d in enumerate(DOCS)])
    db_session.flush()
    plan = client.get("/api/v1/today", headers=headers).json()
    min_req = plan["min_steps_to_complete"]
    assert min_req >= 1

    # Bài NGOÀI kế hoạch (thêm sau khi kế hoạch đã chốt): làm nhiều lần vẫn không được huy hiệu.
    outside = _ex("gram-en-a1-plural-nouns-004", "outside")
    db_session.add(outside)
    db_session.flush()
    for _ in range(min_req + 2):
        _attempt(client, headers, str(outside.exercise_id))
    plan = client.get("/api/v1/today", headers=headers).json()
    assert plan["actual_actions_today"] >= min_req + 2 and plan["completed_steps"] == 0
    early = client.post("/api/v1/today/complete", headers=headers)
    assert early.status_code == 409 and early.json()["error"]["code"] == "daily_plan_incomplete"

    # Làm đúng các bước trong kế hoạch → được huy hiệu, ghi đúng số bước.
    for st in plan["steps"][:min_req]:
        _attempt(client, headers, st["ref_id"], "is")
    assert client.post("/api/v1/today/complete", headers=headers).status_code == 200
    row = db_session.scalar(select(DailyPlanCompletion))
    assert row.steps_completed == min_req and row.steps_total == plan["total_steps"]


def test_missing_snapshot_table_falls_back_without_error(client, register_and_login, db_session, monkeypatch):
    _only_exercises(monkeypatch)
    monkeypatch.setattr("app.services.week10._snapshot_table_ready", lambda db: False)
    headers = register_and_login("snap-fallback@example.com")
    db_session.add_all([_ex(d, f"f{i}") for i, d in enumerate(DOCS)])
    db_session.flush()
    r = client.get("/api/v1/today", headers=headers)
    assert r.status_code == 200 and r.json()["steps"]
    assert db_session.scalar(select(func.count()).select_from(DailyPlanSnapshot)) == 0
    assert client.get("/api/v1/account/export", headers=headers).status_code == 200


def test_export_and_delete_cover_snapshots(client, register_and_login, db_session, monkeypatch):
    _only_exercises(monkeypatch)
    headers = register_and_login("snap-delete@example.com")
    other = register_and_login("snap-keep@example.com")
    db_session.add_all([_ex(d, f"d{i}") for i, d in enumerate(DOCS)])
    db_session.flush()
    assert client.get("/api/v1/today", headers=headers).status_code == 200
    assert client.get("/api/v1/today", headers=other).status_code == 200

    exp = client.get("/api/v1/account/export", headers=headers).json()
    assert len(exp["daily_plan_snapshots"]) == 1 and exp["daily_plan_snapshots"][0]["steps"]
    assert client.post("/api/v1/account/delete", headers=headers, json={"password": "mat-khau-an-toan"}).status_code == 204
    assert db_session.scalar(select(func.count()).select_from(DailyPlanSnapshot)) == 1  # của người kia còn nguyên
