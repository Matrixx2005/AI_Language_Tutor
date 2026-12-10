"""Script PowerShell có chữ tiếng Việt phải lưu UTF-8 CÓ BOM.

Windows PowerShell 5.1 đọc file không BOM theo bảng mã ANSI: chữ có dấu bị đọc sai, script lỗi cú pháp
(2026-12-02: start.ps1 mất BOM → 5 lỗi parse, start.bat không chạy được).
"""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PS1_FILES = sorted(p for p in ROOT.rglob("*.ps1") if not {".venv", "node_modules", ".git"} & set(p.parts))


def test_found_ps1_files():
    assert any(p.name == "start.ps1" for p in PS1_FILES)


@pytest.mark.parametrize("path", PS1_FILES, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_non_ascii_ps1_has_utf8_bom(path):
    data = path.read_bytes()
    if data.isascii():
        return
    assert data.startswith(b"\xef\xbb\xbf"), f"{path.name} có ký tự ngoài ASCII nhưng thiếu BOM UTF-8"
