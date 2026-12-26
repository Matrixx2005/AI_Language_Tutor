"""Streamlit test console (Tuần 5A): hàm thuần + AppTest (không mạng, không backend, không key)."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
APP_DIR = ROOT / "streamlit_app"
sys.path.insert(0, str(APP_DIR))

import lab  # noqa: E402
import logic  # noqa: E402


def test_error_messages_retry_after_and_wait_format():
    assert logic.message_for_code("chat_rate_limited", "x") == "Bạn đang gửi tin hơi nhanh."
    assert logic.message_for_code("la", "Thông điệp máy chủ") == "Thông điệp máy chủ"
    assert logic.message_for_code(None) == "Yêu cầu chưa thành công. Vui lòng thử lại."
    assert logic.parse_retry_after("60") == 60 and logic.parse_retry_after("-5") is None
    assert logic.parse_retry_after(None) is None and logic.parse_retry_after("1.5") is None
    assert [logic.format_wait(s) for s in (0, 12, 125, 900, 3780, 7199)] == [
        "0 giây", "12 giây", "2 phút 5 giây", "15 phút", "1 giờ 3 phút", "2 giờ"]
    assert logic.seconds_left(None, 100) == 0 and logic.seconds_left(105.2, 100) == 6


def test_access_code_gate_is_constant_time_and_off_when_unset():
    env = {"STREAMLIT_ACCESS_CODE": "ma-bi-mat-123"}
    assert logic.access_code_required(env) and not logic.access_code_required({})
    assert logic.check_access_code("ma-bi-mat-123", env) and logic.check_access_code(" ma-bi-mat-123 ", env)
    assert not logic.check_access_code("sai", env) and not logic.check_access_code("", env)
    assert logic.check_access_code("bat-ky", {})  # không đặt mã → không chặn
    assert "compare_digest" in (APP_DIR / "logic.py").read_text(encoding="utf-8")


def test_public_mode_blocks_chat_unless_backend_is_fake():
    assert logic.public_mode({"STREAMLIT_PUBLIC_MODE": "true"}) and not logic.public_mode({})
    assert logic.chat_allowed(True, "fake")[0] is True
    assert logic.chat_allowed(True, "gemini")[0] is False and "gemini" in logic.chat_allowed(True, "gemini")[1]
    assert logic.chat_allowed(True, None)[0] is False
    assert logic.chat_allowed(False, "gemini")[0] is True


def test_dev_only_never_returns_test_split():
    queries = [{"query_id": "a", "split": "dev"}, {"query_id": "b", "split": "test"}, {"query_id": "c"}, {"query_id": "d", "split": "DEV"}]
    assert [q["query_id"] for q in logic.dev_only(queries)] == ["a"]
    samples = lab.dev_queries()
    assert samples and all(q["split"] == "dev" for q in samples)
    for name in ("rag_queries_v1.json", "rag_queries_v2.json"):
        path = ROOT / "data" / "evaluation" / name
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            test_ids = {q["query_id"] for q in (data["queries"] if isinstance(data, dict) else data) if q["split"] == "test"}
            assert test_ids and not test_ids & {q["query_id"] for q in samples}


def test_plain_markdown_escapes_html_and_markdown():
    out = logic.plain_markdown("<script>alert(1)</script> **đậm** # tiêu đề [1](http://x)\ndòng 2")
    assert "<script>" not in out and "\\<script\\>" in out
    assert "\\*\\*đậm\\*\\*" in out and "\\# tiêu đề" in out and "\\[1\\]\\(http://x\\)" in out
    assert "  \ndòng 2" in out


def test_console_source_never_enables_html_or_contains_secrets():
    sources = {p: p.read_text(encoding="utf-8") for p in APP_DIR.rglob("*.py")}
    assert len(sources) >= 11
    for path, text in sources.items():
        assert not re.search(r"unsafe_allow_html\s*=", text), path
        assert not re.search(r"AIza[0-9A-Za-z_-]{20,}", text), path
        assert "STREAMLIT_ACCESS_CODE\"," not in text.replace(" ", "") or path.name == "logic.py"
    # Chat và nguồn hiển thị qua plain() (escape), không st.markdown trực tiếp nội dung LLM.
    chat = sources[APP_DIR / "views" / "2_chat.py"]
    assert "plain(m[\"content\"])" in chat and "plain(s[\"text\"])" in chat


def test_parse_review_status_reads_corpus_table():
    status = logic.parse_review_status((ROOT / "docs" / "tuan-04" / "CORPUS_REVIEW.md").read_text(encoding="utf-8"))
    assert len(status) == 33 and status["gram-en-b1-zero-conditional-033"].startswith("Đã duyệt")


# ---------- AppTest (chạy app thật trong tiến trình, không trình duyệt) ----------

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest


def test_access_gate_blocks_every_page_until_correct_code(monkeypatch):
    monkeypatch.setenv("STREAMLIT_ACCESS_CODE", "mo-cua-42")
    at = AppTest.from_file(str(APP_DIR / "app.py"), default_timeout=30).run()
    assert not at.exception
    assert at.title[0].value == "AI Language Tutor — Console" and at.text_input[0].label == "Mã truy cập"
    assert not [t for t in at.title if t.value == "Tài khoản"]  # trang mặc định chưa chạy
    at.text_input[0].input("sai")
    at.button[0].click().run()
    assert any("không đúng" in e.value for e in at.error) and "access_ok" not in at.session_state
    at.text_input[0].input("mo-cua-42")
    at.button[0].click().run()
    assert not at.exception
    assert at.session_state["access_ok"] is True
    assert any(t.value == "Tài khoản" for t in at.title)  # đã vào trang mặc định


def test_app_does_not_crash_when_backend_is_down(monkeypatch):
    monkeypatch.delenv("STREAMLIT_ACCESS_CODE", raising=False)
    monkeypatch.setenv("STREAMLIT_API_BASE_URL", "http://127.0.0.1:9/api/v1")  # cổng chết
    at = AppTest.from_file(str(APP_DIR / "app.py"), default_timeout=30).run()
    assert not at.exception and at.title[0].value == "Tài khoản"
    at.switch_page("views/7_he_thong.py").run()
    assert not at.exception
    assert any("Không kết nối được backend" in e.value for e in at.error)


def test_exercise_types_in_public_mode_and_admin_page_gate():
    assert logic.exercise_types_allowed(True, "gemini") == ("mcq", "cloze", "reorder")  # không tốn lượt LLM
    assert logic.exercise_types_allowed(True, None) == ("mcq", "cloze", "reorder")
    assert len(logic.exercise_types_allowed(True, "fake")) == 5 and len(logic.exercise_types_allowed(False, "gemini")) == 5
    assert logic.admin_page_enabled({}) is False and logic.admin_page_enabled({"STREAMLIT_ACCESS_CODE": "x"}) is True


def test_new_exercise_pages_do_not_crash_when_backend_down(monkeypatch):
    monkeypatch.delenv("STREAMLIT_ACCESS_CODE", raising=False)
    monkeypatch.setenv("STREAMLIT_API_BASE_URL", "http://127.0.0.1:9/api/v1")
    at = AppTest.from_file(str(APP_DIR / "app.py"), default_timeout=30).run()
    at.session_state["token"] = "khong-hop-le"
    for page in ("views/8_bai_tap.py", "views/9_loi_cua_toi.py", "views/10_duyet_bai_tap.py", "views/11_chat_luong_bai_tap.py"):
        at.switch_page(page).run()
        assert not at.exception, page
    at.switch_page("views/10_duyet_bai_tap.py").run()
    assert any("STREAMLIT_ACCESS_CODE" in i.value for i in at.info)  # trang duyệt bị ẩn khi chưa có mã


def test_review_page_renders_queue_without_duplicate_widget_keys(monkeypatch):
    """Hồi quy: ô sửa JSON và nút 'Sửa và duyệt' từng trùng key 'edit_<id>' → StreamlitDuplicateElementKey."""
    import api

    queue = [{"exercise_id": f"00000000-0000-0000-0000-00000000000{i}", "exercise_type": "mcq", "level_code": "A1",
              "document_id": "gram-en-a1-be-001", "validation_status": "validated", "prompt_payload": {"question": "q"},
              "answer_key": {"answer": "a"}, "explanation": "e", "reject_reasons": [], "generation_meta": {},
              "review_status": "unreviewed", "reviewer": None, "reviewed_at": None} for i in (1, 2)]
    monkeypatch.setattr(api.ApiClient, "admin_queue", lambda self, status=None: queue)
    monkeypatch.setenv("STREAMLIT_ACCESS_CODE", "ma")
    monkeypatch.delenv("STREAMLIT_PUBLIC_MODE", raising=False)
    at = AppTest.from_file(str(APP_DIR / "app.py"), default_timeout=30).run()
    at.text_input[0].input("ma")
    at.button[0].click().run()
    at.session_state["token"] = "t"
    at.switch_page("views/10_duyet_bai_tap.py").run()
    assert not at.exception
    assert len(at.expander) == 2 and len([b for b in at.button if b.label in ("Duyệt", "Từ chối", "Sửa và duyệt")]) == 6
    assert not [t for t in at.text_input if "Người duyệt" in t.label]  # người duyệt lấy từ tài khoản


# ---------- Tuần 6A: Dashboard + Ôn tập hôm nay ----------

DASH = {"streak_days": 3, "daily_goal": 10, "done_today": 4, "goal_progress": 0.4,
        "activity_14d": [{"date": f"2026-11-{d:02d}", "attempts": d % 3, "correct": d % 2} for d in range(17, 31)],
        "accuracy_by_topic": {"gram-en-a1-be-001": 0.5}, "accuracy_by_type": {"mcq": 0.5}, "first_attempts": 4, "total_attempts": 5,
        "stars": 2, "mastery": [{"document_id": "gram-en-a1-be-001", "title": "To be", "level": "A1", "mastery": 0.42}],
        "top_errors": [{"error_type": "tense_form", "name_vi": "Thì", "count": 2}],
        "review": {"due_today": 1, "due_tomorrow": 0, "active": 2, "completed": 0, "daily_cap": 15, "due_by_topic": {}},
        "level_suggestion": None,
        "recent_attempts": [{"attempt_id": "a", "exercise_type": "mcq", "document_id": "d", "grading_status": "graded",
                             "is_correct": True, "created_at": "2026-11-30T08:00:00Z"}]}
DUE = [{"exercise_id": "00000000-0000-0000-0000-000000000001", "language_code": "en", "level_code": "A1", "exercise_type": "mcq",
        "document_id": "gram-en-a1-be-001", "topic": "to be", "prompt": {"question": "I ___ a student.", "options": ["am", "is"]},
        "review_status": "unreviewed", "reason": {"code": "review_due", "message": "Đến hạn ôn"}},
       {"exercise_id": "00000000-0000-0000-0000-000000000002", "language_code": "en", "level_code": "A1", "exercise_type": "translate_vi_en",
        "document_id": "gram-en-a1-be-001", "topic": "to be", "prompt": {"source_vi": "Tôi là sinh viên."},
        "review_status": "unreviewed", "reason": {"code": "review_due", "message": "Đến hạn ôn"}}]


def _logged_in_app(monkeypatch):
    monkeypatch.delenv("STREAMLIT_ACCESS_CODE", raising=False)
    at = AppTest.from_file(str(APP_DIR / "app.py"), default_timeout=30).run()
    at.session_state["token"] = "t"
    return at


def test_dashboard_page_renders_metrics(monkeypatch):
    import api

    monkeypatch.setattr(api.ApiClient, "dashboard", lambda self: DASH)
    at = _logged_in_app(monkeypatch)
    at.switch_page("views/12_dashboard.py").run()
    assert not at.exception
    labels = {m.label: m.value for m in at.metric}
    assert labels["Chuỗi ngày học"] == "3 ngày" and labels["Hôm nay"] == "4/10 bài" and labels["Đến hạn ôn hôm nay"] == "1"


def test_review_page_public_gemini_hides_llm_types_and_submits(monkeypatch):
    import api

    sent = []
    monkeypatch.setenv("STREAMLIT_PUBLIC_MODE", "true")
    monkeypatch.setattr(api.ApiClient, "review_summary", lambda self: DASH["review"])
    monkeypatch.setattr(api.ApiClient, "review_due", lambda self: [] if sent else DUE)
    monkeypatch.setattr(api.ApiClient, "system_status", lambda self: {"llm_provider": "gemini"})
    monkeypatch.setattr(api.ApiClient, "submit_exercise", lambda self, ex_id, text: sent.append((ex_id, text)) or
                        {"grading_status": "graded", "is_correct": True, "solution": {"correct_answers": ["am"]}})
    at = _logged_in_app(monkeypatch)
    at.switch_page("views/13_on_tap.py").run()
    assert not at.exception
    assert at.subheader[0].value.startswith("Trắc nghiệm") and any("Đến hạn ôn" in c.value for c in at.caption)
    assert not at.text_input  # bài dịch (cần LLM) bị ẩn ở chế độ công khai + gemini
    at.radio[0].set_value("am").run()
    next(b for b in at.button if b.label == "Nộp").click().run()
    assert not at.exception and sent == [(DUE[0]["exercise_id"], "am")]
    assert any("Đúng" in s.value for s in at.success)
    next(b for b in at.button if b.label == "Bài tiếp theo").click().run()
    assert any("Hết bài" in s.value for s in at.success)


def test_new_week6_pages_do_not_crash_when_backend_down(monkeypatch):
    monkeypatch.setenv("STREAMLIT_API_BASE_URL", "http://127.0.0.1:9/api/v1")
    at = _logged_in_app(monkeypatch)
    for page in ("views/12_dashboard.py", "views/13_on_tap.py"):
        at.switch_page(page).run()
        assert not at.exception, page


def test_web_url_only_accepts_safe_links():
    """Nút "Mở web học đầy đủ": chỉ https:// hoặc http:// trên máy; không có / giá trị lạ → không hiện nút."""
    ok = "https://scope-excellent-parameter-duncan.trycloudflare.com/"
    assert logic.web_url({"STREAMLIT_WEB_URL": ok}) == ok.rstrip("/")
    assert logic.web_url({"STREAMLIT_WEB_URL": "http://127.0.0.1:5173"}) == "http://127.0.0.1:5173"
    for bad in ("", "   ", "javascript:alert(1)", "http://example.com", "example.com", "https://a.com/\"><script>", "ftp://x.y"):
        assert logic.web_url({"STREAMLIT_WEB_URL": bad}) is None, bad
    assert logic.web_url({}) is None



def test_pages_folder_is_not_auto_discovered():
    """Thư mục pages/ làm Streamlit tự tạo menu + đường dẫn (/tai_khoan…) chạy thẳng trang, vượt cổng mã truy cập.
    Các trang phải nằm ngoài pages/ và chỉ mở qua st.navigation đặt SAU access_gate()."""
    assert not (APP_DIR / "pages").exists()
    src = (APP_DIR / "app.py").read_text(encoding="utf-8")
    assert src.index("\naccess_gate()") < src.index("st.navigation(")
    assert all(p.startswith("views/") for p in __import__("re").findall(r'st\.Page\("([^"]+)"', src))


# ---------- Đề luyện (admin) ----------


def _exam_paper(status: str, attempts: int = 0) -> dict:
    return {"paper_id": "p1", "version": 1, "level_code": "A2", "title": "Đề <b>số</b> 1", "source": "", "duration_minutes": None, "status": status,
            "created_by": "a", "reviewer": None, "reviewed_at": None, "published_at": None, "created_at": "2026-12-15T00:00:00Z",
            "question_count": 2, "attempt_count": attempts, "questions": [
                {"question_id": "q1", "position": 1, "question_type": "mcq", "prompt": "She ___ <i>here</i>.", "options": ["is", "are"],
                 "answers": ["is"], "explanation": "vì", "topic": "to be"},
                {"question_id": "q2", "position": 2, "question_type": "fill", "prompt": "They ___.", "options": [], "answers": ["are", "'re"],
                 "explanation": "", "topic": ""}]}


def _exam_page(monkeypatch, paper: dict | None):
    import api

    monkeypatch.setattr(api.ApiClient, "exam_template", lambda self: b"x")
    monkeypatch.setattr(api.ApiClient, "exam_word_template", lambda self: b"x")
    monkeypatch.setattr(api.ApiClient, "exam_admin_list", lambda self: [paper] if paper else [])
    monkeypatch.setattr(api.ApiClient, "exam_admin_get", lambda self, paper_id: paper)
    monkeypatch.setenv("STREAMLIT_ACCESS_CODE", "ma")
    monkeypatch.delenv("STREAMLIT_PUBLIC_MODE", raising=False)
    at = AppTest.from_file(str(APP_DIR / "app.py"), default_timeout=30).run()
    at.text_input[0].input("ma")
    at.button[0].click().run()
    at.session_state["token"] = "t"
    at.switch_page("views/14_de_luyen.py").run()
    assert not at.exception
    return at


def _labels(at) -> set[str]:
    return {b.label for b in at.button}


def test_exam_page_hidden_without_access_code(monkeypatch):
    at = _logged_in_app(monkeypatch)
    at.switch_page("views/14_de_luyen.py").run()
    assert not at.exception and any("quan_ly_de.bat" in i.value for i in at.info) and not at.button


def test_exam_page_shows_only_steps_allowed_by_status(monkeypatch):
    assert "Tải lên và kiểm tra" in _labels(_exam_page(monkeypatch, None))
    draft = _labels(_exam_page(monkeypatch, _exam_paper("draft")))
    assert {"Duyệt đề", "Xóa đề này", "Lưu câu này", "Chấm thử"} <= draft and "Xuất bản" not in draft
    assert "Xuất bản" in _labels(_exam_page(monkeypatch, _exam_paper("approved")))
    live = _labels(_exam_page(monkeypatch, _exam_paper("published")))
    assert "Ẩn đề" in live and not {"Xóa đề này", "Lưu câu này"} & live
    used = _labels(_exam_page(monkeypatch, _exam_paper("hidden", attempts=3)))
    assert {"Xuất bản lại", "Tạo bản mới để sửa"} <= used and not {"Xóa đề này", "Lưu câu này"} & used


def test_exam_page_sends_edit_and_status(monkeypatch):
    import api

    calls = []
    monkeypatch.setattr(api.ApiClient, "exam_status", lambda self, pid, action: calls.append((pid, action)))
    monkeypatch.setattr(api.ApiClient, "exam_save_question", lambda self, pid, qid, body: calls.append((pid, qid, body)))
    at = _exam_page(monkeypatch, _exam_paper("draft"))
    next(b for b in at.button if b.label == "Lưu câu này").click().run()
    assert not at.exception and calls[0] == ("p1", "q1", {"question_type": "mcq", "prompt": "She ___ <i>here</i>.", "options": ["is", "are"],
                                                          "answers": ["is"], "explanation": "vì", "topic": "to be"})
    next(b for b in at.button if b.label == "Duyệt đề").click().run()
    assert not at.exception and calls[1] == ("p1", "approve") and any("Đã duyệt" in s.value for s in at.success)


WORD_ITEMS = [
    {"number": 1, "question_type": "mcq", "prompt": "She ___ here.", "options": ["is", "are"], "answers": ["is"], "explanation": "", "topic": "to be",
     "answer_source": "gạch chân", "problems": []},
    {"number": 2, "question_type": "fill", "prompt": "They ___.", "options": [], "answers": ["are", "'re"], "explanation": "", "topic": "",
     "answer_source": "phần đáp án", "problems": []},
    {"number": 4, "question_type": "mcq", "prompt": "He ___ <b>.", "options": ["is", "are"], "answers": [], "explanation": "", "topic": "",
     "answer_source": "", "problems": ["Thiếu đáp án."]}]


def test_word_rows_turn_into_questions():
    rows = logic.word_rows(WORD_ITEMS)
    assert [(r["Lưu"], r["Đáp án"]) for r in rows] == [(True, "A"), (True, "are | 're"), (False, "")]
    questions, numbers = logic.word_questions(rows)
    assert numbers == [1, 2] and [q["answers"] for q in questions] == [["is"], ["are", "'re"]] and questions[1]["question_type"] == "fill"
    rows[2] |= {"Lưu": True, "Đáp án": "b", "C": None}  # admin sửa trong bảng; ô bị xoá trắng trả về None
    questions, numbers = logic.word_questions(rows)
    assert numbers == [1, 2, 4] and questions[2]["answers"] == ["are"] and questions[2]["options"] == ["is", "are"]
    assert logic.word_save_errors([{"row": 3, "message": "Thiếu đáp án."}, {"row": 9, "message": "x"}], numbers) == [{"Câu": "4", "Cần sửa": "Thiếu đáp án."}]


def test_exam_page_word_preview_saves_only_ticked_questions(monkeypatch):
    import api

    sent = []
    at = _exam_page(monkeypatch, None)
    monkeypatch.setattr(api.ApiClient, "exam_word_save", lambda self, body: sent.append(body) or {"paper_id": "p9", "title": body["title"], "question_count": 2})
    at.session_state["exam_word"] = {"items": WORD_ITEMS, "notes": ["Không thấy câu: 3."], "name": "de.docx", "turn": 1}
    at.run()
    assert not at.exception and any("1 câu cần xem lại" in w.value for w in at.warning) and any("Không thấy câu: 3" in i.value for i in at.info)
    next(b for b in at.button if b.label == "Lưu nháp 2 câu").click().run()
    assert not sent and any("Hãy nhập tên đề" in e.value for e in at.error)
    at.text_input(key="word_title").input("Đề Word")
    next(b for b in at.button if b.label == "Lưu nháp 2 câu").click().run()
    assert not at.exception and sent[0]["title"] == "Đề Word" and [q["prompt"] for q in sent[0]["questions"]] == ["She ___ here.", "They ___."]
    assert "exam_word" not in at.session_state and any("Đã lưu nháp" in s.value for s in at.success)


def test_exam_row_errors_table():
    assert logic.exam_row_errors([{"row": 3, "message": "Thiếu đáp án."}, {"field": "x"}]) == [{"Dòng trong Excel": "3", "Cần sửa": "Thiếu đáp án."}]
    assert logic.exam_row_errors(None) == []


def test_chu_gach_chan_trong_de():
    assert logic.exam_text("n<u>a</u>me <b>x</b>") == "na\u0332me <b>x</b>"
