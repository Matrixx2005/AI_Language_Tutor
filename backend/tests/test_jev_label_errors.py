"""Bước 7, hướng 2 pha 1 (sau đăng ký): script gắn nhãn loại lỗi chạy bóng. Jev giả, DB test, không gọi API thật."""
import sys
from contextlib import nullcontext

import pytest
from sqlalchemy import func, select

from app.exercises.jev_labels import ErrorTag
from app.llm.fake import FakeLLM, Reply
from app.models import AiLabel, ErrorEvent, ExerciseAttempt
from tests.test_learning_api import bank, submit, use_llm  # noqa: F401  (bank là fixture)

WRONG = '{"verdict": "incorrect", "score": 0.1, "errors": [], "feedback_vi": ""}'


class FakeLabeler:
    def __init__(self, tag):
        self.tag, self.calls = tag, []

    def classify_error(self, question, answer, reference, taxonomy):
        self.calls.append((question, answer, reference, tuple(taxonomy)))
        return self.tag

    def resume(self):
        pass


@pytest.fixture
def script(monkeypatch, db_session):
    from scripts import jev_label_errors as s

    monkeypatch.setattr(s, "open_session", lambda: nullcontext(db_session))
    monkeypatch.setattr(s.time, "sleep", lambda _: None)
    return s


def run(script, monkeypatch, labeler, *argv):
    monkeypatch.setattr("app.exercises.jev_labels.make_labeler", lambda: labeler)
    monkeypatch.setattr(sys, "argv", ["jev_label_errors.py", *argv])
    return script.main()


@pytest.fixture
def attempts(client, register_and_login, bank):
    use_llm(client, FakeLLM(default=Reply(WRONG)))
    adult = register_and_login("adult8@example.com")
    child = register_and_login("child8@example.com", age_group="child")
    assert submit(client, adult, bank["translate"], "I own a apple, mail me at an@example.com").status_code == 201
    assert submit(client, adult, bank["mcq"], "the").status_code == 201  # sai, chấm bằng luật
    assert submit(client, adult, bank["cloze"], "an").status_code == 201  # đúng → không lấy
    assert submit(client, child, bank["mcq"], "the").status_code == 201  # trẻ em → không bao giờ gửi


def test_no_flag_counts_only(script, monkeypatch, capsys, attempts):
    assert run(script, monkeypatch, None) == 0
    out = capsys.readouterr().out
    assert "cần gắn nhãn (jev-1.16.0): 2" in out and "--i-know-real-jev" in out


def test_flag_writes_unreviewed_label_and_changes_nothing_else(script, monkeypatch, capsys, db_session, attempts):
    events = db_session.scalar(select(func.count()).select_from(ErrorEvent))
    before = {a.attempt_id: (a.error_types, a.feedback, a.is_correct) for a in db_session.scalars(select(ExerciseAttempt))}
    fake = FakeLabeler(ErrorTag("tense_form", 0.7))
    assert run(script, monkeypatch, fake, "--i-know-real-jev") == 0
    assert len(fake.calls) == 2
    sent = repr(fake.calls)
    assert "an@example.com" not in sent and "example.com" not in sent  # che PII (trong đó có email người học)
    assert "Tôi có một quả táo." in sent and "I have an apple." in sent  # đề + đáp án tham chiếu
    labels = db_session.scalars(select(AiLabel).where(AiLabel.target_kind == "attempt")).all()
    assert len(labels) == 2 and {(x.kind, x.value, x.status) for x in labels} == {("error_type", "tense_form", "unreviewed")}
    assert db_session.scalar(select(func.count()).select_from(ErrorEvent)) == events
    assert {a.attempt_id: (a.error_types, a.feedback, a.is_correct) for a in db_session.scalars(select(ExerciseAttempt))} == before
    out = capsys.readouterr().out
    assert "I own a apple" not in out and "Đã ghi nhãn error_type (unreviewed): 2" in out

    again = FakeLabeler(ErrorTag("other", 0.5))
    assert run(script, monkeypatch, again, "--i-know-real-jev") == 0
    assert again.calls == []  # đã có nhãn của model này → bỏ qua


def test_unknown_or_failed_classification_writes_nothing(script, monkeypatch, capsys, db_session, attempts):
    assert run(script, monkeypatch, FakeLabeler(None), "--i-know-real-jev") == 0
    assert "Jev lỗi/không trả id trong danh mục: 2" in capsys.readouterr().out
    assert db_session.scalars(select(AiLabel)).all() == []


def test_taxonomy_criteria_cover_every_id():
    from app.core.languages import get_language_config
    from scripts.jev_label_errors import taxonomy_criteria

    ids = [t.id for t in get_language_config("en").error_taxonomy]
    assert list(taxonomy_criteria("en")) == ids and all(len(v) <= 220 for v in taxonomy_criteria("en").values())


@pytest.mark.parametrize("etype,prompt,key,expected", [
    ("mcq", {"question": "I have ___ apple.", "options": ["a", "an"]}, {"answer": "an"}, ("I have ___ apple. Options: a | an", "an")),
    ("cloze", {"sentence": "She is ___ engineer."}, {"accepted": ["an", "one"]}, ("She is ___ engineer.", "an")),
    ("translate_vi_en", {"source_vi": "Tôi có táo."}, {"reference": "I have apples."}, ("Tôi có táo.", "I have apples.")),
    ("reorder", {"tokens": ["I", "am", "here"]}, {"accepted": ["I am here"]}, ("Reorder: I | am | here", "I am here")),
])
def test_exercise_texts(etype, prompt, key, expected):
    from scripts.jev_label_errors import exercise_texts

    assert exercise_texts(etype, prompt, key) == expected
