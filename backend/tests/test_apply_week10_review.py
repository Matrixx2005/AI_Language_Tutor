"""Áp phiếu duyệt Tuần 10 (docs/tuan-10/*_REVIEW.md) vào data/extended. Mọi lần ghi chỉ trên BẢN SAO tạm. 0 LLM, 0 DB."""
from __future__ import annotations

import hashlib
import importlib
import json
import shutil
import sys

import pytest

from app.core.config import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
aw = importlib.import_module("apply_week10_review")

REAL_DOCS = PROJECT_ROOT / "docs" / "tuan-10"
REAL_DATA = PROJECT_ROOT / "data" / "extended"
DATA_FILES = ["tatoeba_en_vi.json", "vocab_glosses_vi.json", "MANIFEST.json"]


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def ws(tmp_path):
    """Bản sao phiếu + dữ liệu mở rộng; trả (docs, data)."""
    docs, data = tmp_path / "docs", tmp_path / "data"
    docs.mkdir()
    (data / "packs").mkdir(parents=True)
    for name in ("DICTATION_REVIEW.md", "VOCAB_REVIEW.md", "PACKS_REVIEW.md"):
        shutil.copy(REAL_DOCS / name, docs / name)
    for name in DATA_FILES:
        shutil.copy(REAL_DATA / name, data / name)
    for p in (REAL_DATA / "packs").glob("*.json"):
        shutil.copy(p, data / "packs" / p.name)
    return docs, data


def _mark(docs, name, key, decision=None, *, read=False):
    """Đánh dấu dòng có `key` trong phiếu: decision ∈ ĐẠT/SỬA/LOẠI hoặc chuỗi ô tùy ý; read → tích "Đã đọc toàn văn"."""
    path = docs / name
    lines = path.read_text(encoding="utf-8").split("\n")
    hit = [i for i, l in enumerate(lines) if l.startswith("| ") and f"| `{key}` |" in l]
    assert len(hit) == 1, key
    line = lines[hit[0]]
    if decision in aw.CHOICES:
        line = line.replace(f"[ ] {decision}", f"[x] {decision}")
    elif decision is not None:
        line = line.replace("`[ ] ĐẠT / [ ] SỬA / [ ] LOẠI`", decision)
    if read:
        line = line.replace("| `[ ]` | `[", "| `[x]` | `[", 1)
    lines[hit[0]] = line
    path.write_text("\n".join(lines), encoding="utf-8")


def _first_ids(docs, name, col, n):
    return [aw._plain(r[col]) for r in aw.parse_table((docs / name).read_text(encoding="utf-8"))[:n]]


def test_parse_decision_rules():
    assert aw.parse_decision("`[x] ĐẠT / [ ] SỬA / [ ] LOẠI`") == "ĐẠT"
    assert aw.parse_decision("`[ ] ĐẠT / [X] SỬA / [ ] LOẠI`") == "SỬA"
    assert aw.parse_decision("`[ ] ĐẠT / [ ] SỬA / [ ] LOẠI`") is None
    with pytest.raises(ValueError):
        aw.parse_decision("`[x] ĐẠT / [x] SỬA / [ ] LOẠI`")
    with pytest.raises(ValueError):
        aw.parse_decision("[x]")  # không rõ lựa chọn nào → không đoán
    assert aw.parse_check("`[x]`") and not aw.parse_check("`[ ]`")


def test_real_sheets_parse_cleanly_and_dry_run_writes_nothing(capsys):
    before = {n: _sha(REAL_DATA / n) for n in DATA_FILES}
    plan = aw.build_plan()
    assert plan.errors == []
    assert [k.sheet_rows for k in plan.kinds] == [60, 60, 4]
    assert aw.main([]) == 0
    assert "DRY-RUN" in capsys.readouterr().out
    assert {n: _sha(REAL_DATA / n) for n in DATA_FILES} == before


def test_only_dat_items_become_approved_packs_need_full_read(ws, capsys):
    docs, data = ws
    d1, d2, d3 = _first_ids(docs, "DICTATION_REVIEW.md", "ID", 3)
    w1, w2 = _first_ids(docs, "VOCAB_REVIEW.md", "Từ", 2)
    p1, p2, p3, p4 = _first_ids(docs, "PACKS_REVIEW.md", "ID", 4)
    _mark(docs, "DICTATION_REVIEW.md", d1, "ĐẠT")
    _mark(docs, "DICTATION_REVIEW.md", d2, "SỬA")
    _mark(docs, "DICTATION_REVIEW.md", d3, "LOẠI")
    _mark(docs, "VOCAB_REVIEW.md", w1, "ĐẠT")
    _mark(docs, "PACKS_REVIEW.md", p1, "ĐẠT", read=True)
    _mark(docs, "PACKS_REVIEW.md", p2, "ĐẠT")            # chưa đọc toàn văn → không duyệt
    _mark(docs, "PACKS_REVIEW.md", p3, "LOẠI", read=True)

    tat_before = json.loads((data / "tatoeba_en_vi.json").read_text(encoding="utf-8"))["items"]
    snapshot = {p.name: _sha(p) for p in [*data.glob("*.json"), *(data / "packs").glob("*.json")]}

    # Mặc định dry-run: chỉ in số lượng, không ghi.
    assert aw.main(["--docs-dir", str(docs), "--data-dir", str(data)]) == 0
    out = capsys.readouterr().out
    assert "sẽ đổi thành approved: 1" in out and "approved 0 → 1" in out
    assert f"CHƯA đánh dấu đã đọc toàn văn → KHÔNG duyệt: {p2}" in out
    assert {p.name: _sha(p) for p in [*data.glob("*.json"), *(data / "packs").glob("*.json")]} == snapshot

    assert aw.main(["--write", "--docs-dir", str(docs), "--data-dir", str(data)]) == 0
    tat = json.loads((data / "tatoeba_en_vi.json").read_text(encoding="utf-8"))["items"]
    assert [x["id"] for x in tat if x["review_status"] == "approved"] == [d1]
    # mục khác giữ nguyên từng trường (kể cả SỬA/LOẠI)
    assert [x for x in tat if x["id"] != d1] == [x for x in tat_before if x["id"] != d1]
    got = next(x for x in tat if x["id"] == d1)
    assert got["review_source"] == "docs/tuan-10/DICTATION_REVIEW.md" and got["reviewed_at"]

    gl = json.loads((data / "vocab_glosses_vi.json").read_text(encoding="utf-8"))["items"]
    assert [(x["word"], x["label"]) for x in gl if x["review_status"] == "approved"] == [(w1, aw.APPROVED_LABEL)]
    assert next(x for x in gl if x["word"] == w2)["review_status"] == "unreviewed"

    status = {p: json.loads((data / "packs" / f"{p}.json").read_text(encoding="utf-8"))["review_status"] for p in (p1, p2, p3, p4)}
    assert status == {p1: "approved", p2: "unreviewed", p3: "unreviewed", p4: "unreviewed"}
    assert snapshot[f"{p2}.json"] == _sha(data / "packs" / f"{p2}.json")  # gói không duyệt: không đụng tới file

    # MANIFEST trỏ đúng sha256 mới; định dạng file giữ nguyên (thụt lề 2, dấu xuống dòng cuối như cũ)
    manifest = json.loads((data / "MANIFEST.json").read_text(encoding="utf-8"))
    files = {s.get("output_file"): s.get("output_sha256") for s in manifest["sources"]}
    files.update({p["file"]: p["sha256"] for s in manifest["sources"] for p in s.get("packs", [])})
    for rel in ("tatoeba_en_vi.json", "vocab_glosses_vi.json", f"packs/{p1}.json"):
        assert files[f"data/extended/{rel}"] == _sha(data / rel)
    assert (data / "tatoeba_en_vi.json").read_bytes().endswith(b"]\n}")  # file gốc không có xuống dòng cuối
    assert (data / "vocab_glosses_vi.json").read_bytes().endswith(b"}\n")

    # Chạy lại: không còn gì để đổi, không ghi lại
    again = {p.name: _sha(p) for p in [*data.glob("*.json"), *(data / "packs").glob("*.json")]}
    assert aw.main(["--write", "--docs-dir", str(docs), "--data-dir", str(data)]) == 0
    assert "đã approved sẵn: 1" in capsys.readouterr().out
    assert {p.name: _sha(p) for p in [*data.glob("*.json"), *(data / "packs").glob("*.json")]} == again


@pytest.mark.parametrize("problem", ["two_choices", "bare_x", "unknown_id", "stale_text"])
def test_any_sheet_error_blocks_every_write(ws, capsys, problem):
    docs, data = ws
    d1, d2 = _first_ids(docs, "DICTATION_REVIEW.md", "ID", 2)
    _mark(docs, "DICTATION_REVIEW.md", d1, "ĐẠT")  # mục hợp lệ — vẫn không được ghi khi phiếu có lỗi khác
    path = docs / "DICTATION_REVIEW.md"
    text = path.read_text(encoding="utf-8")
    if problem == "two_choices":
        _mark(docs, "DICTATION_REVIEW.md", d2, "`[x] ĐẠT / [x] SỬA / [ ] LOẠI`")
    elif problem == "bare_x":
        _mark(docs, "VOCAB_REVIEW.md", _first_ids(docs, "VOCAB_REVIEW.md", "Từ", 1)[0], "[x]")
    elif problem == "unknown_id":
        path.write_text(text.replace(f"`{d2}`", "`tatoeba-999999999`"), encoding="utf-8")
    else:
        row = next(r for r in aw.parse_table(text) if aw._plain(r["ID"]) == d2)
        path.write_text(text.replace(row["Câu tiếng Anh"], row["Câu tiếng Anh"] + " (cũ)", 1), encoding="utf-8")
    before = {p.name: _sha(p) for p in [*data.glob("*.json"), *(data / "packs").glob("*.json")]}
    assert aw.main(["--write", "--docs-dir", str(docs), "--data-dir", str(data)]) == 2
    assert "sẽ KHÔNG ghi gì" in capsys.readouterr().out
    assert {p.name: _sha(p) for p in [*data.glob("*.json"), *(data / "packs").glob("*.json")]} == before
    with pytest.raises(aw.ReviewSheetError):
        aw.apply_plan(aw.build_plan(docs, data), data)


def test_writes_refuse_frozen_paths(tmp_path):
    with pytest.raises(aw.rc.FrozenPathError):
        aw._write(aw.ROOT / "data" / "processed" / "x.json", {}, True)
