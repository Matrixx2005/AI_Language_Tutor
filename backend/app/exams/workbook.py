"""Đọc/ghi .xlsx cho đề luyện bằng thư viện chuẩn (zipfile + xml), không cần openpyxl."""
from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
import zipfile
from xml.sax.saxutils import escape

from app.core.languages import NormalizationConfig
from app.exams.questions import MAX_QUESTIONS, QuestionDraft, duplicate_of, from_cells, plain_key, validate

MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_UNZIPPED_BYTES = 30 * 1024 * 1024
SHEET = "Câu hỏi"
HEADERS = ("Dạng câu", "Câu hỏi", "A", "B", "C", "D", "Đáp án", "Giải thích", "Chủ đề")
REQUIRED = ("dang cau", "cau hoi", "a", "b", "dap an")

_M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


class WorkbookError(ValueError):
    """Cả file không đọc được (không phải lỗi của từng dòng)."""


def _xml(zf: zipfile.ZipFile, name: str) -> ET.Element:
    data = zf.read(name)
    # File Excel thật không có DTD; từ chối để không mở rộng entity (kể cả khi giấu bằng UTF-16).
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data or b"\x00" in data:
        raise WorkbookError("File có nội dung không được hỗ trợ.")
    return ET.fromstring(data)


def _text(el: ET.Element) -> str:
    """Chữ của ô/chuỗi dùng chung, bỏ phần phiên âm (rPh)."""
    parts = [t.text or "" for t in el.findall(f"{_M}t")]
    parts += [t.text or "" for t in el.findall(f"{_M}r/{_M}t")]
    return "".join(parts)


def _number(raw: str) -> str:
    """Excel lưu 1.1 thành 1.1000000000000001: trả lại số như người nhập thấy."""
    try:
        return f"{float(raw):.15g}"
    except ValueError:
        return raw


def _column(ref: str) -> int:
    index = 0
    for ch in re.match(r"[A-Z]*", ref.upper()).group(0):
        index = index * 26 + ord(ch) - 64
    return index - 1


def _rows(content: bytes) -> list[tuple[int, dict[int, str]]]:
    if len(content) > MAX_FILE_BYTES:
        raise WorkbookError("File lớn hơn 2 MB.")
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            if sum(i.file_size for i in zf.infolist()) > MAX_UNZIPPED_BYTES:
                raise WorkbookError("File có quá nhiều dữ liệu.")
            names = set(zf.namelist())
            shared = [_text(si) for si in _xml(zf, "xl/sharedStrings.xml").findall(f"{_M}si")] if "xl/sharedStrings.xml" in names else []
            rels = {r.attrib["Id"]: r.attrib["Target"] for r in _xml(zf, "xl/_rels/workbook.xml.rels")}
            sheets = _xml(zf, "xl/workbook.xml").findall(f"{_M}sheets/{_M}sheet")
            sheet = next((s for s in sheets if plain_key(s.attrib.get("name", "")) == plain_key(SHEET)), sheets[0])
            target = rels[sheet.attrib[_RID]].lstrip("/")
            root = _xml(zf, target if target.startswith("xl/") else f"xl/{target}")
            out: list[tuple[int, dict[int, str]]] = []
            for n, row in enumerate(root.findall(f"{_M}sheetData/{_M}row"), 1):
                cells: dict[int, str] = {}
                for k, c in enumerate(row.findall(f"{_M}c")):
                    kind, v = c.attrib.get("t", ""), c.find(f"{_M}v")
                    inline = c.find(f"{_M}is")
                    if inline is not None:
                        value = _text(inline)
                    elif v is None or v.text is None:
                        value = ""
                    elif kind == "s":
                        value = shared[int(v.text)]
                    elif kind == "b":
                        value = "TRUE" if v.text == "1" else "FALSE"
                    else:
                        value = _number(v.text) if kind in ("", "n") else v.text
                    cells[_column(c.attrib["r"]) if "r" in c.attrib else k] = value.strip()
                out.append((int(row.attrib.get("r", n)), cells))
            return out
    except WorkbookError:
        raise
    except (zipfile.BadZipFile, ET.ParseError, KeyError, IndexError, ValueError, RuntimeError, NotImplementedError, OSError, EOFError):
        raise WorkbookError("Không đọc được file. Hãy dùng file .xlsx theo mẫu (không phải .xls hay .csv).") from None


def parse(content: bytes, norm: NormalizationConfig) -> tuple[list[QuestionDraft], list[dict]]:
    """(câu hỏi, lỗi theo dòng). Có lỗi thì người gọi KHÔNG được lưu gì."""
    rows = [(n, c) for n, c in _rows(content) if any(c.values())]
    if not rows:
        raise WorkbookError("File không có dữ liệu.")
    header = {plain_key(v): col for col, v in rows[0][1].items() if v}
    missing = [h for h in HEADERS if plain_key(h) in REQUIRED and plain_key(h) not in header]
    if missing:
        raise WorkbookError(f"Dòng đầu thiếu cột: {', '.join(missing)}. Hãy dùng file mẫu.")
    body = rows[1:]
    if not body:
        raise WorkbookError("File chưa có câu hỏi nào.")
    if len(body) > MAX_QUESTIONS:
        raise WorkbookError(f"Một đề tối đa {MAX_QUESTIONS} câu (file có {len(body)} câu).")

    drafts: list[tuple[int, QuestionDraft]] = []
    errors: list[dict] = []
    for n, cells in body:
        draft, problems = from_cells({key: cells.get(col, "") for key, col in header.items()})
        if draft is not None:
            problems = problems + validate(draft, norm)
            drafts.append((n, draft))
        errors += [{"row": n, "message": p} for p in problems]
    errors += [{"row": n, "message": f"Trùng với câu ở dòng {first}."} for n, first in duplicate_of(drafts).items()]
    return [d for _, d in drafts], sorted(errors, key=lambda e: e["row"])


# ---------- File mẫu ----------

_EXAMPLES = [
    ("trắc nghiệm", "She ___ a student.", "is", "are", "am", "be", "A", "She đi với is.", "Động từ to be"),
    ("điền từ", "They ___ ready for class.", "", "", "", "", "are|'re", "They đi với are.", "Động từ to be"),
]
_GUIDE = [
    ("Cột", "Cách ghi"),
    ("Dạng câu", "trắc nghiệm hoặc điền từ"),
    ("Câu hỏi", "Nội dung câu hỏi. Chỗ trống ghi ___"),
    ("A, B, C, D", "Các lựa chọn của câu trắc nghiệm (2 đến 4). Câu điền từ để trống."),
    ("Đáp án", "Trắc nghiệm: ghi chữ cái A, B, C hoặc D. Điền từ: ghi đáp án, nhiều đáp án ngăn bằng dấu |"),
    ("Giải thích, Chủ đề", "Không bắt buộc. Chủ đề dùng để gợi ý phần nên ôn sau khi nộp bài."),
    ("Lưu ý", "Xóa 2 dòng ví dụ trước khi nhập đề. Tối đa 200 câu mỗi đề."),
]


def _sheet(rows, widths: list[int]) -> str:
    cols = "".join(f'<col min="{i}" max="{i}" width="{w}" style="1" customWidth="1"/>' for i, w in enumerate(widths, 1))
    body = ""
    for r, row in enumerate(rows, 1):
        cells = "".join(
            f'<c r="{chr(64 + c)}{r}" s="{2 if r == 1 else 1}" t="inlineStr"><is><t xml:space="preserve">{escape(v)}</t></is></c>'
            for c, v in enumerate(row, 1))
        body += f'<row r="{r}">{cells}</row>'
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="{_M[1:-1]}">'
            f"<cols>{cols}</cols><sheetData>{body}</sheetData></worksheet>")


def build_workbook(rows) -> bytes:
    """File .xlsx có sheet 'Câu hỏi' (mọi cột định dạng Text để Excel không tự đổi ngày/số) và sheet 'Hướng dẫn'."""
    pkg = "http://schemas.openxmlformats.org/package/2006"
    off = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    ssml = "application/vnd.openxmlformats-officedocument.spreadsheetml"
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    files = {
        "[Content_Types].xml": f'{head}<Types xmlns="{pkg}/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/xl/workbook.xml" ContentType="{ssml}.sheet.main+xml"/>'
        f'<Override PartName="/xl/styles.xml" ContentType="{ssml}.styles+xml"/>'
        f'<Override PartName="/xl/worksheets/sheet1.xml" ContentType="{ssml}.worksheet+xml"/>'
        f'<Override PartName="/xl/worksheets/sheet2.xml" ContentType="{ssml}.worksheet+xml"/></Types>',
        "_rels/.rels": f'{head}<Relationships xmlns="{pkg}/relationships">'
        f'<Relationship Id="rId1" Type="{off}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'{head}<workbook xmlns="{_M[1:-1]}" xmlns:r="{off}"><sheets>'
        f'<sheet name="{SHEET}" sheetId="1" r:id="rId1"/><sheet name="Hướng dẫn" sheetId="2" r:id="rId2"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": f'{head}<Relationships xmlns="{pkg}/relationships">'
        f'<Relationship Id="rId1" Type="{off}/worksheet" Target="worksheets/sheet1.xml"/>'
        f'<Relationship Id="rId2" Type="{off}/worksheet" Target="worksheets/sheet2.xml"/>'
        f'<Relationship Id="rId3" Type="{off}/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": f'{head}<styleSheet xmlns="{_M[1:-1]}">'
        '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
        '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="49" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>'
        '<xf numFmtId="49" fontId="1" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1"/></cellXfs></styleSheet>',
        "xl/worksheets/sheet1.xml": _sheet([HEADERS, *rows], [14, 50, 18, 18, 18, 18, 20, 45, 22]),
        "xl/worksheets/sheet2.xml": _sheet(_GUIDE, [22, 90]),
    }
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            zf.writestr(name, data.encode("utf-8"))
    return out.getvalue()


def template() -> bytes:
    return build_workbook(_EXAMPLES)
