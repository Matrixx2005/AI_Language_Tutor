"""Tuần 13 – Lượt 7: ghi công từng câu Tatoeba. Chỉ đọc file, không mạng."""
from __future__ import annotations

import importlib
import sys

import pytest

from app.core.config import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
ta = importlib.import_module("build_tatoeba_attribution")
rc = importlib.import_module("review_common")

LINE = "Run!\tChạy!\tCC-BY 2.0 (France) Attribution: tatoeba.org #906328 (papabear) & #1541945 (Aomori)"


def test_parse_line():
    assert ta.parse_raw(LINE + "\n") == {("Run!", "Chạy!"): ("906328", "papabear", "1541945", "Aomori")}


@pytest.mark.parametrize("bad", ["Run!\tChạy!", "Run!\tChạy!\tkhông rõ", LINE + "\tthừa"])
def test_unknown_format_stops(bad):
    with pytest.raises(ta.AttributionError, match="Dòng 1"):
        ta.parse_raw(bad)


def test_sentence_without_author_stops():
    with pytest.raises(ta.AttributionError, match="t9"):
        ta.build([{"id": "t9", "en": "Go.", "vi": "Đi."}], ta.parse_raw(LINE))


def test_wrong_zip_is_refused():
    with pytest.raises(ta.AttributionError, match="khác MANIFEST"):
        ta.check_sha(b"khac", rc.read_json(ta.MANIFEST))


def test_committed_file_covers_every_sentence():
    data = rc.read_json(ta.DEFAULT_OUT)
    ids = [r["id"] for r in data["items"]]
    assert ids == [t["id"] for t in rc.read_json(rc.TATOEBA)["items"]] and data["count"] == len(ids) == 5629
    assert all(r["en_author"] and r["vi_author"] and r["en_sentence_id"].isdigit() and r["vi_sentence_id"].isdigit() for r in data["items"])
    assert data["license"] == "CC BY 2.0 FR" and data["changes_vi"]
    gold = {x["source_pair_id"] for x in rc.read_json(rc.REVIEW_DIR / "gold_exercises_draft_v1.json")["items"]}
    assert gold <= set(ids)
