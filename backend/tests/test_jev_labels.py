"""Bước 7 (sau đăng ký): JevLabeler — nghỉ sau lỗi, id lạ → None, câu hỏi gửi đi đúng dạng. Không gọi Jev thật."""
import json

import httpx2
import pytest

from app.exercises import jev_labels
from tests.test_jev_step7_plan import LESSONS, TAXONOMY, choice, labeler

GOOD_TAG = {"answers": {**choice("lesson", "gram-en-a1-articles-003", {"gram-en-a1-articles-003": 0.6}),
                        **choice("level", "A1", {"A1": 0.5})}}


def test_error_pauses_labeler_for_cooldown(monkeypatch):
    calls, now = [], [1000.0]
    monkeypatch.setattr(jev_labels.time, "monotonic", lambda: now[0])
    jev = labeler(httpx2.Response(503), calls)
    assert jev.tag_exercise("x", LESSONS) is None
    assert jev.classify_error("a", "b", "c", TAXONOMY) is None
    assert len(calls) == 1  # đang nghỉ: không gọi lại
    now[0] += jev_labels.COOLDOWN_SECONDS + 1
    assert jev.tag_exercise("x", LESSONS) is None and len(calls) == 2


def test_unknown_choice_is_none_but_does_not_pause():
    calls = []
    reply = {"answers": {**choice("lesson", "gram-en-a1-articles-003", {"gram-en-a1-articles-003": 0.6}),
                         **choice("level", "C2", {"C2": 1.0})}}
    jev = labeler(reply, calls)
    assert jev.tag_exercise("x", LESSONS) is None
    assert jev.tag_exercise("x", LESSONS) is None and len(calls) == 2


@pytest.mark.parametrize("bad", ["", "   "])
def test_empty_input_never_calls(bad):
    calls = []
    jev = labeler(GOOD_TAG, calls)
    assert jev.tag_exercise(bad, LESSONS) is None and jev.classify_error("q", bad, "r", TAXONOMY) is None
    assert calls == []


def test_request_body_is_pinned_and_lists_only_given_ids():
    calls = []
    assert labeler(GOOD_TAG, calls).tag_exercise("I have ___ apple.", LESSONS) == ("gram-en-a1-articles-003", 0.6, "A1", 0.5)
    body = json.loads(calls[0].read())
    assert body["model"] == "jev-1.16.0" and body["state"] == {"exercise": "I have ___ apple."}
    assert set(body["questions"]["lesson"]["criteria"]) == set(LESSONS)
    assert set(body["questions"]["level"]["criteria"]) == {"A1", "A2", "B1"}


def test_classify_sends_reference_and_taxonomy_ids():
    calls = []
    labeler({"answers": choice("error_type", "other", {"other": 0.4})}, calls).classify_error("Tôi là giáo viên.", "I am teacher.",
                                                                                               "I am a teacher.", TAXONOMY)
    body = json.loads(calls[0].read())
    assert body["state"] == {"question": "Tôi là giáo viên.", "learner_answer": "I am teacher.", "reference": "I am a teacher."}
    assert set(body["questions"]["error_type"]["criteria"]) == set(TAXONOMY)


def test_make_labeler_without_key_is_none(monkeypatch):
    monkeypatch.setenv("TYPESAFE_API_KEY", "")
    assert jev_labels.make_labeler() is None
