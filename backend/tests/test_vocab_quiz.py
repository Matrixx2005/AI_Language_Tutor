"""Câu hỏi ôn từ vựng (hàm thuần) và dữ liệu bộ chủ đề."""
from __future__ import annotations

import random
import re

import pytest

from app import i18n
from app.learning import vocab_catalog
from app.learning import vocab_quiz as q
from app.learning.dictation import CHILD_UNSAFE_WORDS
from app.services.week10 import VocabBook

WORDS, SETS = vocab_catalog.load_topic_data()


def _entry(word, meaning, pos="noun", level="A1", en="", vi=""):
    return {"word": word, "meaning_vi": meaning, "pos": pos, "level": level, "examples": [{"en": en, "vi": vi}] if en else []}


TICKET = _entry("ticket", "vé", en="I bought a ticket to Hue.", vi="Tôi đã mua một vé đi Huế.")
POOL = [TICKET, _entry("house", "ngôi nhà"), _entry("home", "nhà"), _entry("map", "bản đồ"), _entry("go", "đi", pos="verb"), _entry("key", "chìa khóa")]


# ---------- dữ liệu ----------

def test_topic_data_is_complete_and_child_safe():
    assert {s["id"] for s in SETS if s["kind"] == "topic"} == {"travel", "daily", "food", "health", "education", "technology", "work", "environment"}
    assert all(len(s["words"]) >= 49 for s in SETS if s["kind"] == "topic")
    assert all(len(s["words"]) >= 25 for s in SETS if s["kind"] == "kids")
    for s in SETS:
        assert len(set(s["words"])) == len(s["words"]) and set(s["words"]) <= set(WORDS), s["id"]
        assert not i18n.has_vietnamese(i18n.to_english(s["title_vi"])), s["title_vi"]
    for w, e in WORDS.items():
        assert e["meaning_vi"] and e["example_vi"] and e["level"] in ("A1", "A2", "B1") and e["pos"] in ("noun", "verb", "adj", "adv"), w
        # "bone" dùng câu có "bones" theo người duyệt: không làm câu điền từ, hỏi Việt → Anh.
        assert w == "bone" or q.blank_sentence(e["example_en"], w).count(q.BLANK) == 1, w
    child = VocabBook(False, child=True)
    for w, e in child.topics.items():
        assert not set(re.findall("[a-z]+", e["example_en"].lower())) & CHILD_UNSAFE_WORDS, w
    assert "blood" not in child.topics and all("blood" not in s["words"] for s in child.topic_sets) and "blood" in VocabBook(False).topics
    assert all(len(s["words"]) >= 25 for s in child.topic_sets if s["kind"] == "kids")


def test_kids_and_adults_each_see_one_meaning_everywhere():
    adult, child = VocabBook(False), VocabBook(False, child=True)
    assert adult.entry("book")["meaning_vi"].startswith("đặt trước") and child.entry("book")["meaning_vi"] == "quyển sách"
    where = lambda book, kind: {w for s in book.topic_sets if s["kind"] == kind for w in s["words"]}  # noqa: E731
    assert "book" in where(adult, "topic") and "book" not in where(adult, "kids")
    assert "book" in where(child, "kids") and "book" not in where(child, "topic")
    # Cùng nghĩa, chỉ khác câu ví dụ thì vẫn nằm ở cả hai loại bộ.
    assert "map" in where(adult, "kids") and "map" in where(child, "topic")
    for w, e in WORDS.items():
        if kids := e.get("kids"):
            assert q.blank_sentence(kids["example_en"], w).count(q.BLANK) == 1, w


def test_every_set_word_can_be_shown_and_asked():
    book = VocabBook(show_unreviewed=True)
    for s in book.sets(child=False):
        for w in s["words"]:
            entry = book.entry(w)
            assert entry and entry["examples"], w
            assert not vocab_catalog.is_function_word(w, entry["pos"]), w
    assert book.entry("the") is None and book.entry("of") is None


# ---------- dạng câu ----------

@pytest.mark.parametrize("box,child,expected", [
    (1, False, "en_vi"), (2, False, "vi_en"), (3, False, "cloze"), (4, False, "type"), (5, False, "listen_type"),
    (1, True, "en_vi"), (2, True, "vi_en"), (3, True, "cloze_choice"), (4, True, "listen_choose"), (5, True, "cloze_choice"),
])
def test_question_type_gets_harder_with_memory_and_children_never_type(box, child, expected):
    out = q.build_question("q1", TICKET, box, child=child, pool=POOL, rng=random.Random(1))
    assert out["type"] == expected
    if child:
        assert out["type"] in q.CHOICE_TYPES


def test_public_question_never_contains_the_answer():
    for box in (1, 2, 3, 4):
        full = q.build_question("q1", TICKET, box, child=False, pool=POOL, rng=random.Random(1))
        shown = q.public_question(full)
        assert not {"answer", "answer_id", "word"} & set(shown)
        if box in (3, 4):
            assert "ticket" not in str(shown)
    assert q.build_question("q", TICKET, 3, child=False, pool=POOL, rng=random.Random(1))["sentence"] == "I bought a _____ to Hue."


def test_cloze_without_a_matching_example_falls_back():
    assert q.build_question("q", _entry("map", "bản đồ"), 3, child=False, pool=POOL, rng=random.Random(1))["type"] == "vi_en"


def test_distractors_have_other_meanings_and_same_pos_first():
    for seed in range(20):
        picked = [e["word"] for e in q.pick_distractors(TICKET, POOL, random.Random(seed))]
        assert len(picked) == 3 and "ticket" not in picked and "go" not in picked
        assert not {"house", "home"} <= set(picked)  # "nhà" và "ngôi nhà" không cùng xuất hiện


# ---------- chấm ----------

@pytest.mark.parametrize("typed,expected", [
    ("ticket", "correct"), ("  Ticket. ", "correct"), ("tiket", "near"), ("tikcet", "near"), ("tickets", "near"),
    ("tacked", "wrong"), ("", "wrong"), ("vé", "wrong"),
])
def test_grade_typed(typed, expected):
    assert q.grade_typed("ticket", typed) == expected


def test_real_word_is_wrong_not_a_typo_and_spelling_variants_are_correct():
    assert q.grade_typed("form", "from", {"from"}) == "wrong"
    assert q.grade_typed("neighbor", "neighbour") == "correct"
    assert q.grade_typed("go", "so") == "wrong"  # từ quá ngắn: không coi là lỗi gõ


# ---------- duyệt bằng Excel ----------

def test_excel_review_round_trip(tmp_path):
    import importlib.util
    import json

    from app.core.config import PROJECT_ROOT

    spec = importlib.util.spec_from_file_location("vocab_topics_xlsx", PROJECT_ROOT / "scripts" / "vocab_topics_xlsx.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)

    file, data = tmp_path / "duyet.xlsx", tool.read()
    for w in data["words"]:
        w["review_status"] = "unreviewed"
    pack = tool.build_pack(data)
    pack.rows[0]["KET_QUA"], pack.rows[1]["KET_QUA"], pack.rows[2]["Nghia_tieng_Viet"] = "ĐẠT", "LOẠI", "nghĩa đã sửa"
    tool.write_pack(pack, file)
    assert tool.apply(data, file) == [] and tool.moved_sets(data, file) == []
    first, second, third = data["words"][:3]
    assert (first["review_status"], second["review_status"], third["review_status"], third["meaning_vi"]) == ("approved", "rejected", "unreviewed", "nghĩa đã sửa")
    out = tmp_path / "words.json"
    out.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    words, sets = vocab_catalog.load_topic_data(out)
    assert second["word"] not in words and all(second["word"] not in s["words"] for s in sets)

    pack.rows[0]["Cau_vi_du"] = "Câu này không có từ cần học."
    tool.write_pack(pack, file)
    assert "Dòng 2" in tool.apply(tool.read(), file)[0]
    assert tool.example_ok("Keep your bones strong.", "bone") and not tool.example_ok("A bone is a bone.", "bone")

    # Từ mới: chỉ nhận khi có --add, vào đúng bộ; dòng của bộ thiếu nhi không ghi đè bản người lớn.
    pack = tool.build_pack(tool.read())
    base = {c: pack.rows[0][c] for c in ("Tu_loai", "Cap_do", "Nghia_tieng_Viet", "Cau_vi_du", "Dich_cau_vi_du", "KET_QUA", "GHI_CHU")}
    pack.rows[:] = [{**base, "Bo_tu": "Du lịch", "Tu": "zebra crossing", "Cau_vi_du": "Use the zebra crossing."},
                    {**base, "Bo_tu": "Đồ chơi", "Tu": "airport", "Nghia_tieng_Viet": "sân bay đồ chơi", "Cau_vi_du": "My toy airport is big."}]
    tool.write_pack(pack, file)
    assert "zebra crossing" in tool.apply(tool.read(), file)[0]
    data = tool.read()
    assert tool.apply(data, file, add=True) == []
    by_word, by_title = {w["word"]: w for w in data["words"]}, {s["title_vi"]: s["words"] for s in data["sets"]}
    assert "zebra crossing" in by_title["Du lịch"] and by_word["zebra crossing"]["review_status"] == "approved"
    assert by_word["airport"]["meaning_vi"] == "sân bay" and by_word["airport"]["kids"]["example_en"] == "My toy airport is big."
    pack = tool.build_pack(tool.read())

    pack.rows[0]["Bo_tu"] = "Bộ khác"
    tool.write_pack(pack, file)
    assert len(tool.moved_sets(tool.read(), file)) == 1
