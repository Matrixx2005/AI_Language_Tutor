"""Tuần 13 – Lượt 6 (D3): sinh bài nháp từ ứng viên vàng. Quy tắc thuần, 0 LLM, 0 DB."""
from __future__ import annotations

import importlib
import sys
from collections import Counter

import pytest

from app.core.config import PROJECT_ROOT
from app.core.languages import get_language_config
from app.exercises.grading import grade_rule
from app.exercises.normalize import normalize_answer
from app.exercises.validators import Draft, validate_draft

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
ge = importlib.import_module("build_gold_exercises")
rc = importlib.import_module("review_common")

CFG = get_language_config("en")
NORM = CFG.exercises.normalization
LESSONS = rc.load_corpus()
CANDS = rc.read_json(rc.REVIEW_DIR / "gold_candidates_v1.json")["items"]
RESULT = ge.build(CANDS, LESSONS)
ITEMS = RESULT["items"]


def _of(t):
    return [x for x in ITEMS if x["exercise_type"] == t]


def _cand(en, vi="Câu tiếng Việt.", **kw):
    return {"candidate_id": "gold-x", "source_pair_id": "x", "en": en, "vi": vi, "other_translations": [], "ngsl_coverage": 1.0,
            "proposed_level": "A1", "proposed_document_id": "gram-en-a1-be-001", "rule_ids": ["be"], **kw}


def test_every_item_passes_the_existing_validator():
    ids = {x["document_id"] for x in LESSONS}
    for x in ITEMS:
        d = Draft(x["exercise_type"], x["level_code"], x["error_type"], x["document_id"], x["prompt_payload"], x["answer_key"], x["explanation"])
        assert validate_draft(d, CFG, ids) == [], x["exercise_key"]


def test_build_drops_what_the_validator_rejects(monkeypatch):
    long_vi = " ".join(["từ"] * 30) + "."  # dịch: quá dài cho A1; hai dạng còn lại không làm được với câu này
    got = ge.build([_cand("Go home.", long_vi)], LESSONS)
    assert got["items"] == [] and got["counts"]["validator_rejections"] == {"translate_vi_en:too_hard_for_level": 1}
    monkeypatch.setattr(ge.validators, "validate_draft", lambda *a, **k: ["bi_loai"])
    assert ge.build(CANDS, LESSONS)["items"] == []


def test_quota_levels_types_and_one_item_per_source_and_type():
    assert len(ITEMS) <= 150
    assert Counter(x["level_code"] for x in ITEMS) == {"A1": 50, "A2": 50, "B1": 50}
    assert set(RESULT["counts"]["by_type"]) == set(ge.TYPES) and min(RESULT["counts"]["by_type"].values()) >= 40
    pairs = [(x["source_pair_id"], x["exercise_type"]) for x in ITEMS]
    assert len(set(pairs)) == len(pairs) and len({x["exercise_key"] for x in ITEMS}) == len(ITEMS)


def test_nothing_is_approved():
    assert {x["review_status"] for x in ITEMS} == {"unreviewed"} == {RESULT["review_status"]}


def test_provenance_is_kept():
    src = {c["source_pair_id"]: c for c in CANDS}
    for x in ITEMS:
        c = src[x["source_pair_id"]]
        assert (x["proposed_document_id"], x["rule_ids"], x["source_en"]) == (c["proposed_document_id"], c["rule_ids"], c["en"])


def test_reorder_is_shuffled_and_original_is_accepted():
    for x in _of("reorder"):
        toks, accepted = x["prompt_payload"]["tokens"], x["answer_key"]["accepted"]
        assert accepted == [x["source_en"]]
        assert [t.lower() for t in toks] != normalize_answer(x["source_en"], NORM).split()
        assert Counter(t.lower() for t in toks) == Counter(normalize_answer(x["source_en"], NORM).split())
        assert grade_rule("reorder", x["prompt_payload"], x["answer_key"], {"text": x["source_en"]}, CFG).is_correct


def test_reorder_does_not_leak_first_word_but_keeps_I():
    assert ge.tokens_of("She is here.") == ["she", "is", "here"]
    assert ge.tokens_of("I'm very happy!") == ["I'm", "very", "happy"]
    assert ge.tokens_of("Monday is a good day.")[0] == "Monday"


@pytest.mark.parametrize("en, flag", [("I usually get up early.", True), ("Yesterday we met him.", True), ("We met him at school.", True),
                                      ("This book is heavy.", False), ("If it rains, we stay.", True)])
def test_reorder_multiple_orders_flag(en, flag):
    assert ge.make_reorder(_cand(en))[2]["maybe_multiple_orders"] is flag


def test_cloze_has_one_blank_closed_class_word_and_options_with_answer():
    closed = {w for g in ge.CLOZE_GROUPS.values() for w in g}
    for x in _of("cloze"):
        p, (answer,) = x["prompt_payload"], x["answer_key"]["accepted"]
        assert p["sentence"].count("___") == 1 and answer in closed
        assert p["options"] in [list(g) for g in ge.CLOZE_GROUPS.values()] and answer in p["options"]
        assert p["sentence"].replace("___", answer).lower() == x["source_en"].replace("’", "'").lower()
        assert grade_rule("cloze", p, x["answer_key"], {"text": answer}, CFG).is_correct
        assert x["flags"]["check_single_answer"] is (answer in {*ge.CLOZE_GROUPS["be"], *ge.CLOZE_GROUPS["do"]})


@pytest.mark.parametrize("en", ["I like green tea.", "She's very happy.", "You should do that now."])
def test_cloze_only_closed_class_whole_words(en):
    assert ge.make_cloze(_cand(en)) is None


def test_cloze_skips_word_that_appears_twice():
    assert ge.make_cloze(_cand("Is it what it is?")) is None


def test_translate_accepts_reference_other_translations_and_contractions():
    for x in _of("translate_vi_en"):
        key = x["answer_key"]
        assert key["reference"] == x["source_en"] and key["reference"] in key["accepted"] and x["prompt_payload"] == {"source_vi": x["source_vi"]}
    accepted = {normalize_answer(a, NORM) for a in ge.make_translate(_cand("I'm sorry.", other_translations=["I am so sorry."]))[1]["accepted"]}
    assert {"i'm sorry", "i am sorry", "i am so sorry", "i'm so sorry"} <= accepted


@pytest.mark.parametrize("en, expected", [
    ("I don't like it.", "I do not like it."), ("I do not like it.", "I don't like it."), ("It's good.", "It is good."),
    ("We'll see.", "We will see."), ("I can't swim.", "I cannot swim."), ("I won't go.", "I will not go."),
    ("I've seen it.", "I have seen it."), ("isn't it good?", "Isn't it good?")])
def test_variants(en, expected):
    assert expected in ge.variants([en])


@pytest.mark.parametrize("en, forbidden", [("He's gone home.", "He is gone home."), ("It's been raining.", "It is been raining."),
                                           ("You like it, don't you?", "You like it, do not you?"), ("Yes, I am.", "Yes, I'm."),
                                           ("I have a car.", "I've a car.")])
def test_variants_do_not_invent_bad_english(en, forbidden):
    assert forbidden not in ge.variants([en])


def test_deterministic_and_committed_file_matches():
    assert rc.json_bytes(ge.build(CANDS, LESSONS)) == rc.json_bytes(RESULT)
    committed = rc.read_json(rc.REVIEW_DIR / "gold_exercises_draft_v1.json")
    assert committed["items"] == ITEMS and committed["counts"] == RESULT["counts"]
    assert committed["source_sha256"]["gold_candidates"] == rc.sha256_text(rc.REVIEW_DIR / "gold_candidates_v1.json")
