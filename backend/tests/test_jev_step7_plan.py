"""Bước 7 (sau đăng ký): test viết TRƯỚC cho hai hướng Jev — xem docs/JEV_BUOC_7_KE_HOACH.md.

  Hướng 1: Jev gán bài học/cấp độ cho bài tập do AI sinh → bảng ai_labels, trạng thái unreviewed.
  Hướng 2: Jev phân loại lỗi cho mục "Lỗi của tôi" → chạy bóng (shadow), không đổi gì người học thấy khi chưa duyệt.

Test cho code CHƯA có được đánh dấu xfail(strict, raises=ImportError): khi cài đặt xong mà test pass, pytest báo XPASS
(strict) → bỏ dấu xfail của test đó. Không test nào gọi API thật (MockTransport). Test chốt chặn ở đầu file chạy ngay hôm nay.
"""
import sys

import httpx2
import pytest
from sqlalchemy import func, select

from app.models import ErrorEvent, User
from tests.test_learning_api import add, bank, keys_deep, submit, use_llm  # noqa: F401  (bank là fixture)

todo = pytest.mark.xfail(strict=True, raises=ImportError, reason="Bước 7: chưa cài đặt")

LESSONS = {"gram-en-a1-articles-003": "Articles a/an/the. ...", "gram-en-a2-past-simple-006": "Past simple. ..."}
TAXONOMY = {"article": "Mạo từ a/an/the thiếu hoặc thừa", "tense_form": "Thì và dạng động từ", "other": "Lỗi khác"}


def labeler(reply, calls=None):
    from app.exercises.jev_labels import JevLabeler

    def handler(request):
        if calls is not None:
            calls.append(request)
        if isinstance(reply, Exception):
            raise reply
        return reply if isinstance(reply, httpx2.Response) else httpx2.Response(200, json=reply)
    return JevLabeler("k", "jev-1.16.0", 1.0, httpx2.Client(transport=httpx2.MockTransport(handler)))


def choice(name, value, probabilities):
    return {name: {"choice": value, "probabilities": probabilities}}


# ---------- Chốt chặn chạy ngay: thông tin nội bộ của bài tập không lộ ra API người học ----------

def test_learner_exercise_api_hides_internal_metadata(client, register_and_login, bank):
    headers = register_and_login()
    body = client.get(f"/api/v1/exercises/{bank['mcq'].exercise_id}", headers=headers).json()
    # review_status được trả có chủ đích (frontend hiện nhãn "chưa duyệt"); siêu dữ liệu sinh bài và nhãn AI thì không.
    assert not keys_deep(body) & {"generation_meta", "reviewer", "ai_labels", "jev"}


# ---------- Hướng 1: gán bài học/cấp độ cho bài tập do AI sinh ----------

def test_tag_exercise_returns_known_lesson_and_level():
    answers = {**choice("lesson", "gram-en-a2-past-simple-006", {"gram-en-a2-past-simple-006": 0.9, "gram-en-a1-articles-003": 0.1}),
               **choice("level", "A2", {"A1": 0.2, "A2": 0.7, "B1": 0.1})}
    tag = labeler({"answers": answers}).tag_exercise("Yesterday I ___ home.", LESSONS, ("A1", "A2", "B1"))
    assert (tag.document_id, tag.level) == ("gram-en-a2-past-simple-006", "A2")
    assert tag.document_p == pytest.approx(0.9) and tag.level_p == pytest.approx(0.7)


@pytest.mark.parametrize("reply", [httpx2.Response(500), httpx2.ReadTimeout("x"), {"answers": {}},
                                   {"answers": {**choice("lesson", "khong-co-bai", {"khong-co-bai": 1.0}),
                                                **choice("level", "A1", {"A1": 1.0})}}])
def test_tag_exercise_errors_and_unknown_choices_give_none(reply):
    assert labeler(reply).tag_exercise("x", LESSONS, ("A1", "A2", "B1")) is None


def test_exercise_label_is_unreviewed_and_changes_nothing_visible(db_session, bank):
    from app.services import ai_labels

    ex = bank["past"]
    before = (ex.document_id, ex.level_code, ex.topic, ex.review_status)
    row = ai_labels.record(db_session, target_kind="exercise", target_id=ex.exercise_id, kind="lesson",
                           value="gram-en-a1-articles-003", probability=0.8, model="jev-1.16.0")
    assert row.status == "unreviewed" and row.reviewer is None
    assert (ex.document_id, ex.level_code, ex.topic, ex.review_status) == before  # không tự sửa, không tự duyệt
    again = ai_labels.record(db_session, target_kind="exercise", target_id=ex.exercise_id, kind="lesson",
                             value="gram-en-a1-articles-003", probability=0.8, model="jev-1.16.0")
    assert again.label_id == row.label_id  # chạy lại script không nhân đôi nhãn


def test_review_requires_reviewer_name(db_session, bank):
    from app.services import ai_labels

    row = ai_labels.record(db_session, target_kind="exercise", target_id=bank["mcq"].exercise_id, kind="level",
                           value="A1", probability=0.9, model="jev-1.16.0")
    with pytest.raises(ValueError):
        ai_labels.review(db_session, row.label_id, decision="approve", reviewer="")
    ai_labels.review(db_session, row.label_id, decision="approve", reviewer="Người duyệt")
    assert row.status == "approved" and row.reviewed_at is not None


def test_tag_script_without_flag_never_calls_jev(monkeypatch, capsys, db_session):
    from contextlib import nullcontext

    from scripts import jev_tag_exercises as script

    monkeypatch.setattr(script, "open_session", lambda: nullcontext(db_session))  # đếm trên DB test, không chạm DB chính
    monkeypatch.setattr("app.exercises.jev_labels.JevLabeler.tag_exercise", lambda *a: pytest.fail("không được gọi Jev"))
    monkeypatch.setattr(sys, "argv", ["jev_tag_exercises.py"])
    assert script.main() == 0
    assert "--i-know-real-jev" in capsys.readouterr().out


# ---------- Hướng 2: phân loại lỗi cho "Lỗi của tôi" (chạy bóng) ----------

def test_classify_error_returns_taxonomy_id_only():
    reply = {"answers": choice("error_type", "article", {"article": 0.8, "tense_form": 0.15, "other": 0.05})}
    tag = labeler(reply).classify_error("Tôi là giáo viên.", "I am teacher.", "I am a teacher.", TAXONOMY)
    assert (tag.error_type, round(tag.probability, 2)) == ("article", 0.8)
    unknown = {"answers": choice("error_type", "made_up", {"made_up": 1.0})}
    assert labeler(unknown).classify_error("a", "b", "c", TAXONOMY) is None  # không tự đổi thành "other"


def test_classify_error_sends_no_account_data():
    calls = []
    reply = {"answers": choice("error_type", "article", {"article": 1.0})}
    labeler(reply, calls).classify_error("Tôi là giáo viên.", "I am teacher.", "I am a teacher.", TAXONOMY)
    body = calls[0].read().decode()
    assert not any(k in body for k in ("user_id", "email", "age_group", "attempt_id"))


@todo
def test_error_script_only_loads_wrong_attempts_of_adults(client, register_and_login, bank, db_session):
    from app.llm.fake import FakeLLM, Reply
    from scripts import jev_label_errors as script

    wrong = '{"verdict": "incorrect", "score": 0.1, "errors": [], "feedback_vi": ""}'
    use_llm(client, FakeLLM(default=Reply(wrong)))
    for email, age in (("adult7@example.com", "adult"), ("child7@example.com", "child")):
        assert submit(client, register_and_login(email=email, age_group=age), bank["translate"], "I own a apple.").status_code == 201
    rows = script.load_wrong_attempts(db_session, limit=50)
    adult = db_session.scalar(select(User).where(User.email == "adult7@example.com"))
    assert rows and {r.user_id for r in rows} == {adult.user_id}


def test_unreviewed_error_labels_do_not_change_my_errors_page(client, register_and_login, bank, db_session):
    from app.services import ai_labels

    headers = register_and_login()
    attempt = submit(client, headers, bank["mcq"], "the").json()  # sai → ErrorEvent theo luật
    before_summary = client.get("/api/v1/errors/summary", headers=headers).json()
    before_events = db_session.scalar(select(func.count()).select_from(ErrorEvent))
    ai_labels.record(db_session, target_kind="attempt", target_id=attempt["attempt_id"], kind="error_type",
                     value="tense_form", probability=0.95, model="jev-1.16.0")
    db_session.flush()
    assert client.get("/api/v1/errors/summary", headers=headers).json() == before_summary
    assert db_session.scalar(select(func.count()).select_from(ErrorEvent)) == before_events
    history = client.get("/api/v1/exercises/history", headers=headers).json()
    assert "tense_form" not in str(history) and "ai_label" not in str(history)
