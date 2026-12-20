"""Phiếu người gán loại lỗi (bước 7, sau đăng ký): phiếu mù, chỉ người lớn, có che PII, không ghi đè, đọc ngược ra CSV."""
import csv
import subprocess
from contextlib import nullcontext

import pytest

from app.llm.fake import FakeLLM, Reply
from scripts import error_label_xlsx as x
from scripts.review_xlsx import read_sheets, write_pack
from tests.test_learning_api import bank, submit, use_llm  # noqa: F401  (bank là fixture)

WRONG = '{"verdict": "incorrect", "score": 0.1, "errors": [{"error_type": "article"}], "feedback_vi": ""}'


@pytest.fixture
def exported(client, register_and_login, bank, db_session, monkeypatch, tmp_path):
    use_llm(client, FakeLLM(default=Reply(WRONG)))
    adult, child = register_and_login("adult9@example.com"), register_and_login("child9@example.com", age_group="child")
    assert submit(client, adult, bank["translate"], "I own a apple, mail an@example.com").status_code == 201
    assert submit(client, child, bank["mcq"], "the").status_code == 201
    monkeypatch.setattr(x, "open_session", lambda: nullcontext(db_session))
    path = tmp_path / "phieu.xlsx"
    assert x.main(["export", "--xlsx", str(path)]) == 0
    return path


def test_export_is_blind_adult_only_and_redacted(exported):
    rows = read_sheets(exported)[x.SHEET]
    assert len(rows) == 1  # bài của trẻ em không vào phiếu
    row = rows[0]
    assert row["De_bai"] == "Tôi có một quả táo." and row["Dap_an_tham_chieu"] == "I have an apple."
    assert "an@example.com" not in row["Cau_tra_loi_nguoi_hoc"]
    headers = " ".join(row).lower()
    assert "jev" not in headers and "gemini" not in headers  # phiếu mù
    assert "article" not in str(row)  # không lộ nhãn Gemini


def test_export_refuses_to_overwrite_filled_form(exported):
    pack = x.build_pack([])
    rows = read_sheets(exported)[x.SHEET]
    rows[0]["LOAI_LOI"] = "article — Mạo từ"
    pack.rows = rows
    write_pack(pack, exported)
    assert x.main(["export", "--xlsx", str(exported)]) == 1


def test_import_keeps_only_taxonomy_ids(tmp_path):
    pack = x.build_pack([])
    pack.rows = [{"Ma_bai_lam": "a1", "LOAI_LOI": "article — Mạo từ"}, {"Ma_bai_lam": "a2", "LOAI_LOI": f"{x.NOT_ERROR} — đúng"},
                 {"Ma_bai_lam": "a3", "LOAI_LOI": f"{x.UNCLEAR} — ?"}, {"Ma_bai_lam": "a4", "LOAI_LOI": "bịa"},
                 {"Ma_bai_lam": "a5", "LOAI_LOI": ""}, {"Ma_bai_lam": "a6", "LOAI_LOI": "tense_form"}]
    path, out = tmp_path / "p.xlsx", tmp_path / "n.csv"
    write_pack(pack, path)
    assert x.main(["import", "--xlsx", str(path), "--csv", str(out)]) == 0
    with out.open(encoding="utf-8") as f:
        assert list(csv.DictReader(f)) == [{"attempt_id": "a1", "error_type": "article"}, {"attempt_id": "a6", "error_type": "tense_form"}]


def test_choice_list_has_every_taxonomy_id_plus_two_escapes():
    from app.core.languages import get_language_config

    ids = [c.split(x.SEP)[0] for c in x.choice_list()]
    assert ids == [t.id for t in get_language_config("en").error_taxonomy] + [x.NOT_ERROR, x.UNCLEAR]


def test_default_output_is_git_ignored():
    rel = x.XLSX.relative_to(x.rc.ROOT).as_posix()
    assert subprocess.run(["git", "check-ignore", "-q", rel], cwd=x.rc.ROOT).returncode == 0
