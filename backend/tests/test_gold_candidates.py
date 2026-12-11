"""Tuần 13 – Lượt 6 (D2): chọn câu ứng viên bộ vàng. Quy tắc thuần, 0 LLM, 0 DB."""
from __future__ import annotations

import importlib
import sys

import pytest

from app.core.config import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
gc = importlib.import_module("build_gold_candidates")
rc = importlib.import_module("review_common")

PAIRS = rc.read_json(rc.TATOEBA)["items"]
LESSONS = rc.load_corpus()
BY_ID = {x["document_id"]: x for x in LESSONS}
RANKS = rc.read_json(rc.NGSL)["ranks"]
FILTERS = dict(gc.FILTERS)
RESULT = gc.build(PAIRS, LESSONS, RANKS)


@pytest.mark.parametrize("name, en, vi, ok", [
    ("4_9_tu", "I like green tea.", "Tôi thích trà xanh.", True),
    ("4_9_tu", "I like tea.", "Tôi thích trà.", False),
    ("4_9_tu", "I like to drink tea with my mother every day.", "Tôi thích trà.", False),
    ("khong_chu_so", "I have two cats.", "Tôi có hai con mèo.", True),
    ("khong_chu_so", "I have 2 cats.", "Tôi có hai con mèo.", False),
    ("khong_chu_so", "I have two cats.", "Tôi có 2 con mèo.", False),
    ("khong_ten_rieng", "I work on Monday in May.", "x", True),
    ("khong_ten_rieng", "Yesterday I met Tom.", "x", False),
    ("khong_ten_rieng", "Tom is my friend.", "x", False),
    ("khong_ten_rieng", "I live in Hanoi.", "x", False),
    ("phu_hop_tre_em", "I like my school.", "Tôi thích trường.", True),
    ("phu_hop_tre_em", "He has a gun.", "Anh ấy có súng.", False),
    ("phu_hop_tre_em", "You are here.", "Mày ở đây.", False),
    ("vi_co_dau", "x", "Tôi thích trà.", True),
    ("vi_co_dau", "x", "Toi thich tra.", False),
    ("mot_cau_du_dau_ket_thuc", "I like tea.", "Tôi thích trà.", True),
    ("mot_cau_du_dau_ket_thuc", "I like tea", "Tôi thích trà.", False),
    ("mot_cau_du_dau_ket_thuc", "I like tea. Do you?", "Tôi thích trà.", False),
    ("mot_cau_du_dau_ket_thuc", "Do you like tea?", "Bạn thích trà.", False),
    ("ngsl_90", "The children were happy.", "x", True),
    ("ngsl_90", "The walrus ate my sandwich.", "x", False),
    ("khong_guong", "I like green tea.", "Tôi thích trà xanh.", True),
    ("khong_guong", "I like (green) tea.", "Tôi thích trà xanh.", False),
    ("khong_guong", "I like green tea…", "Tôi thích trà xanh.", False),
    ("khong_guong", "I like green tea.", "Tôi có thể sẽ có thể thích trà.", False),
    ("khong_guong", "Is it good?", "Cậu có nghĩ rằng cái này có thể sẽ là tốt không?", False),
    ("khong_guong", "I like tea.", "Tôi rất là thích uống trà xanh.", False),
])
def test_filters(name, en, vi, ok):
    assert FILTERS[name]({"en": en, "vi": vi}, RANKS) is ok


def test_every_filter_is_applied_in_build():
    """Nguồn giả: một câu tốt, mỗi câu còn lại vi phạm đúng một luật → chỉ câu tốt vào mẫu."""
    good = {"id": "ok", "en": "She is reading a book.", "vi": "Cô ấy đang đọc sách."}
    bad = [("w", "He is good.", "Anh ấy tốt lắm."), ("d", "She is reading 2 books.", "Cô ấy đang đọc hai quyển."),
           ("n", "Mary is reading a book.", "Chị ấy đang đọc truyện."), ("k", "He is buying a gun.", "Anh ấy đang mua đồ."),
           ("v", "She is eating an apple.", "Co ay dang an cam."), ("e", "She is eating an apple", "Cô ấy đang ăn táo."),
           ("g", "She is eating a walrus.", "Cô ấy đang ăn thịt."), ("x", "She is reading (a) book.", "Cô ấy đang ăn quả.")]
    got = gc.build([good, *({"id": i, "en": e, "vi": v} for i, e, v in bad)], LESSONS, RANKS)
    assert [c["source_pair_id"] for c in got["items"]] == ["ok"]
    assert [s["con_lai"] for s in got["filter_steps"]][:9] == [9, 8, 7, 6, 5, 4, 3, 2, 1]


@pytest.mark.parametrize("en, doc", [
    ("She is very happy today.", "gram-en-a1-be-001"), ("He works in a bank.", "gram-en-a1-present-simple-002"),
    ("There is a cat here.", "gram-en-a1-there-be-005"), ("I can swim very far.", "gram-en-a1-can-ability-019"),
    ("She usually walks to school.", "gram-en-a1-frequency-adverbs-021"), ("These books are mine.", "gram-en-a1-demonstratives-020"),
    ("We went to the beach.", "gram-en-a2-past-simple-006"), ("She is reading a book.", "gram-en-a2-present-continuous-007"),
    ("He is taller than me.", "gram-en-a2-comparatives-009"), ("We are going to visit our aunt.", "gram-en-a2-going-to-010"),
    ("I have never seen snow.", "gram-en-a2-present-perfect-011"), ("She is the tallest student.", "gram-en-a2-superlatives-022"),
    ("They were playing football.", "gram-en-a2-past-continuous-023"), ("I think it will rain.", "gram-en-a2-will-future-024"),
    ("She finished doing her homework.", "gram-en-a2-verb-patterns-025"), ("He speaks English very slowly.", "gram-en-a2-adverbs-manner-026"),
    ("You must stop at once.", "gram-en-b1-modals-013"), ("If it rains, we will stay home.", "gram-en-b1-first-conditional-014"),
    ("The man who lives here is kind.", "gram-en-b1-relative-clauses-015"), ("If I had money, I would travel.", "gram-en-b1-second-conditional-027"),
    ("English is spoken here.", "gram-en-b1-passive-voice-028"), ("He said that he was tired.", "gram-en-b1-reported-speech-029"),
    ("I used to play football.", "gram-en-b1-used-to-030"), ("They had left before noon.", "gram-en-b1-past-perfect-031"),
    ("This coffee is too hot.", "gram-en-b1-too-enough-032"), ("If you heat ice, it melts.", "gram-en-b1-zero-conditional-033"),
    ("I have lived here for two years.", "gram-en-b1-present-perfect-past-012"),
])
def test_assign_lesson_by_grammar(en, doc):
    got = gc.assign(en, BY_ID)
    assert got["proposed_document_id"] == doc and got["proposed_level"] == BY_ID[doc]["level"]


@pytest.mark.parametrize("en", ["You could have told me.", "I wish you were here.", "Good morning, dear old sir.", "She might be late.", "I should've asked for help."])
def test_unmatched_grammar_is_dropped(en):
    assert gc.assign(en, BY_ID) is None


def test_highest_level_wins_and_level_comes_from_grammar_not_vocabulary():
    got = gc.assign("My father said he was happy.", BY_ID)  # sở hữu A1 + quá khứ A2 + tường thuật B1
    assert got["proposed_level"] == "B1" and {"possessive", "past_simple", "reported_speech"} <= set(got["rule_ids"])
    source = {p["id"]: p for p in PAIRS}
    assert any(c["proposed_level"] != source[c["source_pair_id"]]["level"] for c in RESULT["items"])
    for c in RESULT["items"]:
        assert c["proposed_level"] == BY_ID[c["proposed_document_id"]]["level"]


def test_all_rules_point_to_real_lessons_and_unknown_is_refused(monkeypatch):
    assert {r.document_id for r in gc.RULES} <= set(BY_ID)
    monkeypatch.setattr(gc, "RULES", (*gc.RULES, gc.Rule("x", "gram-en-a1-khong-co-999", r"\bzzz\b")))
    with pytest.raises(ValueError, match="khong-co-999"):
        gc.build(PAIRS[:5], LESSONS, RANKS)


def test_sample_is_stratified_capped_and_from_source():
    items = RESULT["items"]
    assert RESULT["sample_by_level"] == {"A1": 50, "A2": 50, "B1": 50}
    assert max(RESULT["sample_by_document"].values()) <= 8 and sum(RESULT["sample_by_document"].values()) == 150
    source = {p["id"]: (p["en"], p["vi"]) for p in PAIRS}
    assert all(source[c["source_pair_id"]] == (c["en"], c["vi"]) for c in items)
    assert len({c["candidate_id"] for c in items}) == 150 and len({rc.squash(c["vi"]) for c in items}) == 150
    for c in items:
        assert all(fn(c, RANKS) for _, fn in gc.FILTERS), c
        assert c["review_status"] == "unreviewed" and c["ngsl_coverage"] >= 0.9


def test_cap_eight_per_lesson_even_when_only_one_lesson():
    cands = [{"proposed_level": "A1", "proposed_document_id": "d", "source_pair_id": str(i)} for i in range(40)]
    assert len(gc.stratified_sample(cands)) == 8


def test_deterministic_and_seed_matters():
    again = gc.build(list(reversed(PAIRS)), LESSONS, RANKS)
    assert rc.json_bytes(again["items"]) == rc.json_bytes(RESULT["items"])
    assert rc.json_bytes(gc.build(PAIRS, LESSONS, RANKS)) == rc.json_bytes(RESULT)
    other = gc.build(PAIRS, LESSONS, RANKS, seed=1)
    assert [c["candidate_id"] for c in other["items"]] != [c["candidate_id"] for c in RESULT["items"]]


def test_committed_file_matches_code_and_seed():
    assert rc.SEED == 20261211 == RESULT["config"]["seed"]
    committed = rc.REVIEW_DIR / "gold_candidates_v1.json"
    assert committed.read_bytes().replace(b"\r\n", b"\n") == rc.json_bytes(RESULT)


def test_other_translations_are_kept():
    with_alts = [c for c in RESULT["items"] if c["other_translations"]]
    assert with_alts and all(c["en"] not in c["other_translations"] for c in with_alts)
