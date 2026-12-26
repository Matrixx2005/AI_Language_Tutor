"""Nhập đề từ Word: các kiểu soạn thường gặp, nguồn đáp án, câu cần xem lại, API xem trước → lưu nháp. 0 LLM."""
from __future__ import annotations

import base64
import io
import zipfile
from dataclasses import replace

import pytest

from app.core.config import get_settings
from app.core.languages import get_language_config
from app.exams import word
from app.exams.questions import QuestionDraft, validate

ADMIN = "word-admin@example.com"
NORM = get_language_config("en").exercises.normalization


def read(paragraphs, tables=(), **kw) -> word.Reading:
    return word.parse(word.build_docx(paragraphs, tables), NORM, **kw)


def answers(reading) -> list[list[str]]:
    return [it.draft.answers for it in reading.items]


def test_file_mau_doc_lai_sach_loi():
    r = word.parse(word.template(), NORM)
    assert r.notes == [] and [it.problems for it in r.items] == [[], [], []]
    first, second, third = (it.draft for it in r.items)
    assert (first.prompt, first.options, first.answers) == ("She ___ a student.", ["is", "are", "am", "be"], ["is"])
    assert (first.topic, first.explanation) == ("Động từ to be", "She đi với is.")
    assert second.options == ["go", "goes", "went", "gone"] and second.answers == ["went"]
    assert (third.question_type, third.answers) == ("fill", ["are", "'re"])


@pytest.mark.parametrize("line", ["Câu 1. She ___ here.", "Câu 1: She ___ here.", "Question 1. She ___ here.", "1. She ___ here.", "1) She ___ here.",
                                  "Câu 1 (0,25 điểm): She ___ here.", "Câu 1 She ___ here.", "CÂU 1. She ……… here.", "Câu 1. She ........ here."])
@pytest.mark.parametrize("options", [["A. is", "B. are"], ["A. is B. are"], ["A. is\tB. are"], ["A) is   B) are"]])
def test_cac_cach_viet_cau_va_phuong_an(line, options):
    r = read([line, *options, "1A"], key_text="1A")
    assert (r.items[0].draft.prompt, r.items[0].draft.options, r.items[0].draft.answers) == ("She ___ here.", ["is", "are"], ["is"])
    assert r.items[0].problems == []


@pytest.mark.parametrize(("options", "source"), [
    ([[("A", ""), ". is"], [("B", "u"), ". are"], "C. am"], "gạch chân"),
    ([[("A. is", ""), "   ", ("B. are", "u"), "   C. am"]], "gạch chân"),
    (["A. is", "*B. are", "C. am"], "dấu *"),
    (["A. is", [("B. are", "red")], "C. am"], "tô màu"),
    (["A. is", ["B. ", ("are", "red")], "C. am"], "tô màu"),
    (["A. is", "B. are", "C. am", "Đáp án: B"], "dòng Đáp án"),
    (["A. is", "B. are", "C. am", "Chọn B"], "dòng Đáp án"),
    (["A. is", "B. are", "C. am", "Lời giải: You đi với are. Chọn B."], "lời giải"),
])
def test_dap_an_danh_dau_trong_de(options, source):
    item = read(["Câu 1. You ___ here.", *options]).items[0]
    assert item.draft.answers == ["are"] and item.answer_source == source and item.problems == []


@pytest.mark.parametrize(("paragraphs", "tables"), [
    (["HẾT", "1A 2B 3. went"], []),
    (["-----HẾT-----", "BẢNG ĐÁP ÁN", "1. A", "2. B", "3. went"], []),
    (["ĐÁP ÁN", "1.A   2.B   3.went"], []),
    (["Đáp án"], [[["Câu", "1", "2", "3"], ["Chọn", "A", "B", "went"]]]),
    (["ANSWER KEY"], [[["Câu", "Đáp án"], ["1", "A"], ["2", "B"], ["3", "went"]]]),
    (["HẾT"], [[["1.A", "2.B", "3.went"]]]),
    (["HẾT", "Câu 1: Chọn A", "Câu 2. B. vì chủ ngữ số nhiều", "Câu 3: went"], []),
])
def test_dap_an_cuoi_de(paragraphs, tables):
    r = read(["Câu 1. She ___ here.", "A. is", "B. are", "Câu 2. They ___ here.", "A. is", "B. are", "Câu 3. He ___ home yesterday.", *paragraphs], tables)
    assert answers(r) == [["is"], ["are"], ["went"]] and all(not it.problems for it in r.items)


def test_bang_dap_an_khong_tieu_de_va_file_dap_an_rieng():
    q = ["Câu 1. She ___ here.", "A. is", "B. are", "Câu 2. They ___ here.", "A. is", "B. are"]
    assert answers(read(q, [[["1", "2"], ["A", "B"]]])) == [["is"], ["are"]]
    key = word.build_docx(["Đáp án đề số 1", "1. A", "2. B"])
    r = read(q, key_file=key)
    assert answers(r) == [["is"], ["are"]] and r.items[0].answer_source == "phần đáp án"
    assert "Không đọc được đáp án nào" in read(q, key_text="chưa có").notes[0]


def test_hai_nguon_dap_an_khac_nhau_thi_khong_doan():
    q = ["Câu 1. You ___ here.", "A. is", [("B", "u"), ". are"], "HẾT", "1A"]
    item = read(q).items[0]
    assert item.draft.answers == [] and any("khác nhau: gạch chân là B, phần đáp án là A" in p for p in item.problems)
    q[2] = "B. are"
    item = read(q, key_text="1B").items[0]
    assert item.draft.answers == [] and any("trong đề là A" in p and "gửi kèm là B" in p for p in item.problems)
    item = read(["Câu 1. You ___ here.", "*A. is", "*B. are", "C. am"]).items[0]
    assert item.draft.answers == [] and "Có 2 phương án" in item.problems[0]


def test_nhung_dong_de_nham():
    r = read(["PHẦN I. TRẮC NGHIỆM", "Mark the letter A, B, C, or D to indicate the correct answer to each of the following questions.",
              "Câu 1. The answer is ___.", "A. easy", "B. ease", "Câu 2. Vitamin A is good for ___.", "A. eyes", "B. eye",
              "Mark the letter A, B, C, or D to indicate the word CLOSEST in meaning to the capitalised word.",
              "Câu 3. He is GLAD.", "A. happy", "B. sad", "Questions 4 to 5: Rewrite the sentences.", "Câu 4. I like tea. (enjoy)", "Đáp án: I enjoy tea"],
             key_text="1A 2A 3A")
    assert [it.number for it in r.items] == [1, 2, 3, 4] and all(not it.problems for it in r.items)
    prompts = [it.draft.prompt for it in r.items]
    assert prompts[0] == "The answer is ___." and prompts[1] == "Vitamin A is good for ___."
    assert "CLOSEST" in prompts[2] and prompts[2].endswith("He is GLAD.") and r.items[1].draft.options == ["eyes", "eye"]
    assert prompts[3] == "Questions 4 to 5: Rewrite the sentences.\nI like tea. (enjoy)"


def test_ten_truong_va_tieu_de_phan_khong_dinh_vao_cau_hoi():
    r = read(["SỞ GIÁO DỤC", "ĐỀ KIỂM TRA", "PHẦN I", "Câu 1. They ___ ready.", "PHẦN II. ĐIỀN TỪ", "Câu 2. He ___ ready.",
              "PHẦN III. Complete the sentences with the correct form.", "Câu 3. She (go) ___."], key_text="1. are\n2. is\n3. goes")
    assert [it.draft.prompt for it in r.items] == ["They ___ ready.", "He ___ ready.", "PHẦN III. Complete the sentences with the correct form.\nShe (go) ___."]


def test_so_nam_o_dau_dong_khong_thanh_cau_moi():
    r = read(["1. When was he born?", "1945. That was the year.", "2. Where ___ he?"], key_text="1. in 1945\n2. is | was")
    assert [it.number for it in r.items] == [1, 2] and answers(r) == [["in 1945"], ["is", "was"]]


def test_tieu_de_dap_an_cua_rieng_mot_cau_khong_cat_mat_cac_cau_sau():
    r = read(["Câu 1. She ___ here.", "A. is", "B. are", "Đáp án", "Câu 2. They ___ here.", "A. is", "B. are"], key_text="1A 2B")
    assert [it.number for it in r.items] == [1, 2] and answers(r) == [["is"], ["are"]]


def test_cho_trong_bang_khoang_trang_gach_chan():
    item = read([["Câu 1. She ", ("     ", "u"), " here."], "*A. is", "B. are"]).items[0]
    assert item.draft.prompt == "She ___ here." and item.problems == []


def test_cau_can_xem_lai():
    assert any("Thiếu đáp án" in p for p in read(["Câu 1. She ___.", "A. is", "B. are"]).items[0].problems)
    assert any("chỉ có 2 phương án" in p for p in read(["Câu 1. She ___.", "A. is", "B. are"], key_text="1D").items[0].problems)
    r = read(["Câu 1. She ___.", "*A. is", "B. are", "Câu 3. She ___.", "*A. is", "B. are"], key_text="9A")
    assert "Trùng với câu 1." in r.items[1].problems and "Không thấy câu: 2" in r.notes[0] and "9" in r.notes[1]
    r = read(["Phần 1", "Câu 1. She ___.", "A. is", "B. are", "Phần 2", "Câu 1. They ___.", "A. is", "B. are"], key_text="1A")
    assert answers(r) == [[], []] and "Số câu bị trùng: 1" in r.notes[0]
    assert any("nhiều ý" in p for p in read(["Câu 1. True or false?", "a) It is hot.", "b) It is cold."], key_text="1T").items[0].problems)


SOUND = "Mark the letter A, B, C, or D to indicate the word whose underlined part differs from the other three in pronunciation."


def test_cau_phat_am_giu_phan_gach_chan():
    options = [["A. h", ("a", "u"), "t"], ["B. n", ("a", "u"), "me"], ["C. c", ("a", "u"), "t"], ["D. m", ("a", "u"), "p"]]
    item = read([SOUND, "Câu 1.", *options], key_text="1B").items[0]
    assert item.problems == [] and item.draft.prompt == SOUND
    assert item.draft.options == ["h<u>a</u>t", "n<u>a</u>me", "c<u>a</u>t", "m<u>a</u>p"] and item.draft.answers == ["n<u>a</u>me"]
    # đáp án đánh dấu bằng gạch chân chữ cái: phần gạch chân của nội dung vẫn còn
    item = read([SOUND, "Câu 1.", options[0], [("B", "u"), ". n", ("a", "u"), "me"], *options[2:]]).items[0]
    assert item.problems == [] and item.draft.answers == ["n<u>a</u>me"]
    # đáp án ghi bằng chữ
    assert read([SOUND, "Câu 1.", *options], key_text="1. name").items[0].draft.answers == ["n<u>a</u>me"]
    # gạch cả phương án B làm mất phần cần gạch: phải báo
    item = read([SOUND, "Câu 1.", options[0], [("B. name", "u")], *options[2:]]).items[0]
    assert item.draft.answers == ["name"] and any("Phương án B thiếu phần gạch chân" in p for p in item.problems)


def test_cau_tim_loi_sai():
    line = ["Câu 1. My brother ", ("go", "u"), " to ", ("school", "u"), " by ", ("bike ", "u"), "every ", ("day", "u"), "."]
    prompt = "My brother <u>go</u> to <u>school</u> by <u>bike</u> every <u>day</u>."
    for extra in ([], ["     A      B      C      D"], ["A. go", "B. school", "C. bike", "D. day"]):
        item = read([line, *extra], key_text="1A").items[0]
        assert (item.draft.prompt, item.draft.options, item.draft.answers) == (prompt, ["go", "school", "bike", "day"], ["go"])
        assert item.problems == []
    item = read([line], key_text="1. goes").items[0]
    assert item.draft.question_type == "fill" and item.draft.answers == ["goes"]


def test_gach_chan_de_trang_tri_hoac_chua_ro():
    item = read([[("Choose the best answer.", "u")], ["Câu 1. ", ("She ___ here.", "u")], "*A. is", "B. are"]).items[0]
    assert item.draft.prompt == "She ___ here." and item.problems == []
    item = read(["Câu 1. She ___ here.", ["A. ", ("is", "u")], "B. are"]).items[0]
    assert item.draft.options == ["is", "are"] and item.draft.answers == [] and "gạch chân phần chữ" in item.problems[0]


def test_the_gach_chan_ghi_tay_phai_du_cap():
    ok = QuestionDraft("mcq", "Find <u>it</u>.", ["h<u>a</u>t", "hat"], ["hat"])
    assert validate(ok, NORM) == []
    assert "đủ cặp" in validate(replace(ok, prompt="Find <u>it."), NORM)[0]
    assert "không dùng được" in validate(QuestionDraft("fill", "x", [], ["<u>a</u>"]), NORM)[0]


def test_doan_van_doc_hieu():
    passage = "Tom lives in a small town near the sea. " * 15
    q = ["Read the passage and answer the questions.", passage, "Câu 1. Where does Tom live?", "*A. town", "B. city", "Câu 2. Is it big?", "A. yes", "*B. no"]
    r = read(q)
    assert all("đoạn văn" in it.problems[0] for it in r.items)
    r = read(q, copy_passages=True)
    assert all(not it.problems and "small town" in it.draft.prompt for it in r.items)


def _with_xml(document_body: str, extra: dict[str, str] | None = None) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(word.build_docx(["x"]))) as src, zipfile.ZipFile(out, "w") as dst:
        for name in src.namelist():
            data = src.read(name).decode("utf-8")
            if name == "word/document.xml":
                data = data[:data.index("<w:body>") + 8] + document_body + data[data.index("<w:p/>"):]
            dst.writestr(name, data)
        for name, data in (extra or {}).items():
            dst.writestr(name, data)
    return out.getvalue()


def test_so_cau_va_chu_cai_do_word_tu_danh():
    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    numbering = (f'<w:numbering {ns}><w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="Câu %1."/></w:lvl>'
                 '<w:lvl w:ilvl="1"><w:start w:val="1"/><w:numFmt w:val="upperLetter"/><w:lvlText w:val="%2."/></w:lvl></w:abstractNum>'
                 '<w:num w:numId="5"><w:abstractNumId w:val="0"/></w:num></w:numbering>')
    p = lambda level, text: (f'<w:p><w:pPr><w:numPr><w:ilvl w:val="{level}"/><w:numId w:val="5"/></w:numPr></w:pPr><w:r><w:t>{text}</w:t></w:r></w:p>')  # noqa: E731
    body = p(0, "She ___ here.") + p(1, "is") + p(1, "are") + p(0, "They ___ here.") + p(1, "is") + p(1, "are")
    r = word.parse(_with_xml(body, {"word/numbering.xml": numbering}), NORM, key_text="1A 2B")
    assert [(it.number, it.draft.options, it.draft.answers) for it in r.items] == [(1, ["is", "are"], ["is"]), (2, ["is", "are"], ["are"])]


def test_chu_da_xoa_khi_theo_doi_thay_doi_va_hinh():
    body = ('<w:p><w:r><w:t>Câu 1. She </w:t></w:r><w:del><w:r><w:delText>were</w:delText></w:r></w:del><w:ins><w:r><w:t>___ here.</w:t></w:r></w:ins></w:p>'
            '<w:p><w:r><w:t>*A. is</w:t></w:r></w:p><w:p><w:r><w:t>B. are</w:t><w:drawing/></w:r></w:p>')
    item = word.parse(_with_xml(body), NORM).items[0]
    assert item.draft.prompt == "She ___ here." and item.draft.answers == ["is"] and "Có hình" in item.problems[0]


def test_file_hong_hoac_doc_hai_bi_tu_choi():
    for bad in (b"", b"khong phai word", b"PK\x03\x04hong"):
        with pytest.raises(word.WordError, match="docx"):
            word.parse(bad, NORM)
    with pytest.raises(word.WordError, match="lưu lại dạng .docx"):
        word.parse(b"\xd0\xcf\x11\xe0" + b"0" * 100, NORM)
    with pytest.raises(word.WordError, match="lớn hơn"):
        word.parse(b"0" * (word.MAX_WORD_BYTES + 1), NORM)
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(_with_xml(""))) as src, zipfile.ZipFile(out, "w") as dst:
        for name in src.namelist():
            dst.writestr(name, src.read(name).replace(b"<w:document", b'<!DOCTYPE x [<!ENTITY a "b">]><w:document'))
    with pytest.raises(word.WordError, match="không được hỗ trợ"):
        word.parse(out.getvalue(), NORM)
    with pytest.raises(word.WordError, match="Không thấy câu hỏi"):
        read(["Chỉ có chữ thường."])
    with pytest.raises(word.WordError, match="tối đa 200"):
        read([f"Câu {i}. x{i}" for i in range(1, 202)])


# ---------- API ----------


@pytest.fixture
def admin(client, register_and_login, monkeypatch):
    patched = get_settings().model_copy(update={"exercise_admin_enabled": True, "exercise_admin_emails": ADMIN})
    monkeypatch.setattr("app.services.exercises.get_settings", lambda: patched)
    return register_and_login(ADMIN)


def _b64(content: bytes) -> str:
    return base64.b64encode(content).decode()


def test_xem_truoc_khong_luu_roi_luu_nhap(client, admin, register_and_login):
    url = "/api/v1/exams/admin"
    preview = client.post(f"{url}/word/preview", headers=admin, json={"file": _b64(word.template())})
    assert preview.status_code == 200, preview.text
    items = preview.json()["items"]
    assert len(items) == 3 and client.get(f"{url}/papers", headers=admin).json() == []
    questions = [{k: it[k] for k in ("question_type", "prompt", "options", "answers", "explanation", "topic")} for it in items]
    body = {"title": "Đề Word", "level_code": "A1", "questions": questions}
    saved = client.post(f"{url}/word/papers", headers=admin, json=body)
    assert saved.status_code == 201 and saved.json()["status"] == "draft" and saved.json()["question_count"] == 3
    bad = client.post(f"{url}/word/papers", headers=admin, json={**body, "questions": [questions[0], {**questions[1], "answers": []}, questions[0]]})
    assert bad.status_code == 422 and [e["row"] for e in bad.json()["error"]["details"]] == [2, 3]
    assert len(client.get(f"{url}/papers", headers=admin).json()) == 1

    assert client.post(f"{url}/word/preview", headers=admin, json={"file": _b64(b"hong")}).json()["error"]["code"] == "exam_file_invalid"
    assert client.post(f"{url}/word/preview", headers=admin, content=b"khong phai json").status_code == 422
    assert client.post(f"{url}/word/preview", headers=admin, content=b"0" * 15_000_000).status_code == 413
    assert client.get(f"{url}/word/template", headers=admin).content[:2] == b"PK"
    learner = register_and_login("word-learner@example.com")
    for call in (client.get(f"{url}/word/template", headers=learner), client.post(f"{url}/word/preview", headers=learner, json={"file": "eA=="}),
                 client.post(f"{url}/word/papers", headers=learner, json=body)):
        assert call.status_code == 404


# ---------- Các kiểu soạn từng bị đọc nhầm ----------

FOUR = ["is", "are", "am", "be"]


@pytest.mark.parametrize("options", [["A/ is   B/ are   C/ am   D/ be"], ["(A) is  (B) are  (C) am  (D) be"], ["a. is", "b. are", "c. am", "d. be"], ["a) is  b) are  c) am  d) be"]])
@pytest.mark.parametrize("start", ["Câu 1/ ", "Câu 1 - ", "1/ "])
def test_cach_viet_phuong_an_khac(options, start):
    item = read([f"{start}She ___ x.", *options], key_text="1A").items[0]
    assert (item.draft.prompt, item.draft.options, item.draft.answers, item.problems) == ("She ___ x.", FOUR, ["is"], [])


def test_dap_an_chu_cai_ma_khong_thay_phuong_an_thi_phai_bao():
    assert any("không nhận ra các phương án" in p for p in read(["Câu 1. She ___ x. is / are / am"], key_text="1A").items[0].problems)
    assert read(["Câu 1. She has ___ cat."], key_text="1. a").items[0].problems == []  # mạo từ "a" là đáp án thật


def test_hoi_thoai_a_b_khong_phai_phuong_an():
    item = read(["Câu 1. A: How are you?", "B: ___", "A. Fine.", "B. No.", "C. Yes.", "D. Bye."], key_text="1A").items[0]
    assert item.draft.prompt == "A: How are you?\nB: ___" and item.draft.options == ["Fine.", "No.", "Yes.", "Bye."] and item.problems == []


def test_dong_dap_an_chung_va_dap_an_in_dam():
    q = ["Câu 1. x ___", "A. is", "B. are", "Câu 2. y ___", "A. is", "B. are"]
    assert answers(read([*q, "Đáp án: 1-A, 2-B"])) == [["is"], ["are"]]
    item = read(["Câu 1. x ___", [("A. ", "b"), "is"], [("B. are", "b")], [("C. ", "b"), "am"]]).items[0]
    assert item.draft.answers == ["are"] and item.answer_source == "in đậm"
    assert read(["Câu 1. x ___", [("A. is", "b")], [("B. are", "b")]]).items[0].draft.answers == []


PARTS = ["PHẦN I", "1. She ___ x.", "A. is", "B. are", "2. He ___ x.", "A. is", "B. are", "PHẦN II", "1. They ___ x.", "A. is", "B. are", "2. We ___ x.", "A. is", "B. are"]


@pytest.mark.parametrize(("end", "tables", "pasted"), [
    (["HẾT", "PHẦN I", "1A 2B", "PHẦN II", "1B 2A"], [], ""),
    (["HẾT"], [[["1", "2"], ["A", "B"]], [["1", "2"], ["B", "A"]]], ""),
    ([], [], "1A 2B 1B 2A"),
    ([], [], "Phần I: 1A 2B\nPhần II: 1B 2A"),
])
def test_danh_so_lai_o_moi_phan_thi_ghep_theo_phan(end, tables, pasted):
    r = read([*PARTS, *end], tables, key_text=pasted)
    assert answers(r) == [["is"], ["are"], ["are"], ["is"]] and [it.number for it in r.items] == [1, 2, 3, 4]
    assert all(not it.problems for it in r.items) and "2 phần" in r.notes[0]


@pytest.mark.parametrize("pasted", ["1A 2B", "1A 2B 1B 2A 1A 2A", "1A 2B 1B 3A"])
def test_so_phan_khong_khop_thi_khong_doan(pasted):
    r = read(PARTS, key_text=pasted)
    assert answers(r) == [[], [], [], []] and "Số câu bị trùng: 1, 2" in r.notes[0]


def test_nhan_abcd_trong_cau_tim_loi_duoc_bo():
    item = read([["Câu 1. She ", ("go", "u"), " (A) to ", ("school", "u"), " (B) by ", ("bus", "u"), " (C) every ", ("day", "u"), " (D)."]], key_text="1A").items[0]
    assert item.draft.prompt == "She <u>go</u> to <u>school</u> by <u>bus</u> every <u>day</u>." and item.draft.answers == ["go"]


@pytest.mark.parametrize("length", [1, 12])
def test_dien_cho_trong_trong_doan_van_ghi_ro_cho_trong(length):
    passage = "My name is Lan and I live in a big city. " * length + "I (1) ___ a student. I (2) ___ to school."
    q = ["Read the passage and choose the best answer.", passage, "Câu 1.", "A. am", "B. is", "Câu 2.", "A. go", "B. goes"]
    r = read(q, key_text="1A 2A", copy_passages=True)
    assert [it.draft.prompt.split("\n\n")[-1] for it in r.items] == [f"Choose the best answer for blank ({n})." for n in (1, 2)]
    assert all(not it.problems and "I (2) ___ to school." in it.draft.prompt for it in r.items)
    q[2], q[5] = "Câu 7.", "Câu 8."
    assert all(any("chỗ trống nào" in p for p in it.problems) for it in read(q, key_text="7A 8A", copy_passages=True).items)


def test_dap_an_nam_giua_de_thi_bao_con_cau_phia_sau():
    r = read(["Câu 1. a ___", "A. is", "B. are", "ĐÁP ÁN", "1A", "PHẦN II", "Câu 3. b ___", "A. is", "B. are"])
    assert len(r.items) == 1 and any("vẫn còn các dòng phương án" in n for n in r.notes)
