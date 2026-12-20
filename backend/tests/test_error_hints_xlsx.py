"""Phiếu duyệt gợi ý sửa lỗi: đủ 19 mã, nhập kiểm tra chặt, KHÔNG sửa en_week12_ext.yaml (cấu hình đóng băng)."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import error_hints_xlsx as ehx  # noqa: E402
import review_common as rc  # noqa: E402
from review_xlsx import write_pack  # noqa: E402


def filled(tmp_path, change):
    pack = ehx.build_pack()
    for row in pack.rows:
        row["KET_QUA"] = "ĐẠT"
    change({r["Ma"]: r for r in pack.rows})
    path = tmp_path / "phieu.xlsx"
    write_pack(pack, path)
    return path


def test_export_has_every_taxonomy_code_with_three_texts():
    pack = ehx.build_pack()
    assert [r["Ma"] for r in pack.rows] == [t.id for t in ehx.get_language_config("en").error_taxonomy]
    assert all(r["Goi_y_lan_1"] and r["Goi_y_lan_2"] and r["Giai_thich"] for r in pack.rows)


def test_all_approved(tmp_path):
    items, errors = ehx.apply(filled(tmp_path, lambda by: None))
    assert not errors and {i["result"] for i in items} == {"approved"}


def test_edit_is_recorded(tmp_path):
    def change(by):
        by["other"].update(KET_QUA="SỬA", Giai_thich="Đọc lại đề và so sánh câu của bạn với ví dụ trong bài học.")
    items, errors = ehx.apply(filled(tmp_path, change))
    assert not errors
    assert next(i for i in items if i["id"] == "other")["fields"] == {"explain_vi": "Đọc lại đề và so sánh câu của bạn với ví dụ trong bài học."}


@pytest.mark.parametrize("change, message", [
    (lambda by: by["article"].update(Goi_y_lan_1="Khác."), "chọn SỬA"),
    (lambda by: by["article"].update(KET_QUA="SỬA"), "chọn SỬA thì"),
    (lambda by: by["article"].update(KET_QUA="SỬA", Goi_y_lan_1=""), "trống"),
    (lambda by: by["article"].update(KET_QUA="SỬA", Goi_y_lan_1="Kiem tra mao tu nhe."), "không có dấu"),
    (lambda by: by["article"].update(KET_QUA="SỬA", Goi_y_lan_1="Bạn dốt quá, xem lại mạo từ."), "từ cấm"),
    (lambda by: by["article"].update(KET_QUA="SỬA", Goi_y_lan_1="Xem lại mạo từ. " * 20), "ký tự"),
    (lambda by: by["article"].update(KET_QUA="OK"), "KET_QUA chỉ nhận"),
    (lambda by: by["article"].update(Ma="khong_co"), "mã không có"),
])
def test_invalid_answers_are_rejected(tmp_path, change, message):
    _, errors = ehx.apply(filled(tmp_path, change))
    assert any(message in e for e in errors), errors


def test_import_writes_review_file_not_yaml(tmp_path, monkeypatch):
    before = rc.sha256_text(ehx.ERROR_HINTS_PATH)
    out = tmp_path / "review.json"
    monkeypatch.setattr(sys, "argv", ["x", "import", "--file", str(filled(tmp_path, lambda by: None)), "--out", str(out), "--reviewer", "Người duyệt"])
    assert ehx.main() == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["complete"] is True and data["applied_to_yaml"] is False and data["reviewer"] == "Người duyệt"
    assert rc.sha256_text(ehx.ERROR_HINTS_PATH) == before


def test_import_requires_reviewer(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["x", "import", "--file", str(filled(tmp_path, lambda by: None))])
    assert ehx.main() == 1


def test_yaml_is_frozen():
    with pytest.raises(rc.FrozenPathError):
        rc.ensure_writable(ehx.ERROR_HINTS_PATH)


def test_forbidden_words_match_whole_words_only():
    assert ehx.flags("Dùng an trước nguyên âm, động từ nguyên mẫu.") == []
    assert any("ngu" in f for f in ehx.flags("Sao bạn ngu thế."))
