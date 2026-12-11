"""Tuần 13 – Lượt 6 (D1): lint dữ liệu — mỗi luật một ca cài lỗi sẵn; lint không sửa nguồn. 0 LLM, 0 DB."""
from __future__ import annotations

import copy
import hashlib
import importlib
import sys

import pytest

from app.core.config import PROJECT_ROOT
from app.core.languages import get_language_config

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
lint = importlib.import_module("data_lint")
rc = importlib.import_module("review_common")


def _place(qid="place-en-a1-g01", **kw):
    return {"question_id": qid, "level_code": "A1", "category": "grammar", "topic": "Be", "question_text": f"Câu {qid}",
            "options": ["am", "is", "are", "be"], "correct_answer": "is", "explanation": "vì vậy", **kw}


def _rules(rep):
    return set(rep.findings)


def test_placement_clean_has_no_findings():
    items = [_place(f"place-en-a1-g0{i}", correct_answer=o) for i, o in enumerate(["am", "is", "are", "be"])]
    assert _rules(lint.lint_placement(items)) == set()


@pytest.mark.parametrize("change, rule", [
    ({"correct_answer": "was"}, "answer_not_exactly_one_option"),
    ({"options": ["is", "IS ", "are", "be"]}, "answer_not_exactly_one_option"),
    ({"options": ["is", "am", "am", "be"]}, "duplicate_options"),
    ({"options": ["is", "am", "be"]}, "not_four_options"),
    ({"level_code": "C2"}, "invalid_level"),
    ({"level_code": "B1"}, "invalid_level"),
    ({"category": "nghe"}, "invalid_topic"),
    ({"topic": " "}, "invalid_topic"),
    ({"explanation": "  "}, "empty_explanation"),
])
def test_placement_rules(change, rule):
    assert rule in _rules(lint.lint_placement([_place(**change)]))


def test_placement_duplicate_question_and_skewed_position():
    items = [_place(f"place-en-a1-g0{i}", question_text="She ___ here." if i < 2 else f"c{i}") for i in range(8)]
    rep = lint.lint_placement(items)
    assert rep.findings["duplicate_question"]["count"] == 1
    assert {i["id"] for i in rep.findings["answer_position_skewed"]["items"]} == {"A", "B", "C", "D"}


LESSONS = [{"document_id": "doc-1", "level": "A1", "title": "The Verb Be"}]


def _query(qid="q1", **kw):
    return {"query_id": qid, "query": f"hỏi {qid}", "document_id": "doc-1", "expected": "document", "query_type": "semantic", "split": "dev", **kw}


def _ql(*queries, split=None):
    return lint.lint_queries("x_v2", list(queries), LESSONS, split or {q["query_id"]: "dev" for q in queries})


def test_queries_clean():
    assert _rules(_ql(_query())) == set()


@pytest.mark.parametrize("change, rule", [
    ({"document_id": "doc-404"}, "unknown_document"),
    ({"document_id": None}, "unknown_document"),
    ({"expected": "none"}, "none_query_has_document"),
    ({"split": "test"}, "split_mismatch"),
    ({"query": "the verb BE!"}, "query_equals_title"),
])
def test_query_rules(change, rule):
    assert rule in _rules(_ql(_query(**change)))


def test_query_duplicates_missing_and_uncovered_lesson():
    assert "duplicate_query" in _rules(_ql(_query("q1", query="Hỏi gì?"), _query("q2", query="hỏi gì")))
    assert "split_id_missing" in _rules(_ql(_query(), split={"q1": "dev", "q9": "test"}))
    assert "lesson_without_query" in _rules(_ql(_query(expected="none", document_id=None)))


def test_split_recomputed_from_manifest_rule_matches_frozen_file():
    manifest, v1 = rc.read_json(rc.SPLIT_V2), rc.read_json(rc.SPLIT_V1)
    qs = rc.read_json(rc.QUERIES_V2)["queries"]
    got = lint.expected_split_v2(qs, v1, manifest["seed"], manifest["test_fraction"])
    assert got == {q["query_id"]: q["split"] for q in qs}


def _grade(iid="g1", **kw):
    return {"item_id": iid, "exercise_type": "error_correction", "prompt": {"sentence": "He play football."},
            "answer_key": {"accepted": ["He plays football."]}, "learner_answer": "He plays football.", "case": "correct",
            "expected_verdict": "correct", "expected_is_correct": True, "rule_expected": "correct", **kw}


def _gl(*items):
    return lint.lint_grading(list(items), get_language_config("en"))


def test_grading_clean_and_case_variant_is_not_duplicate():
    assert _rules(_gl(_grade(), _grade("g2", learner_answer="he plays football", case="correct_case_punct"))) == set()


@pytest.mark.parametrize("change, rule", [
    ({"rule_expected": "needs_llm"}, "rule_expected_mismatch"),
    ({"expected_is_correct": False}, "verdict_flag_inconsistent"),
    ({"learner_answer": "He played football."}, "correct_case_not_accepted"),
    ({"expected_verdict": "incorrect", "expected_is_correct": False}, "accepted_answer_marked_wrong"),
    ({"expected_verdict": "incorrect", "expected_is_correct": False}, "verdict_contradicts_rule"),
    ({"learner_answer": "He go.", "case": "unchanged"}, "unchanged_case_differs"),
    ({"learner_answer": "He playing football.", "case": "new_error", "expected_verdict": "partially", "expected_is_correct": False, "rule_expected": "needs_llm"}, "needs_human"),
])
def test_grading_rules(change, rule):
    assert rule in _rules(_gl(_grade(**change)))


def test_grading_duplicate():
    assert "duplicate_item" in _rules(_gl(_grade("g1"), _grade("g2")))


def _tat(iid="t1", en="I like tea.", vi="Tôi thích trà.", **kw):
    return {"id": iid, "en": en, "vi": vi, "level": "A1", **kw}


def test_tatoeba_clean():
    assert _rules(lint.lint_tatoeba([_tat()])) == set()


@pytest.mark.parametrize("change, rule", [
    ({"vi": "Toi thich tra."}, "vi_without_diacritics"),
    ({"en": "I have 2 cats."}, "has_digit"),
    ({"vi": "Tôi có 2 con mèo."}, "has_digit"),
    ({"en": "I met Tom."}, "proper_name"),
    ({"en": "Tom's here."}, "proper_name"),
    ({"en": "I hate war."}, "not_for_kids"),
    ({"vi": "Mày thích trà à?"}, "not_for_kids"),
])
def test_tatoeba_rules(change, rule):
    assert rule in _rules(lint.lint_tatoeba([_tat(**change)]))


def test_tatoeba_duplicates_and_allowed_capitals():
    reps = lint.lint_tatoeba([_tat("a"), _tat("b", vi="Tôi thích trà!"), _tat("b", en="I work on Monday.", vi="Tôi làm việc.")])
    assert {"duplicate_en", "duplicate_vi", "duplicate_id"} <= _rules(reps)
    assert "proper_name" not in _rules(reps)


def test_run_reads_only_and_reports_every_set(tmp_path):
    before = {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in lint.SOURCES.items()}
    out = tmp_path / "r.json"
    assert lint.main(["--out", str(out)]) == 0
    assert {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in lint.SOURCES.items()} == before
    got = rc.read_json(out)
    assert set(got["reports"]) == {"placement_v1", "rag_queries_v1", "rag_queries_v2", "grading_v1", "tatoeba_en_vi"}
    assert "sau đăng ký" in got["label"]


def test_run_never_writes_next_to_sources(tmp_path):
    """Chạy trên BẢN SAO: nội dung từng file nguồn phải y nguyên sau khi lint."""
    copies = {}
    for k, p in lint.SOURCES.items():
        copies[k] = tmp_path / f"{k}.json"
        copies[k].write_bytes(p.read_bytes())
    before = {k: p.read_bytes() for k, p in copies.items()}
    lint.run(copies)
    assert {k: p.read_bytes() for k, p in copies.items()} == before
    assert len(list(tmp_path.iterdir())) == len(copies)


def test_writing_into_frozen_paths_is_refused():
    for p in (rc.PLACEMENT, rc.CORPUS, rc.ROOT / "experiments" / "x.json", rc.ROOT / "languages" / "en.yaml"):
        before = p.read_bytes() if p.exists() else None
        with pytest.raises(rc.FrozenPathError):
            rc.ensure_writable(p)
        with pytest.raises(rc.FrozenPathError):
            lint.main(["--out", str(p)])
        assert (p.read_bytes() if p.exists() else None) == before


def test_frozen_sources_have_no_hard_errors():
    """Chốt kết quả thật: bộ đóng băng không có lỗi chắc chắn (Tatoeba có 4 cặp trùng câu Anh, đã ghi nhận)."""
    reps = lint.run()["reports"]
    assert {n: r["errors"] for n, r in reps.items()} == {
        "placement_v1": 0, "rag_queries_v1": 0, "rag_queries_v2": 0, "grading_v1": 0, "tatoeba_en_vi": 4}
    broken = copy.deepcopy(rc.read_json(rc.PLACEMENT))
    broken[0]["correct_answer"] = "không có"
    assert lint.lint_placement(broken).count("error") >= 1
