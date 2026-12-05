"""Tuần 13 – Bước 3: test bộ hồ sơ duyệt nội dung (scripts/export_content_review.py). 0 DB, 0 LLM."""
import sys
import zipfile

import pytest

from app.core.config import PROJECT_ROOT
from app.core.languages import get_language_config
from app.teacher.scenarios import CLOSING_QUESTIONS, STEP_QUESTIONS

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
import export_content_review as ecr  # noqa: E402


@pytest.fixture(scope="module")
def sheets():
    return ecr.build_sheets()


def _by_name(sheets):
    return {s.name: s for s in sheets}


# ---------- kiểm tra tự động (hàm thuần) ----------

@pytest.mark.parametrize(("text", "expected"), [
    ("Dùng an trước apple nhé.", []),
    ("Dung an truoc apple nhe.", ["không có dấu tiếng Việt"]),
    ("Bạn làm sai rồi.", ["có từ 'sai/kém/yếu' (chỉ cần sửa nếu hiển thị cho trẻ em)"]),
    ("Học sinh yếu cần luyện.", ["có từ 'sai/kém/yếu' (chỉ cần sửa nếu hiển thị cho trẻ em)"]),
    ("Sài Gòn rất đẹp.", []),  # "Sài" không phải "sai"
    ("Từ sailor nghĩa là thủy thủ.", []),  # "sai" nằm trong từ khác → không cảnh báo
    ("", ["trống"]),
])
def test_vi_text_flags(text, expected):
    assert ecr.vi_text_flags(text) == expected


def test_vi_text_flags_length():
    assert ecr.vi_text_flags("Câu " * 80, max_chars=220)[-1].startswith("dài ")


def test_question_flags():
    allowed = {"rice", "water"}
    assert ecr.question_flags("Do you want rice?", allowed, []) == []
    assert any("số câu hỏi = 0" in f for f in ecr.question_flags("You want rice.", allowed, []))
    assert any("số câu hỏi = 2" in f for f in ecr.question_flags("Rice? Water?", allowed, []))
    assert any("thông tin cá nhân: name" in f for f in ecr.question_flags("What is your name?", allowed, []))
    assert any("which school" in f.lower() for f in ecr.question_flags("Which school do you go to?", allowed, []))
    assert not any("thông tin cá nhân" in f for f in ecr.question_flags("What do you do after school?", allowed, []))
    assert any("> 12" in f for f in ecr.question_flags("Do " + "you " * 12 + "want rice?", allowed, []))
    assert any("restaurant" in f for f in ecr.question_flags("Is the restaurant big?", allowed, []))
    assert any("gần trùng" in f for f in ecr.question_flags("Do you want rice?", allowed, ["Do you want the rice?"]))


def test_words_outside_ignores_buddy_names_and_basic_words():
    assert ecr.words_outside("Hi! I'm Bé Mèo. Do you want rice?", {"rice"}) == []
    assert ecr.words_outside("Do you want noodles?", {"noodle"}) == []  # số nhiều của từ trong danh sách
    assert ecr.words_outside("What is your favourite colour?", {"favorite", "color"}) == ["favourite", "colour"]


# ---------- độ phủ nội dung ----------

def test_covers_every_unreviewed_item(sheets):
    by = _by_name(sheets)
    codes = [t.id for t in get_language_config("en").error_taxonomy]
    assert [r.key for r in by["1_Taxonomy"].rows] == [f"taxonomy.{c}" for c in codes]
    q_contents = [r.content for r in by["3_Cau_hoi_GV"].rows]
    for adult, child in STEP_QUESTIONS.values():
        for q in (*adult, *child):
            assert q in q_contents
    for q in CLOSING_QUESTIONS:
        assert q in q_contents
    assert len(by["5_Thu_tuan"].rows) == 3 * 2 * 3 * 3  # 3 nhân vật × 2 nhóm tuổi × 3 tình huống × 3 mẫu xoay vòng
    assert {r.key.split(".")[-1] for r in by["5_Thu_tuan"].rows} == {"t0", "t1", "t2"}


def test_keys_unique_ascii_and_no_personal_data(sheets):
    rows = [r for s in sheets for r in s.rows]
    keys = [r.key for r in rows]
    assert len(keys) == len(set(keys)) and all(k.isascii() and " " not in k for k in keys)
    for r in rows:
        assert "@" not in r.content


def test_known_findings_are_flagged(sheets):
    by = _by_name(sheets)
    tax = {r.key: r.flags for r in by["1_Taxonomy"].rows}
    assert "chưa gắn bài học" in tax["taxonomy.word_choice_literal"]
    assert tax["taxonomy.other"] == []  # mã dự phòng: cố ý không có ví dụ / bài học
    assert not any("giống nhau" in f for f in tax["taxonomy.spelling_capitalization"])  # khác nhau ở chữ hoa
    q = {r.key: r.flags for r in by["3_Cau_hoi_GV"].rows}
    assert any("favourite" in f for f in q["teacher.introduce_yourself.step1.adult"])


# ---------- ghi / đọc .xlsx ----------

def test_xlsx_round_trip_and_deterministic(sheets, tmp_path):
    a, b = tmp_path / "a.xlsx", tmp_path / "b.xlsx"
    ecr.write_review_xlsx(sheets, a, "2026-12-05")
    ecr.write_review_xlsx(sheets, b, "2026-12-05")
    assert a.read_bytes() == b.read_bytes()
    back = ecr.read_review_xlsx(a)
    assert list(back) == ["Huong_dan", *[s.name for s in sheets]]
    for s in sheets:
        assert [row["Mã mục"] for row in back[s.name]] == [r.key for r in s.rows]
        assert [row["Nội dung hiện tại"] for row in back[s.name]] == [r.content for r in s.rows]
        assert all(row["Quyết định (Đạt/Sửa/Bỏ)"] == "" for row in back[s.name])
    with zipfile.ZipFile(a) as zf:
        sheet2 = zf.read("xl/worksheets/sheet2.xml").decode("utf-8")
    assert '<formula1>"Đạt,Sửa,Bỏ"</formula1>' in sheet2 and 'sqref="F2:F' in sheet2


def test_read_review_xlsx_sees_reviewer_decisions(sheets, tmp_path):
    """Giả lập người duyệt điền cột Quyết định (dạng sharedStrings như Excel lưu) → đọc ngược đúng."""
    path = tmp_path / "x.xlsx"
    one = [ecr.ReviewSheet("S", "t", [ecr.ReviewRow("k.1", "g", "c", "nội dung")])]
    ecr.write_review_xlsx(one, path, "2026-12-05")
    with zipfile.ZipFile(path) as zf:
        files = {n: zf.read(n) for n in zf.namelist()}
    xml = files["xl/worksheets/sheet2.xml"].decode("utf-8")
    xml = xml.replace('<c r="F2" t="inlineStr" s="2"><is><t xml:space="preserve"></t></is></c>', '<c r="F2" t="s"><v>0</v></c>')
    files["xl/worksheets/sheet2.xml"] = xml.encode("utf-8")
    files["xl/sharedStrings.xml"] = ('<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="1" '
                                     'uniqueCount="1"><si><t>Sửa</t></si></sst>').encode("utf-8")
    with zipfile.ZipFile(path, "w") as zf:
        for n, data in files.items():
            zf.writestr(n, data)
    back = ecr.read_review_xlsx(path)
    assert back["S"][0]["Mã mục"] == "k.1" and back["S"][0]["Quyết định (Đạt/Sửa/Bỏ)"] == "Sửa"


def test_committed_workbook_matches_current_content():
    """File .xlsx trong repo phải khớp nội dung hiện tại (nếu đổi nội dung mà quên xuất lại → đỏ)."""
    committed = ecr.read_review_xlsx(ecr.DEFAULT_OUT)
    for s in ecr.build_sheets():
        assert [(row["Mã mục"], row["Nội dung hiện tại"], row["Cảnh báo tự động"]) for row in committed[s.name]] == \
               [(r.key, r.content, "; ".join(r.flags)) for r in s.rows], s.name


def test_summary_mode_writes_nothing(tmp_path, capsys):
    out = tmp_path / "none.xlsx"
    assert ecr.main(["--summary", "--out", str(out)]) == 0
    assert not out.exists() and "Tổng: 238 mục" in capsys.readouterr().out
