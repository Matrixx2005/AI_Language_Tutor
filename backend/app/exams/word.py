"""Đọc đề luyện từ file Word (.docx) theo cách soạn quen thuộc kiểu Azota. Thư viện chuẩn, quy tắc cố định, 0 LLM.

Nhận: "Câu 1." / "Question 1:" / "1.", phương án "A." "A)" "(A)" "A/" "a." … "D." (mỗi dòng một hoặc chung một dòng), số và chữ cái đánh tự động
của Word. Đáp án lấy từ: gạch chân CHỮ CÁI, dấu * trước chữ cái, tô màu hoặc in đậm riêng, dòng "Đáp án: B", bảng đáp án cuối đề,
hoặc phần đáp án gửi riêng. Hai nguồn khác nhau thì KHÔNG đoán: để trống đáp án và báo người soạn.

File Word thường không đều như Excel nên hàm trả mọi câu đọc được, kèm lý do cần xem lại của từng câu; người gọi cho admin
sửa rồi mới lưu.

Gạch chân trong nội dung (phát âm, tìm lỗi sai) giữ lại dạng <u>…</u>.
"""
from __future__ import annotations

import io
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from dataclasses import dataclass, field, replace
from itertools import groupby
from xml.sax.saxutils import escape

from app.core.languages import NormalizationConfig
from app.exams.questions import MAX_PROMPT, MAX_QUESTIONS, UNDERLINE, QuestionDraft, duplicate_of, plain_key, validate, without_underline
from app.exams.workbook import MAX_UNZIPPED_BYTES, WorkbookError, _xml

MAX_WORD_BYTES = 5 * 1024 * 1024
BLANK = "___"
BOLD = "#b"  # đi kèm màu trong Line.color; xem _run_format
LONG_TEXT = 400  # phần chữ chung dài hơn mức này là đoạn văn đọc hiểu, không phải câu lệnh

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_SKIP = {f"{_W}{t}" for t in ("del", "moveFrom", "instrText", "delText", "pPr", "rPr", "sectPr", "tblPr", "tblGrid")}
_PICTURE = {f"{_W}drawing", f"{_W}pict", f"{_W}object"}


class WordError(WorkbookError):
    """Cả file không đọc được."""


# ---------- .docx → các dòng chữ còn giữ gạch chân và màu ----------


@dataclass
class Line:
    """Một dòng chữ; `under[i]`, `color[i]` là định dạng của ký tự thứ i."""

    text: str = ""
    under: list[bool] = field(default_factory=list)
    color: list[str] = field(default_factory=list)
    picture: bool = False

    def add(self, text: str, under: bool = False, color: str = "") -> None:
        for ch in unicodedata.normalize("NFC", text).replace("\u00a0", " ").replace("\u2003", " ").replace("\u2002", " "):
            if ch in "\u200b\u200c\u200d\ufeff\u00ad\r":  # ký tự ẩn hay có khi chép từ web
                continue
            self.text += ch
            self.under.append(under)
            self.color.append(color)

    def join(self, other: "Line", sep: str) -> "Line":
        out = Line(self.text, list(self.under), list(self.color), self.picture or other.picture)
        out.add(sep)
        out.text += other.text
        out.under += other.under
        out.color += other.color
        return out

    def cut(self, start: int, end: int | None = None) -> "Line":
        return Line(self.text[start:end], self.under[start:end], self.color[start:end], self.picture)


@dataclass
class Block:
    lines: list[Line]
    grid: list[list[str]] | None = None  # có khi khối là một bảng


def _roman(n: int) -> str:
    out = ""
    for value, mark in ((100, "C"), (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        out += mark * (n // value)
        n %= value
    return out


def _count(n: int, fmt: str) -> str | None:
    if fmt in ("upperLetter", "lowerLetter"):
        letter = chr(65 + (n - 1) % 26)
        return letter if fmt == "upperLetter" else letter.lower()
    if fmt in ("upperRoman", "lowerRoman"):
        return _roman(n) if fmt == "upperRoman" else _roman(n).lower()
    return None if fmt in ("bullet", "none") else str(n)


class _Numbering:
    """Số thứ tự Word tự đánh không nằm trong chữ của đoạn: tính lại từ numbering.xml."""

    def __init__(self, numbering: ET.Element | None, styles: ET.Element | None) -> None:
        self.levels: dict[str, dict[int, tuple[int, str, str]]] = {}
        self.count: dict[tuple[str, int], int] = {}
        self.styles: dict[str, tuple[str, int]] = {}
        self.abstract: dict[str, str] = {}
        self.seen: set[str] = set()
        self.restart: dict[str, set[int]] = {}
        val = lambda el, tag, default="": (el.find(f"{_W}{tag}").attrib.get(f"{_W}val", default) if el.find(f"{_W}{tag}") is not None else default)  # noqa: E731
        if numbering is not None:
            abstract = {}
            for a in numbering.findall(f"{_W}abstractNum"):
                abstract[a.attrib.get(f"{_W}abstractNumId", "")] = {
                    int(lv.attrib.get(f"{_W}ilvl", 0)): (int(val(lv, "start", "1") or 1), val(lv, "numFmt", "decimal"), val(lv, "lvlText"))
                    for lv in a.findall(f"{_W}lvl")}
            for num in numbering.findall(f"{_W}num"):
                key = num.attrib.get(f"{_W}numId", "")
                self.abstract[key] = val(num, "abstractNumId")
                self.levels[key] = dict(abstract.get(self.abstract[key], {}))
                for over in num.findall(f"{_W}lvlOverride"):
                    level = int(over.attrib.get(f"{_W}ilvl", 0))
                    if (start := val(over, "startOverride")) and level in self.levels[key]:
                        self.levels[key][level] = (int(start), *self.levels[key][level][1:])
                        self.restart.setdefault(key, set()).add(level)
        for s in styles.findall(f"{_W}style") if styles is not None else []:
            if (num_pr := s.find(f"{_W}pPr/{_W}numPr")) is not None and val(num_pr, "numId"):
                self.styles[s.attrib.get(f"{_W}styleId", "")] = (val(num_pr, "numId"), int(val(num_pr, "ilvl", "0") or 0))

    def prefix(self, p: ET.Element) -> str:
        num_pr, style = p.find(f"{_W}pPr/{_W}numPr"), p.find(f"{_W}pPr/{_W}pStyle")
        if num_pr is not None:
            num_id, level = num_pr.find(f"{_W}numId"), num_pr.find(f"{_W}ilvl")
            key = num_id.attrib.get(f"{_W}val", "") if num_id is not None else ""
            depth = int(level.attrib.get(f"{_W}val", 0)) if level is not None else 0
        else:
            key, depth = self.styles.get(style.attrib.get(f"{_W}val", ""), ("", 0)) if style is not None else ("", 0)
        levels = self.levels.get(key)
        if not levels or depth not in levels:
            return ""
        family = self.abstract[key]
        if key not in self.seen:
            self.seen.add(key)
            for lv in self.restart.get(key, ()):
                self.count.pop((family, lv), None)
        self.count[(family, depth)] = self.count.get((family, depth), levels[depth][0] - 1) + 1
        for lv in levels:
            if lv > depth:
                self.count.pop((family, lv), None)
        text = levels[depth][2]
        for lv, (start, fmt, _) in levels.items():
            if f"%{lv + 1}" in text:
                shown = _count(self.count.get((family, lv), start), fmt)
                if shown is None:
                    return ""
                text = text.replace(f"%{lv + 1}", shown)
        return f"{text} " if re.search(r"\w", text) else ""


def _run_format(r: ET.Element) -> tuple[bool, str]:
    pr = r.find(f"{_W}rPr")
    if pr is None:
        return False, ""
    get = lambda tag, attr="val": (pr.find(f"{_W}{tag}").attrib.get(f"{_W}{attr}", "") if pr.find(f"{_W}{tag}") is not None else None)  # noqa: E731
    under = get("u")
    color = (get("color") or "").lower()
    marks = ["" if color in ("", "auto", "000000") else color]
    marks += [v for v in ((get("highlight") or "").lower(), (get("shd", "fill") or "").lower()) if v not in ("", "none", "auto", "ffffff", "white")]
    marks += [BOLD] if get("b") not in (None, "0", "false", "none") else []
    return under not in (None, "none"), "|".join(m for m in marks if m)


def _paragraph(p: ET.Element, prefix: str) -> list[Line]:
    lines = [Line()]
    lines[0].add(prefix)

    def walk(el: ET.Element, fmt: tuple[bool, str]) -> None:
        for child in el:
            if child.tag in _SKIP:
                continue
            if child.tag in _PICTURE:
                lines[-1].picture = True
            elif child.tag == f"{_W}r":
                walk(child, _run_format(child))
            elif child.tag == f"{_W}t":
                lines[-1].add(child.text or "", *fmt)
            elif child.tag == f"{_W}tab":
                lines[-1].add("\t", *fmt)
            elif child.tag == f"{_W}noBreakHyphen":
                lines[-1].add("-", *fmt)
            elif child.tag in (f"{_W}br", f"{_W}cr"):
                lines.append(Line())
            elif child.tag.endswith("}AlternateContent"):
                lines[-1].picture = True
            elif child.tag.endswith("}oMath") or child.tag.endswith("}oMathPara"):
                lines[-1].picture = True
            else:
                walk(child, fmt)

    walk(p, (False, ""))
    return lines


def _blocks(parent: ET.Element, numbering: _Numbering) -> list[Block]:
    out: list[Block] = []
    for el in parent:
        if el.tag == f"{_W}p":
            out.append(Block(_paragraph(el, numbering.prefix(el))))
        elif el.tag == f"{_W}tbl":
            grid: list[list[str]] = []
            lines: list[Line] = []
            for row in el.findall(f"{_W}tr"):
                cells = [[ln for b in _blocks(cell, numbering) for ln in b.lines if ln.text.strip() or ln.picture] for cell in row.findall(f"{_W}tc")]
                grid.append([" ".join(ln.text.strip() for ln in c) for c in cells])
                if all(len(c) <= 1 for c in cells):  # hàng "A. go | B. went": ghép lại thành một dòng
                    merged = None
                    for c in cells:
                        if c:
                            merged = c[0] if merged is None else merged.join(c[0], "\t")
                    lines += [merged] if merged else []
                else:
                    lines += [ln for c in cells for ln in c]
            out.append(Block(lines, grid))
        elif el.tag not in _SKIP:  # sdt, ins, customXml… chỉ là vỏ bọc
            out += _blocks(el, numbering)
    return out


def read_docx(content: bytes) -> list[Block]:
    if len(content) > MAX_WORD_BYTES:
        raise WordError(f"File Word lớn hơn {MAX_WORD_BYTES // 1024 // 1024} MB.")
    if content[:4] == b"\xd0\xcf\x11\xe0":
        raise WordError("Đây là file .doc cũ hoặc file có mật khẩu. Hãy mở bằng Word, bỏ mật khẩu và lưu lại dạng .docx.")
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            if sum(i.file_size for i in zf.infolist()) > MAX_UNZIPPED_BYTES:
                raise WordError("File có quá nhiều dữ liệu.")
            names = set(zf.namelist())
            optional = [_xml(zf, n) if n in names else None for n in ("word/numbering.xml", "word/styles.xml")]
            body = _xml(zf, "word/document.xml").find(f"{_W}body")
            return _blocks(body if body is not None else ET.Element("x"), _Numbering(*optional))
    except WorkbookError as error:
        raise WordError(str(error)) from None
    except (zipfile.BadZipFile, ET.ParseError, KeyError, IndexError, ValueError, RuntimeError, NotImplementedError, OSError, EOFError):
        raise WordError("Không đọc được file. Hãy dùng file Word dạng .docx.") from None


# ---------- Đáp án ----------

_NUMBER = r"(?:(?:câu|question|bài)\s*)?"
_KEY_MARK = re.compile(rf"(?<![\w.,]){_NUMBER}(\d{{1,3}})(?:\s*[.:)/\-–]\s*|\s*(?=[A-Ha-h](?![\w'’])))", re.IGNORECASE)
_KEY_PART = re.compile(r"^\s*(?:phần|part|section)\s*(?:\d+|[IVX]+)\s*[.:)\-–]\s*", re.IGNORECASE)  # "Phần I: 1A 2B"
_ONE_LETTER = re.compile(r"\s*[A-Ha-h](?![\w'’])\s*(?:[;,|.\t ]|$)")
_KEY_LETTER = re.compile(r"^\s*(?:chọn|đáp án|answer)?\s*(?:đáp án|là)?\s*:?\s*([A-Ha-h])(?=\s*(?:[.):;,/\-–]|$)|\s)", re.IGNORECASE)


Key = list[tuple[int, str]]  # (số câu, đáp án) theo thứ tự đọc; số có thể lặp lại khi đề đánh số lại ở mỗi phần


def _key_line(text: str) -> Key:
    """"1A 2C 3B", "1. A   2. C", "Câu 3: went | gone"."""
    text = _KEY_PART.sub("", text)
    marks: list[re.Match] = []
    for m in _KEY_MARK.finditer(text):
        first = not marks and not text[:m.start()].strip(" \t|-•")
        if first or (marks and (int(m.group(1)) == int(marks[-1].group(1)) + 1 or _ONE_LETTER.match(text, m.end()))):
            marks.append(m)
    if not marks:
        return []
    ends = [m.start() for m in marks[1:]] + [len(text)]
    out = [(int(m.group(1)), text[m.end():end].strip(" \t;,")) for m, end in zip(marks, ends, strict=True)]
    return [(n, v) for n, v in out if v]


def _key_grid(grid: list[list[str]]) -> Key:
    """Bảng đáp án ngang (hàng số câu, hàng đáp án) hoặc dọc (cột số câu, cột đáp án)."""
    number = lambda s: int(m.group(1)) if (m := re.fullmatch(rf"{_NUMBER}(\d{{1,3}})\s*[.:)]?", s.strip(), re.IGNORECASE)) else None  # noqa: E731
    out: Key = []
    skip = False
    for i, row in enumerate(grid):
        if skip:
            skip = False
            continue
        nums = {c: n for c, s in enumerate(row) if (n := number(s)) is not None}
        below = grid[i + 1] if i + 1 < len(grid) else []
        if nums and all(c < len(below) and number(below[c]) is None for c in nums) and any(below[c].strip() for c in nums):
            out += [(n, below[c].strip()) for c, n in nums.items() if below[c].strip()]
            skip = True
        elif nums:
            out += [(n, row[c + 1].strip()) for c, n in nums.items() if c + 1 < len(row) and c + 1 not in nums and row[c + 1].strip()]
        else:
            for cell in row:
                out += _key_line(cell)
    # Bảng dọc nhiều cột đọc theo hàng ra 1, 11, 2, 12…: xếp lại, trừ khi số lặp (bảng chứa nhiều phần).
    return out if len({n for n, _ in out}) < len(out) else sorted(out)


def read_key(blocks: list[Block]) -> Key:
    return [pair for b in blocks for pair in (_key_grid(b.grid) if b.grid is not None else [p for ln in b.lines for p in _key_line(ln.text)])]


def _sections(numbers: list[int]) -> list[list[int]]:
    """Vị trí các số, tách phần mới mỗi khi số không tăng nữa: 1 2 3 1 2 → [[0, 1, 2], [3, 4]]."""
    out: list[list[int]] = []
    for i, n in enumerate(numbers):
        if not out or n <= numbers[i - 1]:
            out.append([])
        out[-1].append(i)
    return out


def _match_key(key: Key, numbers: list[int]) -> tuple[dict[int, str], bool]:
    """{vị trí câu: đáp án} và có ghép theo phần hay không. Đề có số câu trùng thì chỉ ghép khi đề và đáp án có cùng số phần
    và số câu từng phần khớp nhau; nếu không thì bỏ trống các câu trùng số, không đoán."""
    questions, answers = _sections(numbers), _sections([n for n, _ in key])
    if len(set(numbers)) < len(numbers) and len(questions) == len(answers):
        pairs = [({numbers[i]: i for i in q}, [key[j] for j in a]) for q, a in zip(questions, answers, strict=True)]
        if all(n in at for at, part in pairs for n, _ in part):
            return {at[n]: v for at, part in pairs for n, v in part}, True
    first: dict[int, str] = {}
    for n, v in key:
        first.setdefault(n, v)
    return {i: first[n] for i, n in enumerate(numbers) if n in first and numbers.count(n) == 1}, False


def read_key_text(text: str) -> Key:
    return read_key([Block([Line(t) for t in text.splitlines()])])


def _is_key(block: Block) -> bool:
    """Bảng hoặc dòng chỉ gồm "số câu – chữ cái": là đáp án dù không có tiêu đề."""
    if block.grid is not None:
        found, least = _key_grid(block.grid), 2
    else:
        text = " ".join(ln.text for ln in block.lines)
        found, least = _key_line(text), 3
    return len(found) >= least and all(re.fullmatch(r"[A-Ha-h]\.?", v) for _, v in found)


# ---------- Các dòng → câu hỏi ----------

_POINTS = r"(?:\s*[(\[](?:[\d.,]+\s*(?:điểm|đ|pts?|points?|marks?)|NB|TH|VDC?)[)\]])?"
_EXPLICIT = re.compile(rf"^\s*(?:câu(?:\s*hỏi)?|question)\s*(\d{{1,3}}){_POINTS}(?:\s*[.:)/]|\s*[-–](?!\s*\d)|(?=\s*$)|(?=\s+(?!(?:to|and|đến|và|tới)\b|[-–&,])))\s*", re.IGNORECASE)
_PLAIN = re.compile(rf"^\s*(\d{{1,3}}){_POINTS}\s*[.)/](?!\d)\s*", re.IGNORECASE)
_OPTION = re.compile(r"(?:(?<=\s)|^)(\*?)\s?\(?([A-H])\s?([.):/])(?=\s|\S)", re.MULTILINE)
_SMALL_OPTION = re.compile(r"(?:(?<=\s)|^)(\*?)\s?\(?([a-h])\s?([.)/])(?=\s|\S)", re.MULTILINE)
_KEY_ROW = re.compile(r"^\s*(?:bảng\s*)?(?:đáp án|answers?(?:\s*keys?)?|keys?)\s*:\s*(.+)$", re.IGNORECASE)
_CLOZE = re.compile(r"\((\d{1,3})\)\s*_{2,}")
_ANSWER = re.compile(r"^\s*(?:đáp án|đ/a|answers?|key|ans)(?:\s*đúng)?(?:\s*là)?\s*(?::\s*(.+)|[.\-]?\s*([A-H])\s*\.?)\s*$", re.IGNORECASE)
_LETTER = re.compile(r"[A-Da-d]\s*[.)]?")
_CHOOSE = re.compile(r"^\s*(?:=>|→|⇒)?\s*chọn\s*(?:đáp án|phương án)?\s*:?\s*([A-H])\s*\.?\s*$", re.IGNORECASE)
_CHOOSE_INSIDE = re.compile(r"(?:[Cc]họn|[Đđ]áp án(?: đúng)?(?: là)?)\s*(?:đáp án|phương án)?\s*:?\s*([A-H])(?![\w'’])")
_EXPLAIN = re.compile(r"^\s*(?:lời giải(?: chi tiết)?|giải thích|hướng dẫn giải|explanation)\s*(?:[.:]\s*|$)", re.IGNORECASE)
_TOPIC = re.compile(r"^\s*(?:\[\s*(?:chủ đề|topic)\s*:\s*([^\]]+)\]|(?:chủ đề|topic)\s*:\s*(.+))\s*$", re.IGNORECASE)
_KEY_TITLE = re.compile(r"^(?:phan |bang )?(?:dap an|answer keys?|answers|keys?)(?: (?:va loi giai|chi tiet|de|tham khao|trac nghiem).*)?[ .:]*$")
_THE_END = re.compile(r"^[\W_]*(?:het|the end)[\W_]*$")
_SECTION = re.compile(r"^\s*(?:(?:phần|part|section|exercise|bài tập)\s*(?:\d+|[IVX]+)\b|[IVX]+\s*[.:)]\s"
                      r"|(?:câu|questions?)\s*\d+\s*(?:to|and|đến|và|tới|[-–&,]\s*\d))", re.IGNORECASE)
_COMMANDS = (
    r"(?:mark the|choose the|read the|fill in|complete the|give the|find the|circle the|rewrite the|listen|"
    r"chọn (?:đáp án|phương án|từ|câu)|đọc (?:đoạn|bài)|điền (?:từ|vào)|khoanh tròn|hoàn thành|tìm (?:từ|lỗi)|viết lại|use the|write the|put the|make (?:questions|sentences)|answer the|match the|correct the|supply the|"
    r"cho dạng|dùng (?:từ|dạng)|sử dụng|trả lời|nối (?:câu|từ))\b")
_COMMAND = re.compile(rf"^\s*{_COMMANDS}", re.IGNORECASE)
_COMMAND_INSIDE = re.compile(rf"\b{_COMMANDS}\s+\w", re.IGNORECASE)  # "PHẦN II. ĐIỀN TỪ" chỉ là tiêu đề
# Câu lệnh cần để hiểu câu trắc nghiệm; câu lệnh kiểu "chọn đáp án đúng" thì không cần chép vào từng câu.
_NEEDED = re.compile(r"closest|opposite|underlined|correction|mistake|error|stress|pronounc|differ|combin|rewrite|same meaning"
                     r"|dong nghia|trai nghia|gach chan|trong am|phat am|loi sai|khac|gan nghia")
_LETTER_ROW = re.compile(r"^\s*\(?A[.)]?\s+\(?B[.)]?\s+\(?C[.)]?(?:\s+\(?D[.)]?)?\s*$")  # hàng chữ cái ghi dưới các chỗ gạch chân của câu tìm lỗi
_TRUE_FALSE = {"t": "True", "true": "True", "f": "False", "false": "False"}


@dataclass(frozen=True)
class Item:
    """Một câu đọc được. `problems` rỗng = lưu được ngay."""

    number: int
    draft: QuestionDraft
    answer_source: str = ""
    problems: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Reading:
    items: list[Item]
    notes: list[str]


@dataclass
class _Raw:
    number: int
    lines: list[Line]
    group: list[Line]


def _question_start(line: Line, explicit: bool, last: int) -> re.Match | None:
    m = (_EXPLICIT if explicit else _PLAIN).match(line.text)
    if m is None or explicit:
        return m
    return m if int(m.group(1)) in (1, last + 1) else None  # "1945. …" hay ý con không phải câu mới


def _goes_on(rest: list[Block], explicit: bool, last: int) -> bool:
    """Sau dòng chỉ ghi "Đáp án" vẫn còn câu kế tiếp: đó là tiêu đề đáp án của riêng câu này, chưa phải bảng cuối đề."""
    for line in (ln for b in rest for ln in b.lines):
        if m := (_EXPLICIT if explicit else _PLAIN).match(line.text):
            return int(m.group(1)) == last + 1
    return False


def _split(blocks: list[Block]) -> tuple[list[_Raw], Key, list[Block]]:
    """(các câu, đáp án ở cuối đề, phần sau chỗ bắt đầu đáp án)."""
    explicit = any(_EXPLICIT.match(ln.text) and not _SECTION.match(ln.text) for b in blocks for ln in b.lines)
    raws: list[_Raw] = []
    group: list[Line] = []
    fresh = True  # đang gom phần chữ chung cho các câu sắp tới
    for i, block in enumerate(blocks):
        if raws and _is_key(block):
            return raws, read_key(blocks[i:]), blocks[i + 1:]
        for line in block.lines:
            plain = plain_key(line.text)
            if raws and _THE_END.match(plain):
                return raws, read_key(blocks[i + 1:]), blocks[i + 1:]
            if raws and _KEY_TITLE.match(plain) and not _goes_on(blocks[i + 1:], explicit, raws[-1].number):
                return raws, read_key(blocks[i + (block.grid is None):]), blocks[i + 1:]
            if raws and (m := _KEY_ROW.match(line.text)) and len(row := _key_line(m.group(1))) >= 2 and all(re.fullmatch(r"[A-Ha-h]\.?", v) for _, v in row):
                return raws, row + read_key(blocks[i + 1:]), blocks[i + 1:]
            start = None if _SECTION.match(line.text) else _question_start(line, explicit, raws[-1].number if raws else 0)
            if start:
                raws.append(_Raw(int(start.group(1)), [line.cut(start.end())], group))
                fresh = False
                continue
            if raws and not fresh:
                has_options = any(m.group(2) in "Bc" for ln in raws[-1].lines for r in (_OPTION, _SMALL_OPTION) for m in r.finditer(ln.text))
                explaining = any(_EXPLAIN.match(ln.text) for ln in raws[-1].lines)
                belongs = explaining or any(r.search(line.text) for r in (_OPTION, _SMALL_OPTION, _ANSWER, _CHOOSE, _EXPLAIN, _TOPIC))
                command = not explaining and _COMMAND.match(line.text) and not _CHOOSE.match(line.text)
                if _SECTION.match(line.text) or command or (has_options and not belongs and line.text.strip()):
                    group, fresh = [], True
                else:
                    raws[-1].lines.append(line)
                    continue
            if line.text.strip() or line.picture:
                group = [*group, line]
    return raws, [], []


def _clean(text: str) -> str:
    text = re.sub(r"_{2,}|\.{4,}|…{2,}", BLANK, text)
    text = re.sub(r"[ \t]+", " ", text)
    return "\n".join(t.strip() for t in text.split("\n") if t.strip())


def _blanks(line: Line) -> Line:
    """Chỗ trống tạo bằng khoảng trắng gạch chân → ___ (nếu không thì mất hẳn khi bỏ định dạng)."""
    out, i = Line(picture=line.picture), 0
    while i < len(line.text):
        j = i
        while j < len(line.text) and line.text[j] in " \t" and line.under[j]:
            j += 1
        if j - i >= 2 or (j > i and "\t" in line.text[i:j]):
            out.add(f" {BLANK} ")
            i = j
        else:
            out.add(line.text[i], line.under[i], line.color[i])
            i += 1
    return out


def _options(body: Line, pattern: re.Pattern = _OPTION) -> tuple[Line, list[tuple[str, Line, re.Match]]]:
    """Tách đề bài và các phương án theo thứ tự A, B, C… Chữ "A." nằm giữa câu mà không có "B." theo sau thì không tính.
    Chuỗi dài nhất thắng: hội thoại "A: … B: …" đứng trước các phương án A. B. C. D."""
    marks = list(pattern.finditer(body.text))
    at_line_start = lambda m: not body.text[:m.start()].rpartition("\n")[2].strip()  # noqa: E731
    best: list[re.Match] = []
    for first in sorted((m for m in marks if m.group(2) in "Aa"), key=lambda m: (not at_line_start(m), m.start())):
        if "(" in first.group() and not at_line_start(first):  # "She (A) go to (B) school": nhãn trong câu tìm lỗi
            continue
        chain = [first]
        for m in marks:
            if m.start() > chain[-1].start() and ord(m.group(2)) == ord(chain[-1].group(2)) + 1 and m.group(3) == first.group(3):
                chain.append(m)
        best = max(best, chain, key=len)
    if len(best) < 2:
        return body, []
    ends = [m.start() for m in best[1:]] + [len(body.text)]
    return body.cut(0, best[0].start()), [(m.group(2).upper(), body.cut(m.end(), end), m) for m, end in zip(best, ends, strict=True)]


def _marked(body: Line, options: list[tuple[str, Line, re.Match]]) -> tuple[dict[str, str], list[str]]:
    """{nguồn: chữ cái} từ cách đánh dấu ngay trong phương án, và lỗi khi đánh dấu nhiều phương án."""
    star = [k for k, _, m in options if m.group(1)]
    under = [k for k, _, m in options if body.under[m.start(2)]]
    looks = {k: {o.color[i] for i, ch in enumerate(o.text) if not ch.isspace()} for k, o, _ in options}
    hue = lambda look: "|".join(x for x in look.split("|") if x != BOLD)  # noqa: E731
    shade = {k: hue(body.color[m.start(2)]) or (c.pop() if len(c := {hue(x) for x in looks[k]}) == 1 else "") for k, _, m in options}
    bold = [k for k, look in looks.items() if look and all(BOLD in x.split("|") for x in look)]
    usual = Counter(shade.values()).most_common(1)[0][0]
    colored = [k for k, v in shade.items() if v != usual]
    if len(options) == 2 and len(set(shade.values())) == 2:
        colored = [k for k, v in shade.items() if v]
    out, problems = {}, []
    for name, keys in (("dấu *", star), ("gạch chân", under), ("tô màu", colored)):
        if len(keys) == 1:
            out[name] = keys[0]
        elif len(keys) > 1 and (name == "dấu *" or len(keys) < len(options)):
            problems.append(f"Có {len(keys)} phương án cùng được đánh dấu bằng {name}: {', '.join(keys)}.")
    if len(bold) == 1:  # nhiều phương án in đậm là kiểu trình bày, không phải đáp án
        out["in đậm"] = bold[0]
    return out, problems


def _underlined(line: Line) -> str:
    """"" (không gạch), "part" (một phần chữ) hoặc "all" (cả dòng)."""
    words = [line.under[i] for i, ch in enumerate(line.text) if ch.isalnum()]
    return "" if not any(words) else "all" if all(words) else "part"


def _markup(line: Line, *, keep_all: bool = False) -> str:
    """Chữ kèm <u>…</u>. Cả dòng gạch chân là trang trí (tiêu đề) nên bỏ, trừ khi `keep_all`."""
    out, at = [], 0
    for text in line.text.split("\n"):
        part = line.cut(at, at + len(text))
        at += len(text) + 1
        if not keep_all and _underlined(part) == "all":
            out.append(text)
            continue
        pieces = []
        for under, run in groupby(range(len(text)), key=lambda i, p=part: p.under[i]):
            piece = "".join(text[i] for i in run)
            core = piece.strip()
            pieces.append(piece.replace(core, f"<u>{core}</u>", 1) if under and any(ch.isalpha() for ch in core) else piece)
        out.append("".join(pieces))
    return "\n".join(out)


def _option_texts(body: Line, options: list[tuple[str, Line, re.Match]], answered: bool) -> tuple[list[str], list[str]]:
    """Chữ của từng phương án. Gạch chân cả phương án là cách đánh dấu đáp án; gạch một phần chữ là nội dung (phát âm)."""
    kinds = {k: _underlined(o) for k, o, _ in options}
    marked = {k for k, _, m in options if body.under[m.start(2)] and kinds[k] == "all"}
    inner = [k for k, v in kinds.items() if v and k not in marked]
    problems = []
    if len(inner) == 1 and kinds[inner[0]] == "all":  # chỉ một phương án gạch cả chữ mà không gạch chữ cái
        if not answered:
            problems.append(f"Phương án {inner[0]} được gạch chân phần chữ nhưng không gạch chữ cái {inner[0]}. Nếu đó là đáp án, hãy điền đáp án.")
        marked.add(inner[0])
    elif len(inner) >= 2 and (lost := [k for k in kinds if k not in inner]):
        problems.append(f"Phương án {', '.join(lost)} thiếu phần gạch chân so với các phương án khác. Hãy thêm <u>…</u> quanh chữ cần gạch.")
    return [_clean(o.text if k in marked else _markup(o, keep_all=True)).replace("\n", " ") for k, o, _ in options], problems


def _shared(raw: _Raw, first: bool) -> str:
    """Phần chữ chung phía trên câu, bỏ tên trường, tên đề và tiêu đề "PHẦN I" không mang chỉ dẫn."""
    lines = [_blanks(ln) for ln in raw.group]
    texts = [ln.text for ln in lines]
    if len(_clean("\n".join(texts))) > LONG_TEXT:
        return _clean("\n".join(map(_markup, lines)))
    start = next((i for i, t in enumerate(texts) if _COMMAND_INSIDE.search(t)), None)
    if start is None:
        start = len(texts) if first else next((i for i, t in enumerate(texts) if not _SECTION.match(t)), len(texts))
    return _clean("\n".join(map(_markup, lines[start:])))


def _build(raw: _Raw, answer: str, norm: NormalizationConfig, *, first: bool, copy_passages: bool) -> Item:
    problems: list[str] = []
    found: dict[str, str] = {}
    body, explanation, topic, explaining = Line(), [], "", False
    picture = any(ln.picture for ln in raw.lines)
    for n, line in enumerate(_blanks(ln) for ln in raw.lines):
        if m := _TOPIC.match(line.text):
            topic = _clean(m.group(1) or m.group(2))
        elif not explaining and (m := _ANSWER.match(line.text)):
            found["dòng Đáp án"] = (m.group(1) or m.group(2)).strip()
        elif not explaining and (m := _CHOOSE.match(line.text)):
            found["dòng Đáp án"] = m.group(1)
        elif m := _EXPLAIN.match(line.text):
            explaining = True
            explanation.append(line.text[m.end():])
        elif explaining:
            explanation.append(line.text)
        elif not _LETTER_ROW.match(line.text):
            body = line if n == 0 else body.join(line, "\n")
    prompt_line, options = _options(body)
    if not options:  # a. b. c. d. chỉ là phương án khi đáp án là một chữ cái; nếu không thì là các ý nhỏ
        small = _options(body, _SMALL_OPTION)
        if len(small[1]) >= 3 and (_marked(body, small[1])[0] or any(_LETTER.fullmatch(v.strip()) for v in (*found.values(), answer))):
            prompt_line, options = small
    prompt = _clean(_markup(prompt_line))
    names = [k for k, _, _ in options]
    texts: list[str] = []

    if options:
        marked, more = _marked(body, options)
        found = {**marked, **found}
        problems += more
        if m := _CHOOSE_INSIDE.search("\n".join(explanation)):
            found.setdefault("lời giải", m.group(1))
        texts, more = _option_texts(body, options, bool(found or answer))
        problems += more
    elif re.search(r"^\s*a\s*[.)].+\n\s*b\s*[.)]", body.text, re.MULTILINE):
        problems.append("Có các ý a), b)… Dạng nhiều ý trong một câu chưa hỗ trợ, hãy tách thành từng câu.")
    if picture:
        problems.append("Có hình hoặc công thức. App chưa hiện được, hãy viết lại bằng chữ.")
    if answer:
        found["phần đáp án"] = answer
    # Tìm lỗi sai: câu gạch chân đúng 4 chỗ, không ghi phương án, đáp án là một chữ cái → bốn chỗ đó là A, B, C, D.
    if not options and len(spots := UNDERLINE.findall(prompt)) == 4 and found and all(_LETTER.fullmatch(v.strip()) for v in found.values()):
        names, texts = list("ABCD"), spots
    if len(texts) == 4 and texts == UNDERLINE.findall(prompt):  # app xáo phương án nên nhãn (A)…(D) trong câu sẽ lệch
        prompt = re.sub(r" ?\([A-D]\)", "", prompt)

    answers: list[str] = []
    source = ""
    if names:
        letters = {}
        for name, value in found.items():
            m = _KEY_LETTER.match(value)
            letter = m.group(1).upper() if m else next((k for k, t in zip(names, texts, strict=True) if without_underline(t).casefold() == _clean(value).casefold()), "")
            if letter:
                letters[name] = letter
            else:
                problems.append(f"Không hiểu đáp án “{value[:60]}” ở {name}.")
        if len(set(letters.values())) > 1:
            problems.append("Các nguồn đáp án khác nhau: " + ", ".join(f"{k} là {v}" for k, v in letters.items()) + ".")
        elif letters:
            letter, source = next(iter(letters.values())), ", ".join(letters)
            index = ord(letter) - 65
            if index < len(texts):
                answers = [texts[index]]
            else:
                problems.append(f"Đáp án là {letter} nhưng câu chỉ có {len(texts)} phương án.")
    elif found:
        values = {_clean(v).casefold(): v for v in found.values()}
        if len(values) > 1:
            problems.append("Các nguồn đáp án khác nhau: " + ", ".join(f"{k} là “{v[:40]}”" for k, v in found.items()) + ".")
        else:
            value, source = next(iter(values.values())), ", ".join(found)
            if value.strip(" .").casefold() in _TRUE_FALSE:
                texts, answers = ["True", "False"], [_TRUE_FALSE[value.strip(" .").casefold()]]
            else:
                if re.fullmatch(r"[A-H]", value.strip(" .")):
                    problems.append(f"Đáp án là chữ {value.strip(' .')} nhưng app không nhận ra các phương án. Hãy tách phương án vào các cột A, B, C, D.")
                answers = list(dict.fromkeys(a for v in re.split(r"\s*[|]\s*|\s+/\s+", value) if (a := _clean(v))))

    group = _shared(raw, first)
    kind = "mcq" if texts else "fill"
    blanks = _CLOZE.findall(group)
    if blanks and not prompt:  # bài đọc điền chỗ trống: câu chỉ có phương án, phải nói rõ đang hỏi chỗ nào
        if str(raw.number) in blanks:
            prompt = f"Choose the best answer for blank ({raw.number})."
        else:
            problems.append("Không rõ câu này hỏi chỗ trống nào trong đoạn văn. Hãy ghi thêm vào câu hỏi.")
    if len(group) > LONG_TEXT:
        if copy_passages and len(group) + len(prompt) + 2 <= MAX_PROMPT:
            prompt = f"{group}\n\n{prompt}".strip()
        else:
            problems.append("Câu dùng chung đoạn văn phía trên. " + (
                f"Chép vào thì dài quá {MAX_PROMPT} ký tự." if copy_passages else "Tích ô “gắn đoạn văn vào từng câu” hoặc bỏ câu này."))
    elif blanks:
        prompt = f"{group}\n\n{prompt}".strip()
    elif group and (kind == "fill" or not prompt or _NEEDED.search(plain_key(without_underline(group)))):
        prompt = f"{group}\n{prompt}".strip()

    draft = QuestionDraft(kind, prompt, texts, answers, _clean("\n".join(explanation)), topic)
    known = any("đáp án" in p.casefold() for p in problems)  # đã báo lý do cụ thể thì không lặp "Thiếu đáp án"
    problems += [p for p in validate(draft, norm) if not (known and p == "Thiếu đáp án.")]
    return Item(raw.number, draft, source, problems)


def parse(content: bytes, norm: NormalizationConfig, *, key_text: str = "", key_file: bytes | None = None, copy_passages: bool = False) -> Reading:
    raws, key, tail = _split(read_docx(content))
    if not raws:
        raise WordError("Không thấy câu hỏi nào. Mỗi câu phải bắt đầu bằng “Câu 1.” (hoặc “Question 1.”, “1.”). Hãy xem file mẫu.")
    if len(raws) > MAX_QUESTIONS:
        raise WordError(f"Một đề tối đa {MAX_QUESTIONS} câu (file có {len(raws)} câu).")
    notes: list[str] = []
    if any(re.match(r"\s*\*?\(?B\s?[.)/:]\s*\S", ln.text) or len(_options(ln)[1]) > 2 for b in tail if not _is_key(b) and b.grid is None for ln in b.lines):
        notes.append("Sau phần đáp án vẫn còn các dòng phương án A, B, C, D. App dừng đọc câu hỏi ở phần đáp án: nếu đề còn câu phía sau, hãy chuyển hết đáp án xuống cuối đề.")
    numbers = [r.number for r in raws]
    from_file, from_text = read_key(read_docx(key_file)) if key_file else [], read_key_text(key_text)
    if (key_file or key_text.strip()) and not from_file and not from_text:
        notes.append("Không đọc được đáp án nào từ phần đáp án gửi kèm. Hãy viết dạng “1A 2C 3B” hoặc bảng hai hàng Câu / Đáp án.")
    matched = [_match_key(k, numbers) for k in (key, from_file, from_text)]
    inside, separate, pasted = (m[0] for m in matched)
    for i, v in pasted.items():
        if i in separate and plain_key(separate[i]) != plain_key(v):
            notes.append(f"Câu {numbers[i]}: file đáp án ghi “{separate[i][:40]}” còn ô dán đáp án ghi “{v[:40]}”. Đang dùng ô dán.")
        separate[i] = v
    clash = {i for i in inside.keys() & separate.keys() if plain_key(inside[i]) != plain_key(separate[i])}

    parts = _sections(numbers)
    restarts = len(set(numbers)) < len(numbers)
    if any(by_part for _, by_part in matched):
        notes.append(f"Đề có {len(parts)} phần, mỗi phần đánh số lại. Đáp án được ghép theo thứ tự các phần, hãy xem lại vài câu mỗi phần cho chắc.")
    elif restarts and (key or from_file or from_text):
        repeated = sorted(n for n, c in Counter(numbers).items() if c > 1)
        notes.append("Số câu bị trùng: " + ", ".join(map(str, repeated)) + ". Đáp án không chia phần khớp với đề nên chưa ghép được cho các câu này.")
    if restarts:
        notes.append(f"Bảng dưới đánh số liên tục từ 1 đến {len(raws)} theo thứ tự trong đề.")
    answers = {i: v for i, v in {**inside, **separate}.items() if i not in clash}
    items = [_build(r, answers.get(i, ""), norm, first=r.group is raws[0].group, copy_passages=copy_passages) for i, r in enumerate(raws)]
    if restarts:
        items = [replace(it, number=i) for i, it in enumerate(items, 1)]
    for i in clash:
        items[i] = replace(items[i], draft=replace(items[i].draft, answers=[]),
                           problems=[*items[i].problems, f"Đáp án trong đề là {inside[i][:40]}, phần đáp án gửi kèm là {separate[i][:40]}."])
    for i, first in duplicate_of([(i, it.draft) for i, it in enumerate(items)]).items():
        items[i].problems.append(f"Trùng với câu {items[first].number}.")
    for p, part in enumerate(parts, 1):
        have = {numbers[i] for i in part}
        if missing := sorted(set(range(min(have), max(have))) - have):
            notes.append("Không thấy câu: " + ", ".join(map(str, missing)) + (f" ở phần {p}" if restarts else "") + ". Kiểm tra xem các câu này có ghi “Câu N.” không.")
    if extra := sorted({n for n, _ in [*key, *from_file, *from_text]} - set(numbers)):
        notes.append("Phần đáp án có số câu không có trong đề: " + ", ".join(map(str, extra[:20])) + ".")
    return Reading(items, notes)


# ---------- File mẫu ----------


def build_docx(paragraphs: list, tables: list[list[list[str]]] = ()) -> bytes:
    """.docx tối giản. Mỗi đoạn là chuỗi, hoặc danh sách (chữ, định dạng) với định dạng gồm "u" (gạch chân), "b" (đậm), "red"."""
    def run(text: str, fmt: str = "") -> str:
        marks = {"b": "<w:b/>", "red": '<w:color w:val="FF0000"/>', "u": '<w:u w:val="single"/>'}
        pr = "".join(v for k, v in marks.items() if k in fmt.split())
        pieces = "<w:tab/>".join(f'<w:t xml:space="preserve">{escape(t)}</w:t>' for t in text.split("\t"))
        return f"<w:r>{f'<w:rPr>{pr}</w:rPr>' if pr else ''}{pieces}</w:r>"

    def para(p) -> str:
        return f"<w:p>{''.join(run(*r) if isinstance(r, tuple) else run(r) for r in ([p] if isinstance(p, str) else p))}</w:p>"

    def table(rows: list[list[str]]) -> str:
        side = "".join(f'<w:{s} w:val="single" w:sz="4" w:color="808080"/>' for s in ("top", "left", "bottom", "right", "insideH", "insideV"))
        body = "".join(f"<w:tr>{''.join(f'<w:tc><w:tcPr><w:tcW w:w="1100" w:type="dxa"/></w:tcPr>{para(c)}</w:tc>' for c in row)}</w:tr>" for row in rows)
        return f'<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/><w:tblBorders>{side}</w:tblBorders></w:tblPr><w:tblGrid/>{body}</w:tbl>'

    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    pkg = "http://schemas.openxmlformats.org/package/2006"
    files = {
        "[Content_Types].xml": f'{head}<Types xmlns="{pkg}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        "_rels/.rels": f'{head}<Relationships xmlns="{pkg}/relationships"><Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        "word/document.xml": f'{head}<w:document xmlns:w="{_W[1:-1]}"><w:body>{"".join(map(para, paragraphs))}'
        f'{"".join(map(table, tables))}<w:p/><w:sectPr/></w:body></w:document>',
    }
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            zf.writestr(name, data.encode("utf-8"))
    return out.getvalue()


def template() -> bytes:
    return build_docx([
        [("ĐỀ LUYỆN MẪU", "b")],
        "Thay các câu dưới đây bằng đề của bạn. Mỗi câu bắt đầu bằng “Câu” và số, mỗi phương án bắt đầu bằng A. B. C. D.",
        "",
        [("Câu 1. ", "b"), "She ___ a student."],
        "A. is\tB. are\tC. am\tD. be",
        "[Chủ đề: Động từ to be]",
        "Lời giải: She đi với is.",
        "",
        [("Câu 2. ", "b"), "He ___ to school yesterday."],
        "A. go",
        "B. goes",
        "C. went",
        "D. gone",
        "",
        [("Câu 3. ", "b"), "They ___ ready for class. (be)"],
        "",
        "HẾT",
        "",
        [("BẢNG ĐÁP ÁN", "b")],
    ], [[["Câu", "1", "2", "3"], ["Đáp án", "A", "C", "are | 're"]]])
