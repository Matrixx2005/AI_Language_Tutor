"""Đề luyện: đọc Excel, quyền admin, vòng đời đề, làm bài, chấm, không lộ đáp án, chặn trẻ em, xóa/xuất tài khoản. 0 LLM."""
from __future__ import annotations

import io
import json
import zipfile

import pytest

from app.core.config import get_settings
from app.core.languages import get_language_config
from app.exams import workbook as wb
from app.exams.questions import is_correct

ADMIN = "exam-admin@example.com"
NORM = get_language_config("en").exercises.normalization
MCQ = ("trắc nghiệm", "She ___ a student.", "is", "are", "am", "be", "A", "She đi với is.", "to be")
FILL = ("điền từ", "They ___ ready.", "", "", "", "", "are|'re", "They đi với are.", "to be")
PAST = ("Trac nghiem", "He ___ home.", "went", "goed", "", "", "a", "", "Quá khứ đơn")


def xlsx(*rows) -> bytes:
    return wb.build_workbook(rows)


# ---------- Đọc Excel ----------


def test_file_mau_doc_lai_duoc():
    drafts, errors = wb.parse(wb.template(), NORM)
    assert errors == [] and [d.question_type for d in drafts] == ["mcq", "fill"]
    assert drafts[0].answers == ["is"] and drafts[1].answers == ["are", "'re"]


@pytest.mark.parametrize(("row", "message"), [
    (("nối cột", "x", "a1", "b1", "", "", "A", "", ""), "Dạng câu"),
    (("trắc nghiệm", "", "a1", "b1", "", "", "A", "", ""), "Thiếu câu hỏi"),
    (("trắc nghiệm", "x", "a1", "", "", "", "A", "", ""), "từ 2 đến 4"),
    (("trắc nghiệm", "x", "a1", "", "c1", "", "A", "", ""), "bỏ trống ở giữa"),
    (("trắc nghiệm", "x", "a1", "a1", "", "", "A", "", ""), "giống nhau"),
    (("trắc nghiệm", "x", "a1", "b1", "", "", "D", "", ""), "cột D đang trống"),
    (("trắc nghiệm", "x", "a1", "b1", "", "", "khác", "", ""), "một trong các lựa chọn"),
    (("trắc nghiệm", "x", "B", "A", "", "", "A", "", ""), "vừa là chữ cái"),
    (("trắc nghiệm", "x", "a1", "b1", "", "", "", "", ""), "Thiếu đáp án"),
    (("điền từ", "x", "a1", "b1", "", "", "are", "", ""), "để trống các cột"),
    (("điền từ", "x", "", "", "", "", "are|...", "", ""), "chỉ gồm dấu câu"),
])
def test_loi_tung_dong_co_so_dong(row, message):
    _, errors = wb.parse(xlsx(MCQ, row), NORM)
    assert errors and all(e["row"] == 3 for e in errors) and message in " ".join(e["message"] for e in errors)


def test_cau_trung_va_dong_trong():
    drafts, errors = wb.parse(xlsx(MCQ, ("",) * 9, MCQ), NORM)
    assert len(drafts) == 2 and errors == [{"row": 4, "message": "Trùng với câu ở dòng 2."}]


def _repack(change) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(xlsx(MCQ))) as src, zipfile.ZipFile(out, "w") as dst:
        for name in src.namelist():
            dst.writestr(name, change(name, src.read(name).decode("utf-8")))
    return out.getvalue()


def test_file_hong_hoac_doc_hai_bi_tu_choi():
    for bad in (b"", b"khong phai excel", b"PK\x03\x04hong"):
        with pytest.raises(wb.WorkbookError):
            wb.parse(bad, NORM)
    bomb = _repack(lambda n, t: t.replace("<worksheet", '<!DOCTYPE x [<!ENTITY a "b">]><worksheet') if "sheet1" in n else t)
    with pytest.raises(wb.WorkbookError, match="không được hỗ trợ"):
        wb.parse(bomb, NORM)
    with pytest.raises(wb.WorkbookError, match="thiếu cột: Đáp án"):
        wb.parse(_repack(lambda n, t: t.replace("Đáp án", "Cột lạ")), NORM)
    with pytest.raises(wb.WorkbookError, match="tối đa 200"):
        wb.parse(xlsx(*[("điền từ", f"Câu {i}", "", "", "", "", "x", "", "") for i in range(201)]), NORM)


def test_excel_luu_lai_bang_shared_strings_so_va_boolean():
    """Excel lưu lại file thường chuyển sang sharedStrings; ô số và TRUE/FALSE có kiểu riêng."""
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    words = [*wb.HEADERS, "trắc nghiệm", "1.1 + 1 = ?", "A"]
    strings = f"<sst {ns}>" + "".join(f"<si><r><t>{w}</t></r></si>" for w in words) + "</sst>"
    head = "".join(f'<c r="{chr(65 + i)}1" t="s"><v>{i}</v></c>' for i in range(9))
    row = ('<c r="A2" t="s"><v>9</v></c><c r="B2" t="s"><v>10</v></c><c r="C2"><v>2.1000000000000001</v></c>'
           '<c r="D2" t="b"><v>1</v></c><c r="G2" t="s"><v>11</v></c>')
    sheet = f'<worksheet {ns}><sheetData><row r="1">{head}</row><row r="2">{row}</row></sheetData></worksheet>'
    out = io.BytesIO(_repack(lambda n, t: sheet if n.endswith("sheet1.xml") else t))
    with zipfile.ZipFile(out, "a") as zf:
        zf.writestr("xl/sharedStrings.xml", strings)
    drafts, errors = wb.parse(out.getvalue(), NORM)
    assert errors == [] and drafts[0].options == ["2.1", "TRUE"] and drafts[0].answers == ["2.1"]


def test_cham_dien_tu_bo_qua_hoa_thuong_va_dau_cuoi():
    assert is_correct("fill", ["don't go"], "  Don’t  go. ", NORM)
    assert not is_correct("fill", ["are"], "is", NORM) and not is_correct("fill", ["are"], "...", NORM)
    assert is_correct("mcq", ["is"], "is", NORM) and not is_correct("mcq", ["is"], "Is", NORM)


# ---------- API ----------


@pytest.fixture
def admin(client, register_and_login, monkeypatch):
    patched = get_settings().model_copy(update={"exercise_admin_enabled": True, "exercise_admin_emails": ADMIN})
    monkeypatch.setattr("app.services.exercises.get_settings", lambda: patched)
    return register_and_login(ADMIN)


def upload(client, headers, content=None, **params):
    return client.post("/api/v1/exams/admin/papers", headers=headers, content=content or xlsx(MCQ, FILL, PAST),
                       params={"title": "Đề số 1", "level_code": "A2", **params})


def status(client, headers, paper_id, action):
    return client.post(f"/api/v1/exams/admin/papers/{paper_id}/status", headers=headers, json={"action": action})


def published(client, headers, **params) -> dict:
    paper = upload(client, headers, **params).json()
    assert status(client, headers, paper["paper_id"], "approve").status_code == 200
    return status(client, headers, paper["paper_id"], "publish").json()


def start(client, headers, paper_id):
    return client.post(f"/api/v1/exams/papers/{paper_id}/attempts", headers=headers)


def test_nguoi_thuong_khong_vao_duoc_trang_admin(client, admin, register_and_login):
    paper_id = upload(client, admin).json()["paper_id"]
    other = register_and_login("exam-normal@example.com")
    base = "/api/v1/exams/admin"
    qid = "00000000-0000-0000-0000-000000000000"
    calls = [("GET", "/template", {}), ("GET", "/papers", {}), ("POST", "/papers?title=x&level_code=A1", {"content": xlsx(MCQ)}),
             ("GET", f"/papers/{paper_id}", {}), ("PATCH", f"/papers/{paper_id}", {"json": {"title": "x"}}), ("DELETE", f"/papers/{paper_id}", {}),
             ("POST", f"/papers/{paper_id}/status", {"json": {"action": "approve"}}), ("POST", f"/papers/{paper_id}/versions", {}),
             ("POST", f"/papers/{paper_id}/try", {"json": {"answers": {}}}),
             ("POST", f"/papers/{paper_id}/questions", {"json": {"question_type": "fill", "prompt": "x", "answers": ["y"]}}),
             ("PATCH", f"/papers/{paper_id}/questions/{qid}", {"json": {"question_type": "fill", "prompt": "x", "answers": ["y"]}}),
             ("DELETE", f"/papers/{paper_id}/questions/{qid}", {})]
    for method, path, kwargs in calls:
        assert client.request(method, base + path, headers=other, **kwargs).status_code == 404, path
        client.cookies.clear()  # đăng nhập cũng đặt cookie phiên
        assert client.request(method, base + path, **kwargs).status_code == 401, path


def test_tai_len_co_loi_thi_khong_luu_gi(client, admin):
    r = upload(client, admin, xlsx(MCQ, ("điền từ", "x", "", "", "", "", "", "", "")))
    error = r.json()["error"]
    assert r.status_code == 422 and error["code"] == "exam_rows_invalid" and error["details"] == [{"row": 3, "message": "Thiếu đáp án."}]
    assert upload(client, admin, level_code="C2").json()["error"]["code"] == "exam_level_invalid"
    assert upload(client, admin, title="   ").json()["error"]["code"] == "exam_title_missing"
    assert upload(client, admin, b"x" * (wb.MAX_FILE_BYTES + 1)).status_code == 413
    assert client.get("/api/v1/exams/admin/papers", headers=admin).json() == []


def test_file_mau_tai_qua_api(client, admin):
    r = client.get("/api/v1/exams/admin/template", headers=admin)
    assert r.status_code == 200 and wb.parse(r.content, NORM)[1] == []


def test_vong_doi_de_va_chi_de_xuat_ban_moi_hien(client, admin, register_and_login):
    learner = register_and_login("exam-life@example.com")
    titles = lambda: [p["title"] for p in client.get("/api/v1/exams/papers", headers=learner).json()]  # noqa: E731
    pid = upload(client, admin).json()["paper_id"]
    assert status(client, admin, pid, "publish").status_code == 409  # chưa duyệt thì không xuất bản được
    assert titles() == [] and start(client, learner, pid).status_code == 404
    approved = status(client, admin, pid, "approve").json()
    assert approved["status"] == "approved" and approved["reviewer"] == ADMIN
    assert titles() == [] and start(client, learner, pid).status_code == 404
    status(client, admin, pid, "publish")
    assert titles() == ["Đề số 1"]
    status(client, admin, pid, "hide")
    assert titles() == [] and start(client, learner, pid).status_code == 404
    assert status(client, admin, pid, "publish").json()["status"] == "published"


def test_sua_cau_phai_duyet_lai(client, admin):
    paper = upload(client, admin).json()
    pid, q = paper["paper_id"], paper["questions"][0]
    status(client, admin, pid, "approve")
    url = f"/api/v1/exams/admin/papers/{pid}/questions"
    body = {"question_type": "mcq", "prompt": "It ___ cold.", "options": ["is", "are"], "answers": ["is"]}
    edited = client.patch(f"{url}/{q['question_id']}", headers=admin, json=body).json()
    assert edited["status"] == "draft" and edited["reviewer"] is None and edited["questions"][0]["prompt"] == "It ___ cold."
    bad = client.patch(f"{url}/{q['question_id']}", headers=admin, json=body | {"answers": ["am"]})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "exam_question_invalid"
    assert "Trùng với câu 1" in client.post(url, headers=admin, json=body).json()["error"]["message"]
    added = client.post(url, headers=admin, json=body | {"prompt": "Câu mới"}).json()
    assert [x["position"] for x in added["questions"]] == [1, 2, 3, 4]
    assert client.delete(f"{url}/{added['questions'][1]['question_id']}", headers=admin).status_code == 204
    after = client.get(f"/api/v1/exams/admin/papers/{pid}", headers=admin).json()["questions"]
    assert [x["position"] for x in after] == [1, 2, 3] and after[-1]["prompt"] == "Câu mới"
    info = client.patch(f"/api/v1/exams/admin/papers/{pid}", headers=admin, json={"level_code": "B1"}).json()
    assert info["level_code"] == "B1" and info["title"] == "Đề số 1"
    assert client.delete(f"/api/v1/exams/admin/papers/{pid}", headers=admin).status_code == 204
    assert client.get("/api/v1/exams/admin/papers", headers=admin).json() == []


def test_lam_thu_khong_luu_luot_lam(client, admin):
    paper = upload(client, admin).json()
    q1, q2, _ = paper["questions"]
    r = client.post(f"/api/v1/exams/admin/papers/{paper['paper_id']}/try", headers=admin,
                    json={"answers": {q1["question_id"]: "is", q2["question_id"]: "ARE."}})
    assert r.json()["score"] == 2 and r.json()["max_score"] == 3
    assert client.get("/api/v1/exams/admin/papers", headers=admin).json()[0]["attempt_count"] == 0


def test_lam_bai_luu_nhap_nop_va_khong_lo_dap_an(client, admin, register_and_login):
    learner = register_and_login("exam-take@example.com")
    pid = published(client, admin)["paper_id"]
    r = start(client, learner, pid)
    attempt = r.json()
    assert r.status_code == 201 and attempt["result"] is None
    assert all(set(q) == {"question_id", "position", "question_type", "prompt", "options"} for q in attempt["questions"])
    assert "đi với" not in r.text and "'re" not in r.text
    q1, q2, _ = [q["question_id"] for q in attempt["questions"]]
    url = f"/api/v1/exams/attempts/{attempt['attempt_id']}"
    assert client.patch(f"{url}/answers", headers=learner, json={"answers": {q1: "are", q2: "x"}}).status_code == 204
    again = start(client, learner, pid)  # vào lại: làm tiếp đúng lượt, còn nguyên câu trả lời
    assert again.status_code == 200 and again.json()["attempt_id"] == attempt["attempt_id"] and again.json()["answers"] == {q1: "are", q2: "x"}
    assert client.patch(f"{url}/answers", headers=learner, json={"answers": {q1: "không có"}}).status_code == 422
    assert client.patch(f"{url}/answers", headers=learner, json={"answers": {pid: "is"}}).status_code == 422

    done = client.post(f"{url}/submit", headers=learner, json={"answers": {q1: "is", q2: "They"}}).json()  # bỏ trống câu 3
    assert done["status"] == "completed" and done["questions"] is None
    res = done["result"]
    assert (res["score"], res["max_score"]) == (1, 3) and [i["is_correct"] for i in res["review"]] == [True, False, False]
    assert res["review"][2]["answer"] is None and res["review"][1]["correct_answers"] == ["are", "'re"]
    assert [(t["topic"], t["correct"], t["total"]) for t in res["review_topics"]] == [("Quá khứ đơn", 0, 1), ("to be", 1, 2)]
    assert client.post(f"{url}/submit", headers=learner, json={"answers": {}}).json()["error"]["code"] == "exam_already_submitted"

    retry = start(client, learner, pid)
    assert retry.status_code == 201 and retry.json()["answers"] == {}
    (card,) = client.get("/api/v1/exams/papers", headers=learner).json()
    assert card["best_score"] == 1 and card["times_done"] == 1 and card["in_progress_attempt_id"] == retry.json()["attempt_id"]
    assert [h["score"] for h in client.get("/api/v1/exams/attempts", headers=learner).json()] == [1]


def test_nguoi_khac_khong_xem_duoc_bai_lam(client, admin, register_and_login):
    owner, other = register_and_login("exam-owner@example.com"), register_and_login("exam-other@example.com")
    attempt_id = start(client, owner, published(client, admin)["paper_id"]).json()["attempt_id"]
    url = f"/api/v1/exams/attempts/{attempt_id}"
    assert client.get(url, headers=other).status_code == 404
    assert client.patch(f"{url}/answers", headers=other, json={"answers": {}}).status_code == 404
    assert client.post(f"{url}/submit", headers=other, json={"answers": {}}).status_code == 404


def test_tre_em_bi_chan_o_may_chu(client, admin, register_and_login):
    kid = register_and_login("exam-kid@example.com", age_group="child")
    pid = published(client, admin)["paper_id"]
    for r in (client.get("/api/v1/exams/papers", headers=kid), start(client, kid, pid), client.get("/api/v1/exams/attempts", headers=kid)):
        assert r.status_code == 403 and r.json()["error"]["code"] == "exam_not_for_child"


def test_de_da_co_nguoi_lam_chi_sua_bang_ban_moi(client, admin, register_and_login):
    learner = register_and_login("exam-version@example.com")
    old = published(client, admin)
    attempt = start(client, learner, old["paper_id"]).json()
    status(client, admin, old["paper_id"], "hide")
    base = f"/api/v1/exams/admin/papers/{old['paper_id']}"
    for r in (client.patch(base, headers=admin, json={"title": "Khác"}), client.delete(base, headers=admin),
              client.delete(f"{base}/questions/{old['questions'][0]['question_id']}", headers=admin)):
        assert r.status_code == 409 and r.json()["error"]["code"] == "exam_has_attempts"
    status(client, admin, old["paper_id"], "publish")

    new = client.post(f"{base}/versions", headers=admin).json()
    assert new["version"] == 2 and new["status"] == "draft" and [q["prompt"] for q in new["questions"]] == [q["prompt"] for q in old["questions"]]
    status(client, admin, new["paper_id"], "approve")
    status(client, admin, new["paper_id"], "publish")
    assert client.get(base, headers=admin).json()["status"] == "hidden"  # bản cũ tự ẩn
    assert [p["paper_id"] for p in client.get("/api/v1/exams/papers", headers=learner).json()] == [new["paper_id"]]
    # Người đang làm dở bản cũ vẫn nộp được.
    done = client.post(f"/api/v1/exams/attempts/{attempt['attempt_id']}/submit", headers=learner, json={"answers": {}})
    assert done.status_code == 200 and done.json()["can_retry"] is False


def test_xuat_va_xoa_tai_khoan_gom_ca_bai_lam_de(client, admin, register_and_login):
    learner = register_and_login("exam-export@example.com")
    pid = published(client, admin)["paper_id"]
    start(client, learner, pid)
    (row,) = client.get("/api/v1/account/export", headers=learner).json()["exam_attempts"]
    assert row["paper_title"] == "Đề số 1" and row["status"] == "in_progress" and "correct_answers" not in json.dumps(row)
    assert client.post("/api/v1/account/delete", headers=learner, json={"password": "mat-khau-an-toan"}).status_code == 204
    assert client.get("/api/v1/exams/admin/papers", headers=admin).json()[0]["attempt_count"] == 0  # đề còn, bài làm đã xóa


def test_gioi_han_tan_suat(client, register_and_login, limited):
    learner = register_and_login("exam-limit@example.com")
    limited()
    codes = [client.get("/api/v1/exams/papers", headers=learner).status_code for _ in range(121)]
    assert codes[:120] == [200] * 120 and codes[120] == 429
