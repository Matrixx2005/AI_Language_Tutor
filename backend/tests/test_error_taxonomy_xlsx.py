"""Phiếu duyệt danh mục lỗi: xuất đủ loại, nhập kiểm tra chặt, KHÔNG sửa en.yaml (cấu hình đóng băng)."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import error_taxonomy_xlsx as etx  # noqa: E402
import review_common as rc  # noqa: E402
from review_xlsx import write_pack  # noqa: E402


def filled(tmp_path, change):
    pack = etx.build_pack()
    for row in pack.rows:
        if row["Ma"]:
            row["KET_QUA"] = "ĐẠT"
    change({r["Ma"]: r for r in pack.rows if r["Ma"]}, [r for r in pack.rows if not r["Ma"]])
    path = tmp_path / "phieu.xlsx"
    write_pack(pack, path)
    return path


def test_export_lists_every_type_and_blank_rows():
    pack = etx.build_pack()
    codes = [r["Ma"] for r in pack.rows if r["Ma"]]
    assert codes == [t.id for t in etx.taxonomy()] and "other" in codes
    assert sum(not r["Ma"] for r in pack.rows) == etx.NEW_ROWS
    article = next(r for r in pack.rows if r["Ma"] == "article")
    assert "gram-en" not in article["Bai_hoc_lien_quan"]  # hiện tên bài, không phải mã


def test_all_approved_is_complete(tmp_path):
    items, errors = etx.apply(filled(tmp_path, lambda by, new: None))
    assert not errors and all(i["result"] == "approved" for i in items)


def test_edit_merge_add_are_recorded(tmp_path):
    def change(by, new):
        by["article"].update(KET_QUA="SỬA", Ten="Mạo từ a/an/the")
        by["future_form"].update(KET_QUA="GỘP", GOP_VAO="tense_form")
        new[0].update(Ma="question_form", Ten="Câu hỏi", Mo_ta="Sai trật tự hoặc thiếu trợ động từ trong câu hỏi.", KET_QUA="THÊM")
    items, errors = etx.apply(filled(tmp_path, change))
    assert not errors
    by = {i["id"]: i for i in items}
    assert by["article"] == {"id": "article", "result": "edit", "note": "", "fields": {"name_vi": "Mạo từ a/an/the"}}
    assert by["future_form"]["merge_into"] == "tense_form" and by["question_form"]["result"] == "add"


@pytest.mark.parametrize("change, message", [
    (lambda by, new: by["article"].update(Ten="Khác"), "chọn SỬA"),
    (lambda by, new: by["other"].update(KET_QUA="GỘP", GOP_VAO="article"), "không gộp được 'other'"),
    (lambda by, new: by["article"].update(KET_QUA="GỘP", GOP_VAO="khong_co"), "GOP_VAO"),
    (lambda by, new: (by["article"].update(KET_QUA="GỘP", GOP_VAO="tense_form"),
                      by["tense_form"].update(KET_QUA="GỘP", GOP_VAO="article")), "GOP_VAO"),
    (lambda by, new: by["article"].update(KET_QUA="SỬA"), "chọn SỬA thì"),
    (lambda by, new: by["article"].update(KET_QUA="OK"), "KET_QUA chỉ nhận"),
    (lambda by, new: new[0].update(Ma="Bad Id", Ten="x", Mo_ta="y", KET_QUA="THÊM"), "loại mới cần"),
    (lambda by, new: new[0].update(Ma="question_form", Ten="x", Mo_ta="y"), "phải chọn THÊM"),
])
def test_invalid_answers_are_rejected(tmp_path, change, message):
    _, errors = etx.apply(filled(tmp_path, change))
    assert any(message in e for e in errors), errors


def test_import_writes_review_file_not_yaml(tmp_path, monkeypatch):
    path = filled(tmp_path, lambda by, new: None)
    before = rc.sha256_text(etx.YAML)
    out = tmp_path / "review.json"
    monkeypatch.setattr(sys, "argv", ["x", "import", "--file", str(path), "--out", str(out), "--reviewer", "Người duyệt"])
    monkeypatch.setattr(rc, "ROOT", tmp_path)  # để in đường dẫn tương đối của file tạm
    assert etx.main() == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["complete"] is True and data["reviewer"] == "Người duyệt" and data["applied_to_yaml"] is False
    assert rc.sha256_text(etx.YAML) == before


def test_import_requires_reviewer(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["x", "import", "--file", str(filled(tmp_path, lambda by, new: None))])
    assert etx.main() == 1


def test_yaml_is_frozen():
    with pytest.raises(rc.FrozenPathError):
        rc.ensure_writable(etx.YAML)
