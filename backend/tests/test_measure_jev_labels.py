"""Bước 7 (sau đăng ký): đo nhãn Jev từ ai_labels. Không gọi Jev; DB test."""
import json
import sys
from contextlib import nullcontext

import pytest

from scripts import measure_jev_labels as m
from tests.test_learning_api import bank  # noqa: F401  (bank là fixture)


def ex(status, doc="d1", level="A1", jev_lesson="d1", jev_level="A1"):
    return {"review_status": status, "document_id": doc, "level_code": level, "jev_lesson": jev_lesson, "jev_level": jev_level}


def test_per_class_f1_and_macro():
    pairs = [("article", "article"), ("article", "tense_form"), ("tense_form", "tense_form"), ("tense_form", "made_up")]
    r = m.per_class_f1(pairs)
    assert r["agreement"]["hits"] == 2 and r["agreement"]["n"] == 4
    assert r["classes"]["article"] == {"support": 2, "precision": 1.0, "recall": 0.5, "f1": pytest.approx(2 / 3)}
    assert r["classes"]["tense_form"]["precision"] == 0.5 and r["macro_f1"] == pytest.approx((2 / 3 + 0.5) / 2)
    assert m.per_class_f1([])["macro_f1"] is None


def test_confusion_matrix():
    assert m.confusion_matrix([("A1", "A1"), ("A1", "A2"), ("A2", "A2"), ("A1", "A2")]) == {"A1": {"A1": 1, "A2": 2}, "A2": {"A2": 1}}


def test_direction1_without_rejected_cannot_conclude():
    r = m.exercise_report([ex("approved"), ex("approved", jev_level="A2")])
    assert r["approved"]["lesson_match"]["rate"] == 1.0 and r["approved"]["level_match"]["rate"] == 0.5
    assert r["value_verdict"].startswith("CHƯA ĐO ĐƯỢC")


def test_direction1_level_mismatch_is_not_disagreement():
    r = m.exercise_report([ex("approved", jev_level="B1"), ex("rejected_by_human", jev_level="A2")])
    assert r["disagree_approved"]["hits"] == 0 and r["disagree_rejected"]["hits"] == 0
    assert r["approved"]["level_match"]["rate"] == 0.0  # cấp độ vẫn được đo riêng


def test_direction1_no_more_disagreement_on_rejected_means_no_value():
    items = [ex("approved", jev_lesson="d2"), ex("approved")] + [ex("rejected_by_human")] * 12 + [ex("rejected_by_human", jev_level="B1")] * 12
    assert m.exercise_report(items)["value_verdict"].startswith("KHÔNG CÓ GIÁ TRỊ")  # 50% so với 50%


@pytest.mark.parametrize("n_rejected,expected", [(4, "CHƯA KẾT LUẬN"), (30, "CÓ TÍN HIỆU")])
def test_direction1_signal_needs_enough_rejected(n_rejected, expected):
    items = [ex("approved")] * 18 + [ex("approved", jev_level="B1")] * 2 + [ex("rejected_by_human", jev_lesson="d9")] * n_rejected
    assert m.exercise_report(items)["value_verdict"].startswith(expected)


def test_direction2_vs_gemini_and_human():
    items = [
        {"attempt_id": "a1", "graded_by": "llm", "gemini": ["article"], "default": "article", "jev": "article"},
        {"attempt_id": "a2", "graded_by": "llm", "gemini": ["other"], "default": "article", "jev": "tense_form"},
        {"attempt_id": "a3", "graded_by": "llm", "gemini": ["word_order", "article"], "default": "article", "jev": "article"},
        {"attempt_id": "a4", "graded_by": "rule", "gemini": [], "default": "article", "jev": "article"},
    ]
    r = m.error_report(items, {"a2": "tense_form", "a4": "article"})
    assert r["vs_gemini_main"]["agreement"]["n"] == 3 and r["vs_gemini_main"]["agreement"]["hits"] == 1
    assert r["vs_gemini_any"]["hits"] == 2
    assert r["gemini_other"] == {"n": 1, "jev_specific": 1, "note": r["gemini_other"]["note"]}
    assert r["rule_graded"]["jev_equals_default"]["rate"] == 1.0
    assert r["human_gold"]["n"] == 2 and r["human_gold"]["target"] == 100
    assert r["human_gold"]["jev_vs_human"]["agreement"]["rate"] == 1.0
    assert r["human_gold"]["gemini_vs_human"]["agreement"]["rate"] == 0.0  # Gemini ghi "other", người ghi tense_form


def test_human_labels_outside_taxonomy_are_skipped(tmp_path):
    p = tmp_path / "nhan.csv"
    p.write_text("attempt_id,error_type\na1,article\na2,made_up\na3,\n", encoding="utf-8")
    assert m.load_human_labels(p, {"article"}) == {"a1": "article"}


def test_main_counts_by_default_and_reports_with_flag(monkeypatch, capsys, tmp_path, db_session, bank):
    from app.services import ai_labels

    bank["mcq"].review_status = "approved"
    for kind, value in (("lesson", "gram-en-a1-articles-003"), ("level", "A2")):
        ai_labels.record(db_session, target_kind="exercise", target_id=bank["mcq"].exercise_id, kind=kind, value=value,
                         probability=0.6, model="jev-1.16.0")
    monkeypatch.setattr(m, "open_session", lambda: nullcontext(db_session))
    monkeypatch.setattr(m, "ROOT", tmp_path)
    (tmp_path / "experiments").mkdir()

    monkeypatch.setattr(sys, "argv", ["measure_jev_labels.py"])
    assert m.main() == 0
    out = capsys.readouterr().out
    assert "approved 1" in out and "--report" in out and "100" in out
    assert list((tmp_path / "experiments").iterdir()) == []  # chỉ đếm: không ghi file

    monkeypatch.setattr(sys, "argv", ["measure_jev_labels.py", "--report"])
    assert m.main() == 0
    out = capsys.readouterr().out
    assert "Khớp bài học: 100%" in out and "Khớp cấp độ: 0%" in out and "CHƯA ĐO ĐƯỢC" in out and "CHƯA ĐỦ CHUẨN" in out
    [saved] = (tmp_path / "experiments").iterdir()
    data = json.loads(saved.read_text(encoding="utf-8"))
    assert data["label"] == "sau đăng ký" and data["direction1"]["approved"]["level_confusion"] == {"A1": {"A2": 1}}


def test_measure_never_imports_jev_client():
    source = (m.ROOT / "scripts" / "measure_jev_labels.py").read_text(encoding="utf-8")
    assert "make_labeler" not in source and "JevLabeler" not in source and "httpx" not in source
