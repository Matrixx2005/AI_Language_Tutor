"""Tuần 13 – Bước 3: xuất bộ hồ sơ DUYỆT NỘI DUNG (mọi nội dung đang mang nhãn "CHƯA DUYỆT") ra một file .xlsx cho người duyệt.

  python scripts/export_content_review.py                                   # ghi docs/tuan-13/DUYET_NOI_DUNG_TUAN13.xlsx
  python scripts/export_content_review.py --out <đường_dẫn.xlsx>
  python scripts/export_content_review.py --summary                         # chỉ in thống kê, không ghi file

Chỉ ĐỌC nội dung từ code/YAML (không DB, không LLM, không mạng); tất định — chạy lại cho cùng kết quả.
Ghi .xlsx bằng thư viện chuẩn (zipfile + XML), không cần openpyxl. Mỗi dòng có "Mã mục" ổn định để sau này đọc ngược
quyết định duyệt (`read_review_xlsx`) và áp vào code/YAML. Script KHÔNG tự sửa nội dung nào.

Cảnh báo tự động chỉ là GỢI Ý để người duyệt xem trước — không thay cho đánh giá chuyên môn.
"""
from __future__ import annotations

import argparse
import re
import sys
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
DEFAULT_OUT = ROOT / "docs" / "tuan-13" / "DUYET_NOI_DUNG_TUAN13.xlsx"

HEADERS = ("Mã mục", "Nhóm", "Ngữ cảnh", "Nội dung hiện tại", "Cảnh báo tự động", "Quyết định (Đạt/Sửa/Bỏ)",
           "Nội dung sửa", "Ghi chú người duyệt")
DECISIONS = ("Đạt", "Sửa", "Bỏ")
FORBIDDEN_VI = re.compile(r"(?<![\wÀ-ỹ])(sai|kém|yếu)(?![\wÀ-ỹ])", re.IGNORECASE)
PERSONAL_EN = re.compile(r"\b(name|age|address|phone|e-?mail|password)\b|\bwhich school\b|\bschool name\b", re.IGNORECASE)
BUDDY_NAMES = ("Bé Mèo", "Rùa Bảo", "Thỏ Bông")
VI_CHARS = set("ăâđêôơưàáạảãằắặẳẵầấậẩẫèéẹẻẽềếệểễìíịỉĩòóọỏõồốộổỗờớợởỡùúụủũừứựửữỳýỵỷỹ")
# Từ chức năng / rất thông dụng A1 — không cần nằm trong danh sách từ của kịch bản.
BASIC_WORDS = frozenset("""
a an the and or but so because if then than to of in on at for with from by about after before up down out
i you he she it we they me him her us them my your his its our their this that these those here there
is am are was were be been do does did have has had can could will would shall should may must
what which who where when why how yes no not ok okay please thank thanks sorry hello hi good great nice
very really too more most some any one two three four five ten many much all every each other another
want like go come see look say tell try make get take give know think help let lets show again time day today
now next new big small little long first last best well also just only still yet back way there's it's
don't do you're i'm let's that's what's thing things something anything else people person
eat drink live talk play happy morning week weekend school class food ready learn sit done word words sentence place
own welcome english teacher tree hand fruit family families together home friend
""".split())


@dataclass
class ReviewRow:
    key: str
    group: str
    context: str
    content: str
    flags: list[str] = field(default_factory=list)

    def cells(self) -> list[str]:
        return [self.key, self.group, self.context, self.content, "; ".join(self.flags), "", "", ""]


@dataclass
class ReviewSheet:
    name: str
    title: str
    rows: list[ReviewRow]


# ---------- kiểm tra tự động (hàm thuần) ----------

def _tokens(text: str) -> list[str]:
    for name in BUDDY_NAMES:  # tên nhân vật không phải từ tiếng Anh
        text = text.replace(name, " ")
    return re.findall(r"[a-z]+(?:'[a-z]+)?", text.casefold().replace("’", "'"))


def words_outside(text: str, allowed: set[str]) -> list[str]:
    """Từ không thuộc BASIC_WORDS và không thuộc danh sách từ của kịch bản (để người duyệt kiểm cấp độ)."""
    out: list[str] = []
    for w in _tokens(text):
        base = w[:-1] if w.endswith("s") and w[:-1] in allowed else w
        if w not in BASIC_WORDS and base not in allowed and w not in out:
            out.append(w)
    return out


def vi_text_flags(text: str, *, max_chars: int | None = None) -> list[str]:
    flags = []
    t = (text or "").strip()
    if not t:
        return ["trống"]
    if not any(ch in VI_CHARS for ch in t.casefold()):
        flags.append("không có dấu tiếng Việt")
    if FORBIDDEN_VI.search(t):
        flags.append("có từ 'sai/kém/yếu' (chỉ cần sửa nếu hiển thị cho trẻ em)")
    if max_chars and len(t) > max_chars:
        flags.append(f"dài {len(t)} ký tự (> {max_chars})")
    return flags


def question_flags(q: str, allowed: set[str], others: list[str], *, max_words: int = 12) -> list[str]:
    from app.teacher import logic

    flags = []
    if logic.question_count(q) != 1:
        flags.append(f"số câu hỏi = {logic.question_count(q)} (cần 1)")
    if PERSONAL_EN.search(q):
        flags.append(f"có từ thông tin cá nhân: {PERSONAL_EN.search(q).group(0)}")
    if len(q.split()) > max_words:
        flags.append(f"{len(q.split())} từ (> {max_words})")
    outside = words_outside(q, allowed)
    if outside:
        flags.append("ngoài danh sách từ (kiểm cấp độ): " + ", ".join(outside))
    dup = [o for o in others if logic.is_repeat_question(q, [o])]
    if dup:
        flags.append("gần trùng câu khác: " + " | ".join(dup))
    return flags


# ---------- gom nội dung ----------

def taxonomy_rows() -> tuple[list[ReviewRow], list[ReviewRow]]:
    from app.core.languages import get_language_config
    from app.learning.error_hints import load_error_hints
    from app.learning.weakness_report import CODE_TO_GROUP, SECOND_EXAMPLES
    from app.retrieval.corpus import load_lessons

    config = get_language_config("en")
    lessons = {lesson.document_id for lesson in load_lessons("en")}
    hints = load_error_hints()
    tax_rows, hint_rows = [], []
    for t in config.error_taxonomy:
        flags = []
        wrong, right = getattr(t, "example_wrong", "") or "", getattr(t, "example_right", "") or ""
        is_other = t.id == "other"  # mã dự phòng: cố ý không có ví dụ, không gắn bài
        if not is_other and (not wrong or not right or wrong.strip("- ") == ""):
            flags.append("thiếu ví dụ sai → đúng")
        elif not is_other and wrong.strip() == right.strip():
            flags.append("ví dụ sai và đúng giống nhau")
        if not t.topics and not is_other:
            flags.append("chưa gắn bài học")
        missing = [d for d in t.topics if d not in lessons]
        if missing:
            flags.append("bài học không có trong corpus: " + ", ".join(missing))
        group = CODE_TO_GROUP.get(t.id)
        if t.id != "other" and group is None:
            flags.append("chưa thuộc nhóm hiển thị nào")
        second = SECOND_EXAMPLES.get(t.id)
        if t.id != "other" and second is None:
            flags.append("thiếu ví dụ thứ 2 (bài học nhỏ)")
        elif second and second[0].strip() == second[1].strip():
            flags.append("ví dụ thứ 2: sai và đúng giống nhau")
        flags += [f"tên: {f}" for f in vi_text_flags(t.name_vi)]
        flags += [f"mô tả: {f}" for f in vi_text_flags(getattr(t, "description_vi", ""))]
        content = (f"Tên: {t.name_vi}\nMô tả: {getattr(t, 'description_vi', '')}\n"
                   f"Ví dụ 1: {wrong} → {right}\n"
                   + (f"Ví dụ 2 (bài học nhỏ): {second[0]} → {second[1]}\n" if second else "")
                   + f"Nhóm hiển thị: {group[1] if group else '(không)'}")
        tax_rows.append(ReviewRow(f"taxonomy.{t.id}", "Taxonomy lỗi", f"mã {t.id} · bài: {', '.join(t.topics) or '(không)'}",
                                  content, flags))
        h = hints.get(t.id)
        if h is None:
            hint_rows.append(ReviewRow(f"hint.{t.id}", "Gợi ý theo mã lỗi", f"mã {t.id}", "(chưa có gợi ý — dùng gợi ý 'other')",
                                       ["thiếu gợi ý"]))
            continue
        for level, text in (("hint_l1_vi", h.hint_l1_vi), ("hint_l2_vi", h.hint_l2_vi), ("explain_vi", h.explain_vi)):
            usage = {"hint_l1_vi": "gợi ý lần sai 1", "hint_l2_vi": "gợi ý lần sai 2 + giải thích thay thế ở giáo viên ảo",
                     "explain_vi": "giải thích sau khi chốt đáp án"}[level]
            hint_rows.append(ReviewRow(f"hint.{t.id}.{level}", "Gợi ý theo mã lỗi", f"mã {t.id} · {usage}", text,
                                       vi_text_flags(text, max_chars=220)))
    return tax_rows, hint_rows


def teacher_rows() -> tuple[list[ReviewRow], list[ReviewRow]]:
    from app.teacher.scenarios import CLOSING_QUESTIONS, FREE_TOPIC, GUIDES, SCENARIOS, STEP_QUESTIONS

    q_rows, s_rows = [], []
    for s in (*SCENARIOS, FREE_TOPIC):
        allowed = {w for words in s.words.values() for phrase in words for w in _tokens(phrase)}
        roles, steps = GUIDES.get(s.scenario_id, ("", ()))
        adult, child = STEP_QUESTIONS.get(s.scenario_id, ((), ()))
        for age, opening, qs in (("người lớn", s.opening_en, adult), ("child", s.opening_child_en, child)):
            q_rows.append(ReviewRow(f"teacher.{s.scenario_id}.opening.{'child' if age == 'child' else 'adult'}",
                                    "Câu mở đầu giáo viên", f"{s.title_vi} · {age}", opening,
                                    question_flags(opening, allowed, [], max_words=20)))
            for i, q in enumerate(qs):
                step = steps[i] if i < len(steps) else "(ngoài số bước)"
                others = [o for j, o in enumerate(qs) if j != i]
                q_rows.append(ReviewRow(f"teacher.{s.scenario_id}.step{i}.{'child' if age == 'child' else 'adult'}",
                                        "Câu hỏi soạn sẵn (fallback)", f"{s.title_vi} · {age} · bước {i}: {step}", q,
                                        question_flags(q, allowed, others)))
        s_rows.append(ReviewRow(f"scenario.{s.scenario_id}.role", "Kịch bản giáo viên", s.title_vi,
                                f"Tình huống: {s.brief_en}\nVai: {roles}\nCác bước: {' → '.join(steps)}", []))
        for g_i, g in enumerate(s.goals):
            s_rows.append(ReviewRow(f"scenario.{s.scenario_id}.goal{g_i}", "Mục tiêu kịch bản", s.title_vi,
                                    f"{g.label_vi} · từ khớp: {', '.join(g.words) or '(không)'}", vi_text_flags(g.label_vi)))
        seen: dict[str, str] = {}
        for level in ("A1", "A2", "B1"):
            words = s.words.get(level, ())
            dup = [w for w in words if w in seen]
            for w in words:
                seen.setdefault(w, level)
            flags = [f"trùng với mức thấp hơn: {', '.join(dup)}"] if dup else []
            if not words:
                flags.append("trống")
            s_rows.append(ReviewRow(f"scenario.{s.scenario_id}.words.{level}", "Danh sách từ theo mức",
                                    f"{s.title_vi} · {level}", ", ".join(words), flags))
    for i, q in enumerate(CLOSING_QUESTIONS):
        q_rows.append(ReviewRow(f"teacher.closing{i}", "Câu kết thúc nhẹ", "dùng khi đã hết bước", q,
                                question_flags(q, set(), [o for o in CLOSING_QUESTIONS if o != q])))
    return q_rows, s_rows


def letter_rows() -> list[ReviewRow]:
    """Ghép thư mẫu thật qua build_weekly_letter (số liệu cố định 4 ngày / 9 bài) để người duyệt đọc đúng câu chữ cuối."""
    from datetime import UTC

    from app.learning.weakness_report import TrendComparison
    from app.learning.weekly_letter import (ALLOWED_BUDDY_NAMES, MAX_WORDS_ADULT, MAX_WORDS_CHILD, build_weekly_letter,
                                            select_template_index)

    class Profile:
        def __init__(self, kind: str, age: str):
            self.buddy_kind, self.age_group, self.buddy_name, self.current_level_code = kind, age, "", "A1"

    rows: list[ReviewRow] = []
    trends = (("hoạt động · tiến bộ", 4, 9, TrendComparison("improving", "tiến bộ", 3, 6)),
              ("hoạt động · chưa đủ dữ liệu", 4, 9, TrendComparison("insufficient_data", "chưa đủ dữ liệu", 1, 0)),
              ("không hoạt động", 0, 0, TrendComparison("insufficient_data", "chưa đủ dữ liệu", 0, 0)))
    for kind, name in ALLOWED_BUDDY_NAMES.items():
        for age in ("adult", "child"):
            for label, days, ex, trend in trends:
                seen_idx: set[int] = set()
                for week in range(1, 10):
                    idx = select_template_index("review", 2026, week)
                    if idx in seen_idx:
                        continue
                    seen_idx.add(idx)
                    now = datetime.fromisocalendar(2026, week, 3).replace(hour=3, tzinfo=UTC)
                    letter = build_weekly_letter(user_id="review", profile=Profile(kind, age), active_days_7d=days,
                                                 total_exercises_7d=ex, trend_14d=trend, top_weakness=None,
                                                 recommended_lesson_id="gram-en-a1-be-001",
                                                 recommended_lesson_title="Động từ to be", now=now)
                    flags = vi_text_flags(letter.body_vi)
                    limit = MAX_WORDS_CHILD if age == "child" else MAX_WORDS_ADULT
                    if letter.word_count > limit:
                        flags.append(f"{letter.word_count} từ (> {limit})")
                    nums = set(re.findall(r"\d+", letter.body_vi)) - {str(days), str(ex)}
                    if nums:
                        flags.append("có số không thuộc dữ liệu: " + ", ".join(sorted(nums)))
                    others = [n for n in ALLOWED_BUDDY_NAMES.values() if n != name and n in letter.body_vi]
                    if others:
                        flags.append("nhắc nhầm nhân vật: " + ", ".join(others))
                    rows.append(ReviewRow(f"letter.{kind}.{age}.{'inactive' if days == 0 else trend.status}.t{letter.template_index}",
                                          "Thư tuần (đã ghép)", f"{name} · {age} · {label} · mẫu {letter.template_index}",
                                          f"{letter.title_vi}\n{letter.body_vi}\n[nút: {letter.next_label_vi}]", flags))
                    if len(seen_idx) == 3:
                        break
    return rows


def build_sheets() -> list[ReviewSheet]:
    tax, hints = taxonomy_rows()
    questions, scenarios = teacher_rows()
    return [
        ReviewSheet("1_Taxonomy", "Taxonomy lỗi + nhóm hiển thị + ví dụ", tax),
        ReviewSheet("2_Goi_y_loi", "Gợi ý / giải thích theo mã lỗi", hints),
        ReviewSheet("3_Cau_hoi_GV", "Câu mở đầu + câu hỏi soạn sẵn của giáo viên ảo", questions),
        ReviewSheet("4_Kich_ban", "Kịch bản, mục tiêu, danh sách từ theo mức", scenarios),
        ReviewSheet("5_Thu_tuan", "Thư tuần (ghép mẫu thật)", letter_rows()),
    ]


# ---------- ghi / đọc .xlsx bằng thư viện chuẩn ----------

_ILLEGAL_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _col(i: int) -> str:
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def _cell(ref: str, value: str, style: int) -> str:
    text = escape(_ILLEGAL_XML.sub("", str(value)))
    return f'<c r="{ref}" t="inlineStr" s="{style}"><is><t xml:space="preserve">{text}</t></is></c>'


def _sheet_xml(rows: list[list[str]], widths: list[int], *, header: bool, decision_col: int | None, warn_col: int | None) -> str:
    out = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
           '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">']
    if header:
        out.append('<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" '
                   'state="frozen"/></sheetView></sheetViews>')
    out.append("<cols>" + "".join(f'<col min="{i + 1}" max="{i + 1}" width="{w}" customWidth="1"/>' for i, w in enumerate(widths))
               + "</cols><sheetData>")
    for r, row in enumerate(rows, 1):
        cells = []
        for c, v in enumerate(row):
            style = 1 if header and r == 1 else (3 if c == warn_col and v else 2)
            cells.append(_cell(f"{_col(c)}{r}", v, style))
        out.append(f'<row r="{r}">' + "".join(cells) + "</row>")
    out.append("</sheetData>")
    if header and len(rows) > 1:
        out.append(f'<autoFilter ref="A1:{_col(len(rows[0]) - 1)}{len(rows)}"/>')
    if decision_col is not None and len(rows) > 1:
        ref = f"{_col(decision_col)}2:{_col(decision_col)}{len(rows)}"
        out.append(f'<dataValidations count="1"><dataValidation type="list" allowBlank="1" showErrorMessage="1" sqref="{ref}">'
                   f'<formula1>"{",".join(DECISIONS)}"</formula1></dataValidation></dataValidations>')
    out.append("</worksheet>")
    return "".join(out)


_STYLES = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
           '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
           '<fills count="4"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
           '<fill><patternFill patternType="solid"><fgColor rgb="FFDDEBF7"/></patternFill></fill>'
           '<fill><patternFill patternType="solid"><fgColor rgb="FFFFF2CC"/></patternFill></fill></fills>'
           '<borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs>'
           '<cellXfs count="4"><xf/>'
           '<xf fontId="1" fillId="2" applyFont="1" applyFill="1" applyAlignment="1"><alignment wrapText="1" vertical="top"/></xf>'
           '<xf applyAlignment="1"><alignment wrapText="1" vertical="top"/></xf>'
           '<xf fillId="3" applyFill="1" applyAlignment="1"><alignment wrapText="1" vertical="top"/></xf>'
           '</cellXfs></styleSheet>')


def guide_rows(sheets: list[ReviewSheet], generated: str) -> list[list[str]]:
    rows = [["Mục", "Nội dung"],
            ["Mục đích", "Duyệt toàn bộ nội dung Tuần 13 đang mang nhãn \"CHƯA DUYỆT\" (do Claude soạn). Sau khi duyệt, các nhãn "
                         "\"gợi ý\" có thể được bỏ ở những phần đã Đạt."],
            ["Cách điền", "Mỗi dòng: chọn cột \"Quyết định\" = Đạt / Sửa / Bỏ (danh sách thả xuống). Nếu Sửa: ghi nội dung mới vào "
                          "\"Nội dung sửa\". Ghi chú tự do ở cột cuối. KHÔNG sửa cột \"Mã mục\" (dùng để áp quyết định vào code)."],
            ["Cảnh báo tự động", "Ô tô vàng = máy phát hiện điểm cần xem (không dấu, quá dài, từ ngoài danh sách cấp độ, gần trùng, "
                                 "từ 'sai/kém/yếu'...). Chỉ là gợi ý; ô trống KHÔNG có nghĩa là nội dung đã đúng."],
            ["Tiêu chí chung", "Tiếng Anh đúng, tự nhiên, đúng cấp độ A1–B1 (child: A1, câu rất ngắn). Tiếng Việt có dấu, nhẹ nhàng, "
                               "không dùng 'sai/kém/yếu' với trẻ em. Không hỏi thông tin cá nhân. Chỉ dùng Bé Mèo, Rùa Bảo, Thỏ Bông."],
            ["Lưu ý ngữ cảnh", "Gợi ý mức 2 (hint_l2_vi) giờ cũng được dùng làm lời giải thích thay thế ở giáo viên ảo khi AI viết "
                               "không dấu — nên kiểm xem gợi ý có đủ chung để dùng cho nhiều câu khác nhau không."],
            ["Tạo lúc", f"{generated} bằng scripts/export_content_review.py (chạy lại cho cùng nội dung nếu code chưa đổi)."]]
    for s in sheets:
        n_flag = sum(1 for r in s.rows if r.flags)
        rows.append([f"Sheet {s.name}", f"{s.title}: {len(s.rows)} mục, {n_flag} mục có cảnh báo tự động"])
    return rows


def write_review_xlsx(sheets: list[ReviewSheet], out: Path, generated: str) -> None:
    widths = [30, 20, 34, 60, 40, 14, 40, 30]
    all_sheets = [("Huong_dan", _sheet_xml(guide_rows(sheets, generated), [22, 110], header=True, decision_col=None, warn_col=None))]
    for s in sheets:
        rows = [list(HEADERS)] + [r.cells() for r in s.rows]
        all_sheets.append((s.name, _sheet_xml(rows, widths, header=True, decision_col=5, warn_col=4)))
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
          '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
          + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
                    'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                    for i in range(1, len(all_sheets) + 1)) + "</Types>")
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="xl/workbook.xml"/></Relationships>')
    wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
          + "".join(f'<sheet name="{escape(n)}" sheetId="{i}" r:id="rId{i}"/>' for i, (n, _) in enumerate(all_sheets, 1))
          + "</sheets></workbook>")
    wb_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
               '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
               + "".join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                         f'Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(all_sheets) + 1))
               + f'<Relationship Id="rId{len(all_sheets) + 1}" '
                 'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
               + "</Relationships>")
    out.parent.mkdir(parents=True, exist_ok=True)
    fixed = (1980, 1, 1, 0, 0, 0)  # thời gian cố định trong zip → cùng nội dung cho cùng byte
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        def put(name: str, data: str) -> None:
            zf.writestr(zipfile.ZipInfo(name, fixed), data.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)

        put("[Content_Types].xml", ct)
        put("_rels/.rels", rels)
        put("xl/workbook.xml", wb)
        put("xl/_rels/workbook.xml.rels", wb_rels)
        put("xl/styles.xml", _STYLES)
        for i, (_, xml) in enumerate(all_sheets, 1):
            put(f"xl/worksheets/sheet{i}.xml", xml)


def read_review_xlsx(path: Path) -> dict[str, list[dict[str, str]]]:
    """Đọc ngược file đã duyệt: {tên sheet: [ {tiêu đề cột: giá trị}, ... ]}. Hỗ trợ inlineStr và sharedStrings
    (Excel lưu lại thường chuyển sang sharedStrings)."""
    import xml.etree.ElementTree as ET

    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    rid_attr = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    with zipfile.ZipFile(path) as zf:
        shared = []
        if "xl/sharedStrings.xml" in zf.namelist():
            for si in ET.fromstring(zf.read("xl/sharedStrings.xml")).findall("m:si", ns):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{ns['m']}}}t")))
        rels = {r.attrib["Id"]: r.attrib["Target"] for r in ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))}
        result: dict[str, list[dict[str, str]]] = {}
        for sh in ET.fromstring(zf.read("xl/workbook.xml")).findall(".//m:sheet", ns):
            target = rels[sh.attrib[rid_attr]].lstrip("/")
            target = target if target.startswith("xl/") else f"xl/{target}"
            grid: list[list[str]] = []
            for row in ET.fromstring(zf.read(target)).findall(".//m:sheetData/m:row", ns):
                vals: list[str] = []
                for c in row.findall("m:c", ns):
                    letters = "".join(ch for ch in c.attrib.get("r", "A1") if ch.isalpha())
                    idx = 0
                    for ch in letters:
                        idx = idx * 26 + ord(ch) - 64
                    while len(vals) < idx:
                        vals.append("")
                    t = c.attrib.get("t", "")
                    if t == "inlineStr":
                        v = "".join(x.text or "" for x in c.iter(f"{{{ns['m']}}}t"))
                    else:
                        v_el = c.find("m:v", ns)
                        v = "" if v_el is None or v_el.text is None else (shared[int(v_el.text)] if t == "s" else v_el.text)
                    vals[idx - 1] = v
                grid.append(vals)
            head = grid[0] if grid else []
            result[sh.attrib["name"]] = [{h: (r[i] if i < len(r) else "") for i, h in enumerate(head) if h} for r in grid[1:]]
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--summary", action="store_true", help="chỉ in thống kê, không ghi file")
    args = parser.parse_args(argv)
    sheets = build_sheets()
    for s in sheets:
        print(f"{s.name:14} {len(s.rows):4} mục · {sum(1 for r in s.rows if r.flags):3} mục có cảnh báo tự động")
    total = sum(len(s.rows) for s in sheets)
    print(f"Tổng: {total} mục")
    if args.summary:
        return 0
    write_review_xlsx(sheets, args.out, datetime.now().strftime("%Y-%m-%d"))
    back = read_review_xlsx(args.out)
    assert sum(len(v) for k, v in back.items() if k != "Huong_dan") == total, "đọc ngược không khớp số mục"
    print(f"Đã ghi: {args.out.relative_to(ROOT) if args.out.is_relative_to(ROOT) else args.out} (đọc ngược khớp {total} mục)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
