"""Tuần 13 – Lượt 6: ghi/đọc phiếu duyệt .xlsx bằng thư viện chuẩn (dùng lại phần XML của export_content_review)."""
from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from export_content_review import _STYLES, _cell, _col, read_review_xlsx

import review_common as rc

DATA_SHEET, GUIDE_SHEET, INFO_SHEET, LESSON_SHEET = "DUYET", "HUONG_DAN", "THONG_TIN", "DANH_SACH_BAI"


@dataclass(frozen=True)
class Column:
    name: str
    width: int = 20
    fill: bool = False  # True = người duyệt điền
    choices: tuple[str, ...] = ()
    choices_ref: str = ""  # danh sách chọn lấy từ sheet khác, ví dụ "DANH_SACH_BAI!$A$2:$A$34"
    note_allowed: bool = False  # cho phép "<lựa chọn>: ghi chú"
    required: bool = False  # bắt buộc khi dòng được duyệt
    note: str = ""


@dataclass
class Pack:
    filename: str
    title: str
    columns: list[Column]
    rows: list[dict[str, str]]
    guide: list[tuple[str, str]]
    info: list[tuple[str, str]]
    lessons: list[str] | None = None  # nội dung sheet DANH_SACH_BAI
    sheet: str = DATA_SHEET  # tên sheet dữ liệu (apply_reviewed_xlsx.py đọc sheet "Bài tập")

    def fill_columns(self) -> list[Column]:
        return [c for c in self.columns if c.fill]


def _validation(col: Column, letter: str, last_row: int) -> str:
    prompt = f' showInputMessage="1" promptTitle={quoteattr(col.name[:32])} prompt={quoteattr(col.note[:250])}' if col.note else ""
    ref = f'sqref="{letter}2:{letter}{last_row}"'
    if not (col.choices or col.choices_ref):
        return f'<dataValidation allowBlank="1"{prompt} {ref}/>' if prompt else ""
    formula = col.choices_ref or '"' + ",".join(col.choices) + '"'
    strict = "0" if col.note_allowed else "1"
    return (f'<dataValidation type="list" allowBlank="1" showErrorMessage="{strict}"{prompt} {ref}>'
            f"<formula1>{escape(formula)}</formula1></dataValidation>")


def _sheet(rows: list[list[str]], widths: list[int], fill_cols: set[int] = frozenset(), validations: list[str] | None = None) -> str:
    out = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
           '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
           '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
           "</sheetView></sheetViews><cols>",
           "".join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>' for i, w in enumerate(widths, 1)), "</cols><sheetData>"]
    for r, row in enumerate(rows, 1):
        cells = "".join(_cell(f"{_col(c)}{r}", v, 1 if r == 1 else (3 if c in fill_cols else 2)) for c, v in enumerate(row))
        out.append(f'<row r="{r}">{cells}</row>')
    out.append("</sheetData>")
    validations = [v for v in validations or [] if v]
    if validations:
        out.append(f'<dataValidations count="{len(validations)}">' + "".join(validations) + "</dataValidations>")
    return "".join([*out, "</worksheet>"])


def write_pack(pack: Pack, path: Path) -> None:
    rc.ensure_writable(path)
    for col in pack.columns:
        if len(",".join(col.choices)) > 250:
            raise ValueError(f"Danh sách chọn quá dài cho Excel: {col.name}")
    last = len(pack.rows) + 1
    data = [[c.name for c in pack.columns]] + [[str(r.get(c.name, "")) for c in pack.columns] for r in pack.rows]
    sheets = [(pack.sheet, _sheet(data, [c.width for c in pack.columns], {i for i, c in enumerate(pack.columns) if c.fill},
                                  [_validation(c, _col(i), last) for i, c in enumerate(pack.columns)])),
              (GUIDE_SHEET, _sheet([["Cột / mục", "Hướng dẫn"], *map(list, pack.guide)], [30, 120])),
              (INFO_SHEET, _sheet([["Mục", "Giá trị"], *map(list, pack.info)], [34, 90]))]
    if pack.lessons:
        sheets.append((LESSON_SHEET, _sheet([["bai"], *([x] for x in pack.lessons)], [80])))
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    ctype = "application/vnd.openxmlformats-officedocument.spreadsheetml"
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    parts = {
        "[Content_Types].xml": head + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/xl/workbook.xml" ContentType="{ctype}.sheet.main+xml"/>'
        f'<Override PartName="/xl/styles.xml" ContentType="{ctype}.styles+xml"/>'
        + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="{ctype}.worksheet+xml"/>' for i in range(1, len(sheets) + 1))
        + "</Types>",
        "_rels/.rels": head + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": head + f'<workbook xmlns="{ns}" xmlns:r="{rel}"><sheets>'
        + "".join(f'<sheet name="{n}" sheetId="{i}" r:id="rId{i}"/>' for i, (n, _) in enumerate(sheets, 1)) + "</sheets></workbook>",
        "xl/_rels/workbook.xml.rels": head + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(f'<Relationship Id="rId{i}" Type="{rel}/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(sheets) + 1))
        + f'<Relationship Id="rId{len(sheets) + 1}" Type="{rel}/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": _STYLES,
        **{f"xl/worksheets/sheet{i}.xml": xml for i, (_, xml) in enumerate(sheets, 1)},
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, text in parts.items():  # thời gian cố định → cùng nội dung cho cùng byte
            zf.writestr(zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0)), text.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)


def read_sheets(path: Path) -> dict[str, list[dict[str, str]]]:
    return read_review_xlsx(path)


def has_any_answer(path: Path, pack: Pack) -> bool:
    """File đã có ô nào người duyệt điền chưa (để không ghi đè công sức của người)."""
    fill = {c.name for c in pack.fill_columns()}
    return any(str(v).strip() for row in read_sheets(path).get(pack.sheet, []) for k, v in row.items() if k in fill)


def validations_in(path: Path) -> str:
    """XML phần danh sách chọn của sheet dữ liệu (cho test)."""
    with zipfile.ZipFile(path) as zf:
        m = re.search(r"<dataValidations.*</dataValidations>", zf.read("xl/worksheets/sheet1.xml").decode("utf-8"), re.S)
    return m.group(0) if m else ""
