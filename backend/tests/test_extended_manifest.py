"""Tuần 13 – Lượt 6 (D7): MANIFEST của dữ liệu mở rộng khớp file thật (sha256, số mục). Chỉ đọc."""
from __future__ import annotations

import hashlib
import json

import pytest

from app.core.config import PROJECT_ROOT as ROOT

MANIFEST = json.loads((ROOT / "data" / "extended" / "MANIFEST.json").read_text(encoding="utf-8"))
SOURCES = {s["name"]: s for s in MANIFEST["sources"]}


def _hashes(path: str) -> set[str]:
    """Băm của byte thật và của hai kiểu xuống dòng: MANIFEST cũ ghi băm lúc file còn CRLF trên Windows, git chuẩn hóa về LF."""
    raw = (ROOT / path).read_bytes()
    lf = raw.replace(b"\r\n", b"\n")
    return {hashlib.sha256(b).hexdigest() for b in (raw, lf, lf.replace(b"\n", b"\r\n"))}


def _files():
    for s in MANIFEST["sources"]:
        if "output_file" in s:
            yield s["output_file"], s["output_sha256"]
        for p in s.get("packs", []):
            yield p["file"], p["sha256"]
    for f in MANIFEST["review_outputs"]["files"]:
        yield f["file"], f["sha256"]
    yield MANIFEST["attribution"]["file"], MANIFEST["attribution"]["sha256"]
    yield "data/processed/grammar_lessons_v1.json", MANIFEST["frozen_corpus_sha256"]


@pytest.mark.parametrize("path, sha", list(_files()))
def test_sha256_matches_file(path, sha):
    assert sha in _hashes(path)


def test_counts_match_files():
    def items(path):
        return json.loads((ROOT / path).read_text(encoding="utf-8"))
    gloss = SOURCES["NGSL VI Glosses (Week 10)"]
    tatoeba = next(s for n, s in SOURCES.items() if n.startswith("Tatoeba"))
    data = items(gloss["output_file"])
    assert gloss["entry_count"] == 510 == len(data["items"]) == data["count"]
    assert tatoeba["filtered_pair_count"] == len(items(tatoeba["output_file"])["items"])
    assert SOURCES["NGSL 1.2"]["word_count"] == len(items("data/extended/ngsl_1_2.json")["ranks"])
    for f in [*MANIFEST["review_outputs"]["files"], MANIFEST["attribution"]]:
        assert f["item_count"] == len(items(f["file"])["items"])


def test_nothing_is_marked_reviewed_and_frozen_hash_is_unchanged():
    assert {s.get("review_status", "unreviewed") for s in MANIFEST["sources"]} == {"unreviewed"}
    assert {f["review_status"] for f in MANIFEST["review_outputs"]["files"]} == {"unreviewed"} == {MANIFEST["review_outputs"]["review_status"]}
    assert MANIFEST["frozen_corpus_sha256"] == "5072e661eaf60a91e78354f2275fbffb24e846b32fdc7ec1bae02201d9268139"
