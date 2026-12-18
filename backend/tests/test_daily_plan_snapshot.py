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


def test_plan_is_pinned_for_the_day_and_done_steps_stay_and_count(client, register_and_login, db_session, monkeypatch, topics_unreviewed):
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


def test_badge_needs_plan_steps_not_any_activity(client, register_and_login, db_session, monkeypatch, topics_unreviewed):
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


def _flags(monkeypatch, *, adults: bool) -> None:
    """Nội dung Tuần 10 chưa duyệt: chỉ cờ adults quyết định (SHOW_UNREVIEWED_CONTENT tắt)."""
    patched = get_settings().model_copy(update={
        "show_unreviewed_exercises": False, "show_unreviewed_content": False, "show_unreviewed_content_adults": adults,
    })
    for mod in ("app.services.week10", "app.services.exercises", "app.services.learning"):
        monkeypatch.setattr(f"{mod}.get_settings", lambda: patched)


def test_pinned_plan_drops_dictation_and_new_word_steps_learner_can_no_longer_see(client, register_and_login, db_session, monkeypatch):
    """Kế hoạch chốt khi người lớn còn thấy nội dung chưa duyệt; tắt cờ → bước chép chính tả / từ mới bị bỏ,
    bước bài tập giữ nguyên, số bước tối thiểu không vượt số bước còn lại, vẫn hoàn thành được."""
    from app.services import week10

    _flags(monkeypatch, adults=True)
    # Từ mới mặc định ưu tiên bộ chủ đề ĐÃ duyệt; test này cần từ mới CHƯA duyệt (từ thông dụng ngoài bộ chủ đề).
    monkeypatch.setattr(week10, "default_new_word_order",
                        lambda book, level, *, child: [w for w in sorted(book.ngsl, key=book.ngsl.get) if w not in book.topics])
    headers = register_and_login("snap-hidden@example.com", age_group="adult")
    db_session.add_all([_ex(d, f"h{i}") for i, d in enumerate(DOCS)])
    db_session.flush()
    first = client.get("/api/v1/today", headers=headers).json()
    kinds = [s["kind"] for s in first["steps"]]
    assert {"dictation", "vocab"} & set(kinds), kinds  # có bước Tuần 10 trong kế hoạch chốt
    pinned = db_session.scalar(select(DailyPlanSnapshot))
    stored_ids = [s["step_id"] for s in pinned.steps]

    _flags(monkeypatch, adults=False)
    user = db_session.scalar(select(DailyPlanSnapshot.user_id))
    from app.models import User
    learner = db_session.get(User, user)
    visible = week10._visible_plan_steps(db_session, learner, list(pinned.steps))
    later = client.get("/api/v1/today", headers=headers).json()
    assert [s["step_id"] for s in later["steps"]] == [s["step_id"] for s in visible]
    hidden = [s for s in first["steps"] if s["step_id"] not in {x["step_id"] for x in later["steps"]}]
    assert hidden and all(s["kind"] in ("dictation", "vocab", "review") for s in hidden)
    # bước còn lại: bài tập + nội dung ĐÃ duyệt (nếu có); không có bước chưa duyệt nào
    assert all(s["kind"] != "exercise" or s["step_id"] in stored_ids for s in later["steps"])
    assert [s["step_id"] for s in first["steps"] if s["kind"] == "exercise"] == [s["step_id"] for s in later["steps"] if s["kind"] == "exercise"]
    assert later["total_steps"] == len(later["steps"])
    assert later["min_steps_to_complete"] == min(first["min_steps_to_complete"], len(later["steps"]))
    # bản chốt trong DB không bị sửa (bật lại cờ thì các bước quay lại)
    db_session.refresh(pinned)
    assert [s["step_id"] for s in pinned.steps] == stored_ids

    # Dữ liệu kiểm thử: mọi câu chép / từ mới trong kế hoạch đều chưa duyệt → chỉ còn bài tập.
    assert {s["kind"] for s in later["steps"]} == {"exercise"}
    need = later["min_steps_to_complete"]
    assert need == len(later["steps"]) < first["min_steps_to_complete"]
    # Không bị đòi làm bước đã ẩn: làm thiếu 1 bước → 409; làm đủ các bước CÒN LẠI → được huy hiệu.
    for st in later["steps"][:-1]:
        _attempt(client, headers, st["ref_id"], "is")
    assert client.post("/api/v1/today/complete", headers=headers).status_code == 409
    _attempt(client, headers, later["steps"][-1]["ref_id"], "is")
    assert client.post("/api/v1/today/complete", headers=headers).status_code == 200
    row = db_session.scalar(select(DailyPlanCompletion))
    assert row.steps_completed == need and row.steps_total == need


def test_visible_plan_steps_rules(db_session, register_and_login, monkeypatch):
    """Quy tắc lọc: bỏ câu chép chưa duyệt / bị báo, từ mới & ôn từ chưa duyệt; giữ bài tập."""
    from app.models import User
    from app.retrieval.extended import load_tatoeba
    from app.services import week10

    _flags(monkeypatch, adults=False)
    register_and_login("snap-rules@example.com", age_group="adult")
    learner = db_session.scalar(select(User).where(User.email == "snap-rules@example.com"))
    pairs = load_tatoeba()
    unrev = next(p for p in pairs if p.review_status != "approved")
    glosses = week10.load_vocab_glosses()
    unrev_word = next((w for w, g in glosses.items() if g.get("review_status") != "approved" and g.get("pos") == "noun"), "zzzz-no-gloss")
    steps = [
        {"step_id": "exercise:e1", "kind": "exercise", "ref_id": "e1"},
        {"step_id": f"dictation:{unrev.pair_id}", "kind": "dictation", "ref_id": unrev.pair_id},
        {"step_id": f"vocab:{unrev_word}", "kind": "vocab", "ref_id": unrev_word},
        {"step_id": f"review:v-{unrev_word}", "kind": "review", "ref_id": f"v-{unrev_word}"},
        {"step_id": "review:ex-9", "kind": "review", "ref_id": "ex-9"},
    ]
    kept = [s["step_id"] for s in week10._visible_plan_steps(db_session, learner, steps)]
    assert kept == ["exercise:e1", "review:ex-9"]
    # Bật cờ người lớn: chính các bước đó hiện lại.
    _flags(monkeypatch, adults=True)
    assert len(week10._visible_plan_steps(db_session, learner, steps)) == 5


def test_step_titles_use_vietnamese_topic_names_even_for_a_pinned_plan(client, register_and_login, db_session, monkeypatch, topics_unreviewed):
    """Lỗi thật: "Luyện lỗi: present simple" ở chế độ tiếng Việt, kể cả khi kế hoạch đã chốt trước lúc sửa."""
    _only_exercises(monkeypatch)
    headers = register_and_login("snap-vi-title@example.com")
    ex = _ex("gram-en-a1-present-simple-002", "vi")
    ex.topic = "present simple"
    db_session.add(ex)
    db_session.flush()
    first = client.get("/api/v1/today", headers=headers).json()
    again = client.get("/api/v1/today", headers=headers).json()
    pinned = db_session.scalar(select(DailyPlanSnapshot))
    assert [s["title"] for s in pinned.steps] == ["Bài luyện: present simple"]  # bản chốt giữ tên gốc
    for plan in (first, again):
        assert [s["title"] for s in plan["steps"]] == ["Bài luyện: Thì hiện tại đơn"]
