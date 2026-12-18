"""Từ mới mỗi ngày theo đúng trình độ hiện tại của người học (hàm thuần, 0 DB)."""
from __future__ import annotations

import pytest

from app.services.week10 import VocabBook, default_new_word_order, level_preference


def test_level_preference_order() -> None:
    assert sorted(["A1", "A2", "B1"], key=lambda lv: level_preference(lv, "B1")) == ["B1", "A2", "A1"]
    assert sorted(["A1", "A2", "B1"], key=lambda lv: level_preference(lv, "A2")) == ["A2", "A1", "B1"]
    assert sorted(["A1", "A2", "B1"], key=lambda lv: level_preference(lv, "A1")) == ["A1", "A2", "B1"]


def _first_learnable(book: VocabBook, order: list[str], n: int) -> list[dict]:
    cards = []
    for w in order:
        card = book.card(w)
        if card and card["examples"]:
            cards.append(card)
        if len(cards) == n:
            break
    return cards


@pytest.mark.parametrize("show_unreviewed", [False, True])
@pytest.mark.parametrize("level", ["A1", "A2", "B1"])
def test_adult_daily_words_match_current_level(level: str, show_unreviewed: bool) -> None:
    book = VocabBook(show_unreviewed)
    cards = _first_learnable(book, default_new_word_order(book, level, child=False), 10)
    assert len(cards) == 10 and all(c["level"] == level for c in cards), [(c["word"], c["level"]) for c in cards]


def test_after_current_level_runs_out_go_lower_first() -> None:
    book = VocabBook(False)
    order = default_new_word_order(book, "B1", child=False)
    levels = [c["level"] for c in _first_learnable(book, order, 10_000)]
    # Hết từ B1 thì học từ A2 còn thiếu, rồi A1; không nhảy cóc.
    assert levels == sorted(levels, key=lambda lv: level_preference(lv, "B1"))


def test_child_starts_with_kids_sets() -> None:
    book = VocabBook(False)
    kids = {w for s in book.topic_sets if s["kind"] == "kids" for w in s["words"]}
    first = _first_learnable(book, default_new_word_order(book, "B1", child=True), 5)
    assert first and all(c["word"] in kids for c in first)
