"""Bước 7, hướng 1 (sau đăng ký): script gắn nhãn + trang duyệt hiện nhãn Jev. Jev giả, DB test, không gọi API thật."""
import sys
from contextlib import nullcontext
from pathlib import Path

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.exercises.jev_labels import ExerciseTag
from app.models import AiLabel
from tests.test_learning_api import bank, keys_deep  # noqa: F401  (bank là fixture)

APP = Path(__file__).resolve().parents[1] / "app"


class FakeLabeler:
    def __init__(self, tags):
        self.tags, self.sent = tags, []

    def tag_exercise(self, text, lessons, levels):
        self.sent.append(text)
        return self.tags.pop(0) if self.tags else None

    def resume(self):
        pass


@pytest.fixture
def script(monkeypatch, db_session):
    from scripts import jev_tag_exercises as s

    monkeypatch.setattr(s, "open_session", lambda: nullcontext(db_session))
    monkeypatch.setattr(s.time, "sleep", lambda _: None)
    return s


def run(script, monkeypatch, labeler, *argv):
    monkeypatch.setattr("app.exercises.jev_labels.make_labeler", lambda: labeler)
    monkeypatch.setattr(sys, "argv", ["jev_tag_exercises.py", *argv])
    return script.main()


def test_script_writes_two_unreviewed_labels_and_changes_no_exercise(script, monkeypatch, capsys, db_session, bank):
    before = {k: (e.document_id, e.level_code, e.topic, e.error_type, e.review_status) for k, e in bank.items()}
    agree = ExerciseTag("gram-en-a1-articles-003", 0.9, "A1", 0.8)
    tags = [agree, agree, agree, ExerciseTag("gram-en-a1-articles-003", 0.7, "A2", 0.6)]  # bài "past" (A2, past simple) → không đồng ý
    fake = FakeLabeler(tags)
    assert run(script, monkeypatch, fake, "--i-know-real-jev") == 0
    out = capsys.readouterr().out
    assert "Đã ghi nhãn (unreviewed): 4 bài" in out and "Jev không đồng ý: 1" in out
    rows = db_session.scalars(select(AiLabel).where(AiLabel.target_kind == "exercise")).all()
    assert len(rows) == 8 and {r.status for r in rows} == {"unreviewed"} and {r.kind for r in rows} == {"lesson", "level"}
    assert {k: (e.document_id, e.level_code, e.topic, e.error_type, e.review_status) for k, e in bank.items()} == before
    assert all("Giải thích" not in t and "gram-en" not in t for t in fake.sent)  # không gửi giải thích / bài học đang ghi
    assert "Tôi có một quả táo" not in out  # không in nội dung bài tập

    # Chạy lại: bài đã đủ nhãn thì bỏ qua, không gọi Jev.
    again = FakeLabeler([])
    assert run(script, monkeypatch, again, "--i-know-real-jev") == 0
    assert again.sent == [] and "Không có bài cần gắn nhãn" in capsys.readouterr().out


def test_script_failures_write_nothing(script, monkeypatch, capsys, db_session, bank):
    assert run(script, monkeypatch, FakeLabeler([]), "--i-know-real-jev", "--limit", "2") == 0
    assert "Jev lỗi/không trả id hợp lệ: 2" in capsys.readouterr().out
    assert db_session.scalars(select(AiLabel)).all() == []


def test_script_without_key_stops(script, monkeypatch, capsys, bank):
    assert run(script, monkeypatch, None, "--i-know-real-jev") == 1
    assert "TYPESAFE_API_KEY" in capsys.readouterr().out


@pytest.fixture
def admin(client, register_and_login, monkeypatch):
    settings = get_settings().model_copy(update={"exercise_admin_enabled": True, "exercise_admin_emails": "admin7@example.com"})
    monkeypatch.setattr("app.services.exercises.get_settings", lambda: settings)
    return register_and_login("admin7@example.com")


def test_admin_queue_shows_jev_labels_and_disagreement(client, db_session, bank, admin, register_and_login):
    from app.services import ai_labels

    for kind, value in (("lesson", "gram-en-a1-articles-003"), ("level", "A1")):
        ai_labels.record(db_session, target_kind="exercise", target_id=bank["past"].exercise_id, kind=kind, value=value,
                         probability=0.7, model="jev-1.16.0")
        ai_labels.record(db_session, target_kind="exercise", target_id=bank["mcq"].exercise_id, kind=kind, value=value,
                         probability=0.9, model="jev-1.16.0")
    queue = {x["exercise_id"]: x for x in client.get("/api/v1/exercises/admin/queue", headers=admin).json()}
    past, mcq, cloze = (queue[str(bank[k].exercise_id)] for k in ("past", "mcq", "cloze"))
    assert past["jev_disagrees"] is True and mcq["jev_disagrees"] is False and cloze["jev_disagrees"] is None
    assert {(x["kind"], x["status"]) for x in past["jev_labels"]} == {("lesson", "unreviewed"), ("level", "unreviewed")}
    assert cloze["jev_labels"] == []

    # Người học vẫn không thấy gì; cờ tắt thì trang duyệt 404.
    learner = register_and_login("hv7@example.com")
    body = client.get(f"/api/v1/exercises/{bank['past'].exercise_id}", headers=learner).json()
    assert not keys_deep(body) & {"jev_labels", "jev_disagrees", "ai_labels"}
    assert client.get("/api/v1/exercises/admin/queue", headers=learner).status_code == 404


def test_only_lesson_mismatch_raises_flag(db_session, bank):
    """Chủ dự án quyết định 2026-12-20: cấp độ của Jev quá nhiễu (khớp 53%), chỉ lệch bài học mới bật cờ."""
    from app.services import ai_labels

    def rec(kind, value):
        return ai_labels.record(db_session, target_kind="exercise", target_id=bank["past"].exercise_id, kind=kind, value=value,
                                probability=0.7, model="jev-1.16.0")
    level = rec("level", "A1")  # bài "past" ghi A2
    assert ai_labels.disagrees(bank["past"], [level]) is None  # chỉ có nhãn cấp độ → không có gì để so
    same_lesson = rec("lesson", "gram-en-a2-past-simple-006")
    assert ai_labels.disagrees(bank["past"], [same_lesson, level]) is False  # cấp độ lệch nhưng bài học khớp → không bật


def test_rejected_label_does_not_count_as_disagreement(db_session, bank):
    from app.services import ai_labels

    row = ai_labels.record(db_session, target_kind="exercise", target_id=bank["past"].exercise_id, kind="lesson",
                           value="gram-en-a1-articles-003", probability=0.7, model="jev-1.16.0")
    assert ai_labels.disagrees(bank["past"], [row]) is True
    ai_labels.review(db_session, row.label_id, decision="reject", reviewer="Người duyệt")
    assert ai_labels.disagrees(bank["past"], [row]) is None


def test_only_allowed_modules_touch_ai_labels():
    """Chốt chặn cấu trúc: API người học không bao giờ đọc ai_labels. Chỉ các file sau được nhắc tới bảng/service."""
    allowed = {
        "models/ai_labels.py", "models/__init__.py",  # khai báo bảng
        "services/ai_labels.py",  # ghi/duyệt nhãn
        "services/account.py",  # xóa nhãn của bài làm khi xóa tài khoản
        "api/routes/exercises.py",  # CHỈ trong _admin_read, sau require_admin (test ở trên)
        "schemas/exercise.py",  # JevLabelRead cho AdminExerciseRead
        "exercises/jev_labels.py",  # docstring
    }
    users = {p.relative_to(APP).as_posix() for p in APP.rglob("*.py")
             if any(w in p.read_text(encoding="utf-8") for w in ("ai_labels", "AiLabel"))}
    assert users <= allowed, users - allowed
    route = (APP / "api/routes/exercises.py").read_text(encoding="utf-8")
    assert route.count("ai_labels.") == 1 and "def _admin_read" in route
