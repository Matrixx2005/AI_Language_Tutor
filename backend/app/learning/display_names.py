"""Tên hiển thị của bài học và chủ đề (đọc từ languages/<code>_display_names_vi.yaml).

Corpus, đề tập và placement lưu tên tiếng Anh gốc. Mọi chỗ trả tên cho người học phải đi qua đây, nếu không
giao diện sẽ lẫn hai thứ tiếng (vd. "Luyện lỗi: present simple"). Không tìm thấy tên thì trả lại giá trị gốc.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache

import yaml

from app.core.config import PROJECT_ROOT, get_settings
from app.core.languages import LANGUAGES_DIR, UnknownLanguageError, get_language_config
from app.i18n import is_en
from app.retrieval.corpus import load_lessons
from app.retrieval.types import RetrievalError

# Câu cuối mà scripts/import_review.py ghi vào lời giải, kèm tên bài tiếng Anh.
_RELATED_LESSON = re.compile(r"(Bài ngữ pháp liên quan: )(.+?)(\.?\s*)$")
# Mã bài cuối lời giải "(Bài: gram-en-a1-be-001)": tên bài đã hiện riêng, người học không cần thấy mã.
_LESSON_TAG = re.compile(r"\s*\(Bài: gram-[\w-]+\)\.?\s*$")
# Vài lời giải do LLM sinh còn dính ký tự thừa ở cuối.
_LLM_JUNK = re.compile(r"(?:\.\.?id_\d+\w*|\.?\s*JSON only, matching.*|[\u0c80-\u0cff].*)$", re.DOTALL)
_TOPIC_PHRASE = re.compile(r"(chủ điểm )([a-z][a-z' ]*[a-z])(?=[).])")


@lru_cache
def names_vi(language_code: str) -> tuple[dict[str, str], dict[str, str]]:
    """(tên theo document_id, tên theo chủ đề); ngôn ngữ lạ hoặc chưa có tệp tên → rỗng."""
    try:
        get_language_config(language_code)  # kiểm mã ngôn ngữ trước khi ghép đường dẫn
    except UnknownLanguageError:
        return {}, {}
    path = LANGUAGES_DIR / f"{language_code}_display_names_vi.yaml"
    if not path.is_file():
        return {}, {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return dict(data.get("lessons") or {}), dict(data.get("topics") or {})


def _lessons(language_code: str):
    try:
        return load_lessons(language_code)
    except (RetrievalError, UnknownLanguageError):  # corpus thiếu → giữ tên gốc, không làm hỏng trang
        return ()


def lessons(language_code: str):
    """Các bài trong corpus; thiếu corpus thì rỗng."""
    return _lessons(language_code)


def lesson_name(language_code: str, document_id: str, default: str | None = None) -> str:
    """Tên bài theo document_id; không có tên tiếng Việt thì dùng `default`, rồi tên gốc, cuối cùng là mã bài."""
    name = names_vi(language_code)[0].get(document_id)
    if name or default:
        return name or default
    return next((x.title for x in _lessons(language_code) if x.document_id == document_id), document_id)


def lesson_names(language_code: str) -> dict[str, str]:
    return {x.document_id: lesson_name(language_code, x.document_id, x.title) for x in _lessons(language_code)}


def topic_name(language_code: str, topic: str) -> str:
    """Tên chủ đề ("present simple" → "Thì hiện tại đơn"). Chủ đề vốn đã là tiếng Việt thì giữ nguyên."""
    key = topic.strip().lower()
    for x in _lessons(language_code):
        if x.topic.lower() == key:
            return lesson_name(language_code, x.document_id, topic)
    return names_vi(language_code)[1].get(key, topic)


def localize_topic_phrase(language_code: str, text: str) -> str:
    """"cho chủ điểm past simple." → "cho chủ điểm thì quá khứ đơn."; chủ đề lạ giữ nguyên."""
    def name(m: re.Match) -> str:
        vi = topic_name(language_code, m.group(2))
        return m.group(1) + (vi if vi == m.group(2) else vi[:1].lower() + vi[1:])
    return _TOPIC_PHRASE.sub(name, text or "")


def _clean_explanation(text: str) -> str:
    raw = (text or "").rstrip()
    out = _LLM_JUNK.sub("", raw).rstrip()
    if out != raw:
        out = out.rstrip(".") + "."
    out = re.sub(r"(?<!\.)\.\.$", ".", _LESSON_TAG.sub("", out))
    return out


def localize_explanation(language_code: str, text: str) -> str:
    """Lời giải để hiển thị: bỏ mã bài và ký tự thừa, đổi tên bài/chủ đề tiếng Anh sang tiếng Việt."""
    text = localize_topic_phrase(language_code, _clean_explanation(text))
    m = _RELATED_LESSON.search(text)
    if not m:
        return text
    document_id = next((x.document_id for x in _lessons(language_code) if x.title == m.group(2)), None)
    if document_id is None:
        return text
    return text[:m.start()] + m.group(1) + lesson_name(language_code, document_id, m.group(2)) + m.group(3)


@lru_cache
def _placement_explanations() -> dict:
    path = PROJECT_ROOT / "data" / "extended" / "placement_explanations_vi.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def placement_explanation(text: str) -> str:
    """Lời giải bài xếp trình độ: bộ câu hỏi lưu bản tiếng Anh; giao diện tiếng Việt dùng bản dịch (khi được phép hiện)."""
    data = _placement_explanations()
    if is_en() or (data.get("review_status") != "approved" and not get_settings().show_unreviewed_content):
        return text
    return data.get("explanations", {}).get(text, text)
