"""Tuần 13 – Lượt 6 (D4): xuất gói phiếu duyệt .xlsx. Chỉ đọc nguồn, 0 LLM, 0 DB."""
from __future__ import annotations

import hashlib
import importlib
import sys
from collections import Counter

import pytest

from app.core.config import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
ex = importlib.import_module("export_review_packs")
rx = importlib.import_module("review_xlsx")
rc = importlib.import_module("review_common")

ROWS = {"BO_VANG_BAI_TAP.xlsx": 150, "NGUOI_DUYET_2.xlsx": 40, "CORPUS_15_BAI_CHUA_DUYET.xlsx": 15, "PLACEMENT_30_CAU.xlsx": 30,
        "TRUY_VAN_MAU_30.xlsx": 30, "TRUY_VAN_DOC_LAP.xlsx": 30}
FILL = {
    "BO_VANG_BAI_TAP.xlsx": ["tieng_viet_tu_nhien", "dap_an_dung_duy_nhat", "cap_do_dung", "bai_ngu_phap_dung", "phu_hop_tre_em",
                             "quyet_dinh", "ban_sua", "nguoi_duyet", "ngay_duyet"],
    "CORPUS_15_BAI_CHUA_DUYET.xlsx": ["giai_thich_dung", "vi_du_dung", "dung_cap_do", "tieng_viet_tu_nhien", "quyet_dinh", "ghi_chu",
                                      "nguoi_duyet", "ngay_duyet"],
    "PLACEMENT_30_CAU.xlsx": ["dap_an_dung_duy_nhat", "co_dap_an_khac_cung_dung", "dung_cap_do", "giai_thich_dung", "quyet_dinh", "ban_sua",
                              "nguoi_duyet", "ngay_duyet"],
    "TRUY_VAN_MAU_30.xlsx": ["bai_dap_an_dung", "truy_van_tu_nhien", "quyet_dinh", "ghi_chu", "nguoi_duyet", "ngay_duyet"],
    "TRUY_VAN_DOC_LAP.xlsx": ["nguoi_viet", "truy_van", "bai_dap_an", "ghi_chu"],
}
FILL["NGUOI_DUYET_2.xlsx"] = FILL["BO_VANG_BAI_TAP.xlsx"]


@pytest.fixture(scope="module")
def out(tmp_path_factory):
    d = tmp_path_factory.mktemp("packs")
    assert ex.main(["--out-dir", str(d)]) == 0
    return d


@pytest.mark.parametrize("name", ROWS)
def test_rows_sheets_columns_and_blank_answers(out, name):
    sheets = rx.read_sheets(out / name)
    assert {"DUYET", "HUONG_DAN", "THONG_TIN"} <= set(sheets)
    rows = sheets["DUYET"]
    assert len(rows) == ROWS[name] and len({r["id"] for r in rows}) == ROWS[name]
    pack = ex.build_packs()[name]
    assert [c.name for c in pack.fill_columns()] == FILL[name]
    assert list(rows[0]) == [c.name for c in pack.columns]
    assert all(r[c] == "" for r in rows for c in FILL[name])
    guide = {r["Cột / mục"] for r in sheets["HUONG_DAN"]}
    assert len(guide) >= 3


@pytest.mark.parametrize("name, choices", [
    ("BO_VANG_BAI_TAP.xlsx", ["Có,Không", "Có,Không,Có đáp án khác", "Giữ,Đổi sang A1,Đổi sang A2,Đổi sang B1", "Giữ,Bỏ,Sửa", "DANH_SACH_BAI!$A$2:$A$35"]),
    ("CORPUS_15_BAI_CHUA_DUYET.xlsx", ["Có,Không", "Duyệt,Sửa,Bỏ"]), ("PLACEMENT_30_CAU.xlsx", ["Có,Không", "Không,A,B,C,D", "Giữ,Bỏ,Sửa"]),
    ("TRUY_VAN_MAU_30.xlsx", ["Đúng,Sai,Có bài khác cũng đúng", "Giữ,Bỏ,Sửa"]), ("TRUY_VAN_DOC_LAP.xlsx", ["DANH_SACH_BAI!$A$2:$A$34"])])
def test_dropdown_lists_cover_every_row(out, name, choices):
    xml = rx.validations_in(out / name)
    for c in choices:
        assert (f"<formula1>{c}</formula1>" if "!" in c else f'<formula1>"{c}"</formula1>') in xml
    assert f"{ROWS[name] + 1}\"" in xml  # sqref tới dòng cuối


def test_lesson_list_sheet_matches_references(out):
    gold = rx.read_sheets(out / "BO_VANG_BAI_TAP.xlsx")["DANH_SACH_BAI"]
    own = rx.read_sheets(out / "TRUY_VAN_DOC_LAP.xlsx")["DANH_SACH_BAI"]
    assert len(gold) == 34 and gold[0]["bai"] == "Giữ" and len(own) == 33
    assert all(r["bai"].split(" | ")[0].startswith("gram-en-") for r in own)


def test_two_exports_are_identical(out, tmp_path):
    ex.main(["--out-dir", str(tmp_path)])
    for name in ROWS:
        assert (tmp_path / name).read_bytes() == (out / name).read_bytes(), name


def test_committed_packs_have_the_same_ids():
    for name, pack in ex.build_packs().items():
        path = rc.PACK_DIR / name
        assert [r["id"] for r in rx.read_sheets(path)["DUYET"]] == [r["id"] for r in pack.rows], name


def test_second_reviewer_sees_nothing_from_first(out, tmp_path):
    """Người 1 điền hết; xuất lại phiếu người 2 vẫn không có cột/giá trị nào của người 1."""
    pack = ex.build_packs()["BO_VANG_BAI_TAP.xlsx"]
    for r in pack.rows:
        r.update(quyet_dinh="Bỏ", nguoi_duyet="NGUOI_MOT", ngay_duyet="2026-12-20")
    rx.write_pack(pack, tmp_path / pack.filename)
    ex.main(["--out-dir", str(tmp_path)])  # phiếu người 1 đã điền → bị từ chối ghi đè; phiếu người 2 được xuất
    rows = rx.read_sheets(tmp_path / "NGUOI_DUYET_2.xlsx")["DUYET"]
    allowed = {c.name for c in ex.gold_columns(rc.load_corpus())}
    assert set(rows[0]) == allowed and not any("nguoi_1" in c or "nguoi1" in c for c in rows[0])
    assert all(r["quyet_dinh"] == r["nguoi_duyet"] == "" for r in rows)
    assert "NGUOI_MOT" not in str(rows)


def test_second_reviewer_sample_is_stratified_subset():
    packs = ex.build_packs()
    first = {r["id"]: r for r in packs["BO_VANG_BAI_TAP.xlsx"].rows}
    second = packs["NGUOI_DUYET_2.xlsx"].rows
    assert Counter(r["cap_de_xuat"] for r in second) == {"A1": 14, "A2": 13, "B1": 13}
    assert all(first[r["id"]] == r for r in second)


def test_query_sample_covers_splits_types_and_warns():
    pack = ex.build_packs()["TRUY_VAN_MAU_30.xlsx"]
    assert {(r["phan"], r["kieu"]) for r in pack.rows} == {(s, t) for s in ("dev", "test") for t in ("semantic", "terminology")}
    assert 5 <= sum(r["phan"] == "test" for r in pack.rows) <= 12
    assert any("không đổi bộ test đã đóng băng" in text for _, text in pack.guide)


def test_corpus_pack_is_exactly_the_pending_lessons():
    got = {r["id"] for r in ex.build_packs()["CORPUS_15_BAI_CHUA_DUYET.xlsx"].rows}
    assert got == {x["document_id"] for x in rc.load_corpus() if "approved by project maintainer 2026-11-28 (American" not in x["source"]}


def test_info_sheet_locks_source_hash_and_id_list(out):
    info = {r["Mục"]: r["Giá trị"] for r in rx.read_sheets(out / "PLACEMENT_30_CAU.xlsx")["THONG_TIN"]}
    ids = [r["id"] for r in rx.read_sheets(out / "PLACEMENT_30_CAU.xlsx")["DUYET"]]
    assert info["sha256 nguồn: data/evaluation/placement_v1.json"] == rc.sha256_text(rc.PLACEMENT)
    assert info["sha256 danh sách id"] == hashlib.sha256("\n".join(ids).encode()).hexdigest()
    assert "sau đăng ký" in info["Nhãn"]


def test_export_does_not_touch_sources(tmp_path):
    sources = [rc.CORPUS, rc.PLACEMENT, rc.QUERIES_V2, rc.TATOEBA, ex.EXERCISES]
    before = [p.read_bytes() for p in sources]
    ex.main(["--out-dir", str(tmp_path)])
    assert [p.read_bytes() for p in sources] == before


@pytest.mark.parametrize("bad", ["data/evaluation", "data/processed", "experiments", "languages", "backend/app/retrieval"])
def test_export_into_frozen_dirs_is_refused(bad):
    target = rc.ROOT / bad / "khong_duoc_tao_boi_test.xlsx"
    assert not target.exists()
    try:
        with pytest.raises(rc.FrozenPathError):
            rx.write_pack(ex.pack_own_queries(rc.load_corpus()), target)
        assert not target.exists()
    finally:
        target.unlink(missing_ok=True)  # chỉ có khi chốt chặn hỏng: không để rác trong thư mục đóng băng


def test_never_overwrites_a_filled_file_unless_forced(tmp_path):
    pack = ex.build_packs()["TRUY_VAN_DOC_LAP.xlsx"]
    pack.rows[0]["truy_van"] = "Câu người thật viết"
    path = tmp_path / pack.filename
    rx.write_pack(pack, path)
    before = path.read_bytes()
    assert ex.main(["--out-dir", str(tmp_path)]) == 1
    assert path.read_bytes() == before
    assert ex.main(["--out-dir", str(tmp_path), "--force"]) == 0
    assert path.read_bytes() != before
