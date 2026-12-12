"""Tuần 13 – Lượt 8 (A): phân tích lỗi theo khâu. Hàm thuần + dữ liệu giả; một test đọc (chỉ đọc) kết quả đóng băng để đối chiếu.
0 LLM, 0 Qdrant, 0 DB."""
from __future__ import annotations

import importlib
import sys

import pytest

from app.core.config import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
se = importlib.import_module("analysis_stage_errors")
rc = importlib.import_module("review_common")

A1, A1B, A2, B1 = "gram-en-a1-be-001", "gram-en-a1-articles-003", "gram-en-a2-past-simple-006", "gram-en-b1-passive-voice-028"


# ---------- hạng, trúng, loại lỗi ----------


@pytest.mark.parametrize("rank, expected", [(1, {1: True, 3: True, 5: True}), (3, {1: False, 3: True, 5: True}),
                                            (4, {1: False, 3: False, 5: True}), (6, {1: False, 3: False, 5: False}),
                                            (None, {1: False, 3: False, 5: False})])
def test_hits(rank, expected):
    assert se.hits(rank) == expected


def test_main_k_is_three():
    assert se.MAIN_K == 3


@pytest.mark.parametrize("rank, gold, valid, expected", [
    (3, A1, [A1], None), (4, A1, [A1], "đáp án ở hạng 4 (> 3)"), (None, A1, [A1], "đáp án không có trong top-10"),
    (None, None, [], None), (5, A1, [A1, A1B], "truy vấn mơ hồ: nhiều bài hợp lệ")])
def test_miss_type(rank, gold, valid, expected):
    assert se.miss_type(rank, gold, [], valid) == expected


@pytest.mark.parametrize("gold, top, expected", [(A1, [A1, A2], None), (A1, [A1B, A1], "bài sai cùng cấp độ"),
                                                 (A1, [B1, A1], "bài sai khác cấp độ"), (A1, [], "không trả về bài nào"),
                                                 (None, [A1], None)])
def test_top1_relation(gold, top, expected):
    assert se.top1_relation(gold, top) == expected


def test_level_of():
    assert (se.level_of(A1), se.level_of(B1), se.level_of(None), se.level_of("la")) == ("A1", "B1", None, None)


# ---------- nhóm hình thức (quy tắc thô) ----------


@pytest.mark.parametrize("query, language, expected", [
    ("Khi nao dung thi hien tai don", "vi", True), ("Khi nào dùng thì hiện tại đơn", "vi", False),
    ("When do I use the past simple?", "en", False)])
def test_no_diacritics(query, language, expected):
    assert se.no_diacritics(query, language) is expected


@pytest.mark.parametrize("query, language, expected", [
    ("Câu 'She enjoys to cook' có đúng không?", "vi", True), ("What's wrong with 'He goes usually to work'?", "en", True),
    ("He drives very careful có đúng không?", "vi", True), ("Thì hiện tại đơn là gì?", "vi", False),
    ("What is the zero conditional used for?", "en", False), ("Tôi không đeo 'cà vạt' đâu", "vi", False)])
def test_english_example(query, language, expected):
    assert se.has_english_example(query, language) is expected


def test_title_overlap_and_length():
    assert se.title_overlap("How do I form comparative adjectives?", "Comparative adjectives")
    assert not se.title_overlap("The bag is heavy", "The verb be: am, is, and are")
    assert [se.length_bucket(" ".join(["w"] * n)) for n in (7, 8, 15, 16)] == ["ngắn (≤7 từ)", "vừa (8–15 từ)", "vừa (8–15 từ)", "dài (>15 từ)"]


# ---------- bảng tổng hợp ----------


def _run(per_method: dict[str, list[tuple[str, str | None, int | None, list[str]]]], keywords=False) -> dict:
    return {"results": [{"method": m, "index_keywords_vi": keywords, "per_query": [
        {"query_id": q, "gold": g, "gold_rank": r, "top3": t} for q, g, r, t in items]} for m, items in per_method.items()]}


QUERIES = {"q1": {"query": "Khi nao dung be", "language": "vi", "query_type": "terminology", "document_id": A1},
           "q2": {"query": "How do I say this in the passive?", "language": "en", "query_type": "semantic", "document_id": B1},
           "q3": {"query": "Không có bài", "language": "vi", "query_type": "semantic", "document_id": None, "expected": "none"}}
TITLES = {A1: "The verb be", B1: "The passive voice"}
RUN = _run({"dense": [("q1", A1, 1, [A1]), ("q2", B1, 2, [A2, B1]), ("q3", None, None, [A2])],
            "hybrid": [("q1", A1, 4, [A1B, A2, B1]), ("q2", B1, 1, [B1]), ("q3", None, None, [A2])],
            "bm25": [("q1", A1, None, [A2]), ("q2", B1, 1, [B1]), ("q3", None, None, [])]})


def _rows(run=RUN):
    return se.retrieval_rows(run, QUERIES, TITLES, "test")


def test_rows_and_keyword_configs_are_skipped():
    rows = _rows({"results": RUN["results"] + _run({"dense": [("q1", A1, 9, [A2])]}, keywords=True)["results"]})
    assert len(rows) == 9
    r = next(x for x in rows if x["method"] == "hybrid" and x["query_id"] == "q1")
    assert (r["rank"], r["hit@3"], r["miss_type"], r["top1_relation"], r["khong_dau"]) == (4, False, "đáp án ở hạng 4 (> 3)", "bài sai cùng cấp độ", True)
    assert next(x for x in rows if x["query_id"] == "q3")["hit@3"] is None


def test_by_group_counts_only_answerable_queries():
    table = se.by_group(_rows())["test"]
    assert table["tất cả"]["dense"] == {"n": 2, "hit@1": 1, "hit@3": 2, "miss@3": 0}
    assert table["tất cả"]["hybrid"] == {"n": 2, "hit@1": 1, "hit@3": 1, "miss@3": 1}
    assert table["tiếng Việt không dấu"]["hybrid"]["miss@3"] == 1 and "tiếng Việt không dấu" in table


def test_disagreements_direction_and_bm25_rank():
    d = se.disagreements(_rows())["test"]
    assert list(d) == ["dense_trung_hybrid_truot"]
    item = d["dense_trung_hybrid_truot"][0]
    assert (item["query_id"], item["rank_dense"], item["rank_hybrid"], item["rank_bm25"]) == ("q1", 1, 4, None)
    flipped = se.disagreements(_rows(), a="hybrid", b="dense")["test"]
    assert list(flipped) == ["dense_trung_hybrid_truot"] and flipped["dense_trung_hybrid_truot"][0]["query_id"] == "q1"


# ---------- khâu 3–4 ----------


def _m(**kw):
    return {"ok": True, "refusal": False, "gold_retrieved": True, "gold_cited": True, "had_invalid_citation": False, **kw}


@pytest.mark.parametrize("expected, metrics, stage", [
    ("document", _m(), "đạt (trích đúng bài)"),
    ("document", _m(gold_retrieved=False, gold_cited=False), "khâu 2: bài đúng không nằm trong 3 nguồn đưa cho LLM"),
    ("document", _m(gold_cited=False), "khâu 3: có bài đúng nhưng không trích dẫn bài đó"),
    ("document", _m(refusal=True, gold_cited=False), "khâu 3: từ chối dù đã có bài đúng"),
    ("document", _m(had_invalid_citation=True), "khâu 4: có trích dẫn không hợp lệ bị loại"),
    ("none", _m(refusal=True), "đạt (từ chối đúng)"), ("none", _m(), "khâu 3: không từ chối khi bài học không có"),
    ("document", _m(ok=False), "lỗi hệ thống (không có câu trả lời)")])
def test_answer_stage(expected, metrics, stage):
    assert se.answer_stage({"expected": expected}, metrics) == stage


def test_rewrite_effect():
    def res(rewrite, ranks):
        return {"method": "hybrid", "rewrite": rewrite, "per_query": [{"query_id": q, "gold": A1, "gold_rank": r} for q, r in ranks.items()]}
    b1 = {"results": [res("none", {"a": 5, "b": 1, "c": None}), res("both", {"a": 2, "b": 4, "c": None})]}
    got = se.rewrite_effect(b1)["both"]
    assert got == {"n": 3, "truot_khi_khong_viet_lai": 2, "duoc_sua_khi_viet_lai": ["a"], "bi_hong_khi_viet_lai": ["b"]}


# ---------- đối chiếu kết quả đóng băng (chỉ đọc) ----------


def test_reproduces_frozen_recall_at_3_and_writes_only_outside_frozen_dirs(tmp_path, monkeypatch):
    result = se.build()
    for split, path in (("test", se.TEST_RUN), ("dev", se.DEV_RUN)):
        frozen = {r["method"]: r["overall"] for r in rc.read_json(path)["results"] if not r.get("index_keywords_vi")}
        for method, cell in result["by_group"][split]["tất cả"].items():
            assert cell["n"] == frozen[method]["n"] and round(cell["hit@3"] / cell["n"], 4) == frozen[method]["recall@3"]
            assert round(cell["hit@1"] / cell["n"], 4) == frozen[method]["recall@1"]
    assert result["stages"]["3_sinh_cau_tra_loi"]["dev"].startswith("CHƯA KIỂM CHỨNG") and result["label"] == rc.LABEL
    with pytest.raises(rc.FrozenPathError):
        rc.ensure_writable(rc.ROOT / "experiments" / "stage_errors_v1.json")
    monkeypatch.setattr(se, "OUT_DIR", tmp_path)
    monkeypatch.setattr(se, "OUT_JSON", tmp_path / "s.json")
    monkeypatch.setattr(se, "OUT_CSV", tmp_path / "s.csv")
    assert se.main() == 0 and (tmp_path / "s.json").exists() and (tmp_path / "s.csv").read_text(encoding="utf-8-sig").startswith("split,")
