"""Giao diện tiếng Anh: câu trả lời API không còn lẫn tiếng Việt; giao diện tiếng Việt giữ nguyên."""
import ast
import json
import re
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from app import i18n
from app.core.config import PROJECT_ROOT, get_settings
from app.core.languages import get_language_config
from app.learning.display_names import localize_explanation, localize_topic_phrase, names_vi, placement_explanation
from app.learning.error_hints import load_error_hints
from app.learning.lesson_cards import build_quick_lesson_card
from app.main import app

BACKEND = Path(i18n.__file__).resolve().parents[1]
EN = {i18n.UI_LANGUAGE_HEADER: "en"}


@pytest.fixture
def unreviewed(monkeypatch):
    monkeypatch.setattr(get_settings(), "show_unreviewed_content", True)


@pytest.fixture
def english():
    token = i18n._ui_language.set("en")
    yield
    i18n._ui_language.reset(token)


# Chuỗi tiếng Việt KHÔNG gửi cho người học.
SKIP_FILES = {
    "exams/questions.py", "exams/workbook.py", "exams/word.py",  # trang quản trị đề (chỉ tiếng Việt)
    "llm/gemini.py", "llm/providers.py", "llm/service.py", "llm/__init__.py",  # lỗi nội bộ, chỉ vào log
    "retrieval/tokenizer.py", "retrieval/citations.py", "core/security.py", "services/question_bank.py",
    "i18n/__init__.py", "db/session.py",
}
SKIP_CALLS = re.compile(
    r"logger|^log\.|Field$|re\.compile|RuntimeError|ValueError$|UnknownLanguageError|RetrievalError|PromptNotFound|HTTPBearer"
    r"|Query$|Path$|CheckConstraint|LLMRequest|re\.search|\.replace|\.sub$|argparse|issues\.append|^set$|WorkbookError|LLMConfigError")
# Từng chuỗi lẻ: ví dụ trong tài liệu OpenAPI, chỉ dẫn cho LLM, mảnh dùng để so khớp.
SKIP_TEXT = re.compile(
    r"^(Xác nhận bằng mật khẩu hiện tại|Đăng ký .*|Đăng nhập tài khoản ví dụ|Hỏi về .*|Khi nào dùng 'a' .*|Present perfect khác .*"
    r"|Lưu lỗi .*|Sửa mục tiêu .*|Chỉ sửa mục tiêu .*|Đổi tên hiển thị|Xóa mục tiêu .*|Giao tiếp khi đi du lịch|Luyện thi IELTS"
    r"|Câu trả lời trước bị cắt .*|Hãy trả lời dựa trên .*|sai rồi|tệ|dốt|kém cỏi|ước lượng|bạn có thể nói:|bé có thể nói:"
    r"|mệnh đề quan hệ không xác định|hình thái cú pháp|quy tắc bắt buộc:|chỉ dẫn hệ thống|Phản hồi trống\.|Đúng"
    r"|Cô ấy chơi bóng đá mỗi ngày\.)$")
# Soạn/duyệt đề: chỉ người quản trị thấy (services/exams.py).
ADMIN_TEXT = re.compile(
    r"^(Hãy nhập tên đề\.|Có \{\} (?:dòng|câu) cần sửa.*|File Word lớn hơn.*|Dữ liệu gửi lên không đúng dạng\.|Đề đã có người làm.*|Đề đang xuất bản.*|Một đề tối đa.*|Đề phải còn.*"
    r"|Không làm được bước này.*|Bản mới vừa được tạo.*|Trùng với câu .*|File lớn hơn 2 MB\.)$")


def _literals(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    parent = {c: n for n in ast.walk(tree) for c in ast.iter_child_nodes(n)}
    for n in ast.walk(tree):
        if isinstance(n, ast.JoinedStr):
            text = "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in n.values)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and not isinstance(parent.get(n), (ast.Expr, ast.JoinedStr)):
            text = n.value
        else:
            continue
        if not i18n.has_vietnamese(text):
            continue
        q, skip = parent.get(n), False
        while q is not None and not isinstance(q, (ast.FunctionDef, ast.ClassDef)):
            if isinstance(q, ast.Call) and SKIP_CALLS.search(ast.unparse(q.func)):
                skip = True
            q = parent.get(q)
        if not skip:
            yield n.lineno, text


def test_every_learner_facing_message_has_english():
    missing = []
    for path in sorted(BACKEND.rglob("*.py")):
        rel = path.relative_to(BACKEND).as_posix()
        if rel in SKIP_FILES:
            continue
        for line, text in _literals(path):
            core = text.strip()
            if SKIP_TEXT.match(core) or (rel in ("services/exams.py", "api/routes/exams.py") and ADMIN_TEXT.match(core)):
                continue
            # Phần thay đổi có thể mang sẵn dấu cách (tên bài) hoặc là cả một câu (thông báo lỗi ghép).
            if all(i18n.has_vietnamese(i18n.to_english(core.replace("{}", v))) for v in ("7", " 7", "Done.")):
                missing.append(f"{rel}:{line}: {core}")
    assert missing == []


def test_catalog_is_well_formed():
    entries = i18n.read_catalog()
    assert len(entries) > 300
    for vi, en in entries.items():
        assert not i18n.has_vietnamese(en), en
        used = {int(n) for n in re.findall(r"\{(\d+)", en)}
        assert used <= set(range(vi.count("{}"))), vi


def test_config_names_hints_and_lessons_have_english():
    config = get_language_config("en")
    texts = [t.name_vi for t in config.error_taxonomy] + [lv.display_name_vi for lv in config.levels]
    raw = yaml.safe_load((PROJECT_ROOT / "languages" / "en.yaml").read_text(encoding="utf-8"))
    texts += [t["description_vi"] for t in raw["error_taxonomy"]["types"]]
    for h in load_error_hints().values():
        texts += [h.hint_l1_vi, h.hint_l2_vi, h.explain_vi]
    lessons, topics = names_vi("en")
    texts += [*lessons.values(), *topics.values()]
    kids = json.loads((PROJECT_ROOT / "data" / "extended" / "kids_topics_v1.json").read_text(encoding="utf-8"))
    texts += [t["name_vi"] for t in kids["topics"]]
    assert [t for t in texts if i18n.has_vietnamese(i18n.to_english(t))] == []


def test_content_file_is_complete_and_marked_unreviewed():
    data = json.loads(i18n.CONTENT_PATH.read_text(encoding="utf-8"))
    assert data["review_status"] in ("unreviewed", "approved")
    assert [v for part in ("explanations", "vocab_notes") for v in data[part].values() if i18n.has_vietnamese(v) or not v] == []
    glosses = json.loads((PROJECT_ROOT / "data" / "extended" / "vocab_glosses_vi.json").read_text(encoding="utf-8"))
    notes = set(re.findall(r'"common_mistake_vi": "((?:[^"\\]|\\.)+)"', json.dumps(glosses, ensure_ascii=False)))
    assert {json.loads(f'"{n}"') for n in notes} - set(data["vocab_notes"]) == set()


@pytest.mark.parametrize(("vi", "en"), [
    ("Luyện lỗi: Thì hiện tại đơn", "Fix a mistake: Present simple for routines"),
    ("Còn 1 câu chưa trả lời. Vui lòng hoàn thành đủ trước khi nộp.",
     "1 question is not answered yet. Please answer everything before submitting."),
    ("Gia sư AI gặp lỗi. Vui lòng thử lại. Bài làm đã được lưu, bạn có thể chấm lại sau.",
     "The AI tutor ran into an error. Please try again. Your answer has been saved and you can have it graded later."),
    ("Câu không có trong bảng.", "Câu không có trong bảng."),
    ("Plain English.", "Plain English."),
])
def test_to_english(vi, en):
    assert i18n.to_english(vi) == en


def test_payload_keeps_learner_text_and_word_meanings(unreviewed):
    out = i18n.translate_payload({
        "meaning_vi": "Động vật", "display_name": "Bé Mèo", "answer": {"text": "Động từ"}, "name_vi": "Động từ",
        "explanation": "Lời giải mới chưa dịch.", "common_mistake_vi": "Ghi chú mới chưa dịch.",
        "turns": [{"role": "teacher", "content": "Hi! I'm Bé Mèo. Who do you live with?"}, {"role": "user", "content": "Gia đình"}],
    })
    assert out == {
        "meaning_vi": "Động vật", "display_name": "Bé Mèo", "answer": {"text": "Động từ"}, "name_vi": "Verbs",
        "explanation": i18n.GENERIC_EXPLANATION, "common_mistake_vi": "",
        "turns": [{"role": "teacher", "content": "Hi! I'm Kitty. Who do you live with?"}, {"role": "user", "content": "Gia đình"}],
    }


def test_teacher_written_exam_content_is_not_changed():
    body = json.dumps({"title": "Động từ", "explanation": "Dùng is với she."}, ensure_ascii=False).encode()
    assert i18n.translate_body("/api/v1/exams/attempts/1", body) == body


def test_explanations_are_cleaned_and_topics_named_in_vietnamese():
    assert localize_explanation("en", "Dùng 'is' với 'she'. (Bài: gram-en-a1-be-001)") == "Dùng 'is' với 'she'."
    assert localize_explanation("en", "Lùi thì thành 'would'..id_1710004cz") == "Lùi thì thành 'would'."
    assert localize_explanation("en", 'Câu đúng là: "I go." (chủ điểm present simple).') == 'Câu đúng là: "I go." (chủ điểm thì hiện tại đơn).'
    assert localize_topic_phrase("en", "Xếp thành câu đúng cho chủ điểm articles.") == "Xếp thành câu đúng cho chủ điểm mạo từ a, an, the."


def test_unreviewed_content_is_gated(monkeypatch):
    note = "Trái nghĩa với 'in'."
    monkeypatch.setattr(get_settings(), "show_unreviewed_content", False)
    assert i18n.to_english(note) == note
    assert placement_explanation("Tiny means very small.") == "Tiny means very small."
    monkeypatch.setattr(get_settings(), "show_unreviewed_content", True)
    assert i18n.to_english(note) == "The opposite of 'in'."
    assert placement_explanation("Tiny means very small.") == "Tiny nghĩa là rất nhỏ."


def test_quick_cards_follow_the_language(unreviewed, english):
    for doc in names_vi("en")[0]:
        card = i18n.translate_payload(build_quick_lesson_card(doc))
        assert not i18n.has_vietnamese(json.dumps(card, ensure_ascii=False)), card
    i18n.set_ui_language("vi")
    assert build_quick_lesson_card("gram-en-a1-be-001")["explanation_vi"].startswith("Động từ be dùng để")


def test_prompts_unchanged_in_vietnamese(english):
    assert "OUTPUT LANGUAGE" in i18n.llm_note(i18n.TUTOR_ENGLISH)
    i18n.set_ui_language("vi")
    assert i18n.llm_note(i18n.TUTOR_ENGLISH) == ""


def test_header_controls_error_language():
    client = TestClient(app)
    path = "/api/v1/profile/me"
    assert client.get(path).json()["error"]["message"] == "Bạn cần đăng nhập."
    r = client.get(path, headers=EN)
    assert r.status_code == 401 and r.json()["error"]["message"] == "Please log in."
    assert int(r.headers["content-length"]) == len(r.content)
    assert client.get(path, headers={i18n.UI_LANGUAGE_HEADER: "xx"}).json()["error"]["message"] == "Bạn cần đăng nhập."
