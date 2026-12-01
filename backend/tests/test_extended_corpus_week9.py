"""Tuần 9 (Phần B — B1–B4): unit test thuần cho kho mở rộng, gán mức CEFR tất định và sinh bài tập nháp."""
from __future__ import annotations

import json
from pathlib import Path

from app.retrieval.extended import lookup_vocab_support
from app.retrieval.service import collection_prefix
from scripts.build_extended_corpus import assign_cefr_level, is_clean_tatoeba_pair
from scripts.generate_extended_exercises import generate_drafts

ROOT = Path(__file__).resolve().parents[2]


def test_collection_prefix_separates_frozen_and_extended():
    assert collection_prefix(False, "frozen") == "lessons"
    assert collection_prefix(True, "frozen") == "lessons_kwvi"
    assert collection_prefix(False, "extended") == "lessons_ext"
    assert collection_prefix(True, "extended") == "lessons_ext_kwvi"


def test_assign_cefr_level_is_deterministic_with_ngsl():
    ranks = {
        "i": 1, "like": 20, "to": 3, "read": 150, "books": 200, "book": 200,
        "every": 100, "day": 90, "we": 10, "can": 30, "learn": 300,
        "in": 5, "our": 50, "week": 180, "daily": 1400,
        "together": 1200, "schedule": 1800, "environment": 1500,
    }
    assert assign_cefr_level("I like to read books every day.", ranks) == "A1"
    assert assign_cefr_level("We can learn together in our daily schedule every week.", ranks) == "A2"
    assert assign_cefr_level("Quantum thermodynamics requires extraordinary computational sophistication.", ranks) == "B1"


def test_tatoeba_filter_rejects_proper_nouns_and_sensitive_words():
    blocked = frozenset({"kill", "beer", "gun"})
    assert is_clean_tatoeba_pair("I like to read books every day.", "Tôi thích đọc sách mỗi ngày.", blocked) is True
    assert is_clean_tatoeba_pair("Tom went to Boston yesterday.", "Tom đã tới Boston hôm qua.", blocked) is False
    assert is_clean_tatoeba_pair("He drank a lot of beer.", "Anh ấy uống nhiều bia.", blocked) is False
    assert is_clean_tatoeba_pair("Hello.", "Xin chào.", blocked) is False  # < 4 từ


def test_extended_corpus_files_and_manifest_exist_and_vocab_lookup_works():
    manifest = json.loads((ROOT / "data" / "extended" / "MANIFEST.json").read_text(encoding="utf-8"))
    assert len(manifest["sources"]) == 2
    assert manifest["frozen_corpus_sha256"]
    support = lookup_vocab_support("Từ book nghĩa là gì?")
    assert support.ngsl_rank is not None
    assert len(support.examples) >= 1
    assert all(ex.source == "Tatoeba" and ex.review_status == "unreviewed" for ex in support.examples)


def test_generate_extended_exercises_passes_validators_and_stays_unreviewed():
    sample = [
        {"id": "t1", "en": "I can swim in the river.", "vi": "Tôi có thể bơi ở sông.", "level": "A1"},
        {"id": "t2", "en": "We will meet on Monday morning.", "vi": "Chúng ta sẽ gặp nhau vào sáng thứ Hai.", "level": "A2"},
    ]
    accepted, _ = generate_drafts(sample, max_translate=2, max_cloze=2)
    assert len(accepted) >= 2
    assert all(ex["review_status"] == "unreviewed" and ex["validation_status"] == "validated" for ex in accepted)
