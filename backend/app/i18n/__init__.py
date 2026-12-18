"""Ngôn ngữ hiển thị của câu trả lời API (tiêu đề X-UI-Language: vi | en).

Cách làm: code nghiệp vụ và DB luôn dùng tiếng Việt như cũ; khi người học chọn tiếng Anh thì câu trả lời JSON được dịch
ở bước cuối (xem `translate_response`, gọi trong app/main.py). Nhờ vậy dữ liệu đã lưu (kế hoạch ngày, mục tiêu hội thoại,
tóm tắt) đổi theo ngôn ngữ đang chọn, và chế độ tiếng Việt không đổi gì. Bảng dịch:
- app/i18n/en.txt: câu của hệ thống, có chỗ trống {};
- data/extended/content_en.json: nội dung học (lời giải, ghi chú từ vựng) — chỉ dùng khi đã duyệt hoặc SHOW_UNREVIEWED_CONTENT.
"""
from __future__ import annotations

import json
import re
from contextvars import ContextVar
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.core.config import PROJECT_ROOT, get_settings

UI_LANGUAGE_HEADER = "X-UI-Language"
CATALOG_PATH = Path(__file__).with_name("en.txt")
CONTENT_PATH = PROJECT_ROOT / "data" / "extended" / "content_en.json"

VI_CHARS = re.compile(r"[àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ]", re.IGNORECASE)
# Lời giải chưa có bản tiếng Anh (bài mới sinh): vẫn không để lẫn tiếng Việt.
GENERIC_EXPLANATION = "Compare your answer with the correct one, then review the related lesson."

_ui_language: ContextVar[str] = ContextVar("ui_language", default="vi")


def set_ui_language(value: str | None) -> str:
    """Đặt ngôn ngữ cho request hiện tại; giá trị lạ hoặc thiếu → "vi"."""
    lang = "en" if (value or "").strip().lower() == "en" else "vi"
    _ui_language.set(lang)
    return lang


def is_en() -> bool:
    return _ui_language.get() == "en"


def has_vietnamese(text: str) -> bool:
    return bool(VI_CHARS.search(text or ""))


# ---------- bảng dịch ----------

def read_catalog(path: Path = CATALOG_PATH) -> dict[str, str]:
    out: dict[str, str] = {}
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("# "):
            continue
        vi, sep, en = line.partition(" => ")
        if not sep or not vi.strip() or not en.strip():
            raise ValueError(f"{path.name} dòng {n}: cần dạng 'tiếng Việt => tiếng Anh'")
        if vi.strip() in out:
            raise ValueError(f"{path.name} dòng {n}: câu bị lặp")
        out[vi.strip()] = en.strip()
    return out


@lru_cache
def _content_file() -> dict:
    return json.loads(CONTENT_PATH.read_text(encoding="utf-8")) if CONTENT_PATH.is_file() else {}


def _content_visible() -> bool:
    """Bản dịch chưa duyệt chỉ dùng khi bật SHOW_UNREVIEWED_CONTENT (cùng quy tắc với nội dung khác)."""
    return _content_file().get("review_status") == "approved" or get_settings().show_unreviewed_content


def content_translations() -> dict[str, str]:
    data = _content_file()
    return {**data.get("explanations", {}), **data.get("vocab_notes", {})}


def _name_translations() -> dict[str, str]:
    """Tên bài/chủ đề tiếng Việt → tên tiếng Anh gốc trong corpus."""
    from app.learning.display_names import _lessons, names_vi

    lessons, topics = names_vi("en")
    titles = {x.document_id: x.title for x in _lessons("en")}
    out = {vi: titles[doc] for doc, vi in lessons.items() if doc in titles}
    out.update({vi: en[:1].upper() + en[1:] for en, vi in topics.items()})
    return out


class _Catalog:
    def __init__(self, entries: dict[str, str]):
        self.exact = {k: v for k, v in entries.items() if "{}" not in k}
        self.folded = {k.casefold(): v for k, v in self.exact.items()}
        templates = sorted((k for k in entries if "{}" in k), key=lambda k: (-len(k.replace("{}", "")), k))
        self.patterns = [
            (re.compile("(.+?)".join(re.escape(p) for p in k.split("{}")), re.DOTALL), entries[k]) for k in templates
        ]


@lru_cache(maxsize=4)
def _catalog(with_content: bool) -> _Catalog:
    # Bảng hệ thống đứng sau cùng để thắng khi trùng khóa.
    return _Catalog({**_name_translations(), **(content_translations() if with_content else {}), **read_catalog()})


def _fill(template: str, args: tuple[str, ...]) -> str:
    def value(m: re.Match) -> str:
        arg = args[int(m.group(1))]
        if m.group(2) is None:
            return arg
        return m.group(2) if arg.strip() == "1" else m.group(3)
    return re.sub(r"\{(\d+)(?:\|([^|{}]*)\|([^|{}]*))?\}", value, template)


_SENTENCE_GAP = re.compile(r"(?<=[.!?…])\s+")


def _lookup(text: str, cat: _Catalog) -> str | None:
    """Dịch trọn một đoạn; None = không có trong bảng."""
    found = cat.exact.get(text)
    if found is not None:
        return found
    found = cat.folded.get(text.casefold())
    if found is not None:  # tên viết thường giữa câu ("phần thì hiện tại đơn")
        return found[:1].lower() + found[1:] if text[:1].islower() else found
    for pattern, template in cat.patterns:
        m = pattern.fullmatch(text)
        if m:
            return _fill(template, tuple(to_english(g) for g in m.groups()))
    return None


# Nhãn tiếng Việt không có dấu: không nhận ra được bằng VI_CHARS.
_PLAIN = {"cao": "high"}


def to_english(text: str) -> str:
    """Bản tiếng Anh của một câu hệ thống; đoạn ghép nhiều câu được dịch từng câu. Không có bản dịch → trả nguyên văn."""
    if not isinstance(text, str):
        return text
    if not has_vietnamese(text):
        return _PLAIN.get(text, text)
    return _to_english(text, _content_visible())


@lru_cache(maxsize=4096)
def _to_english(text: str, with_content: bool) -> str:
    cat = _catalog(with_content)
    core = text.strip()
    whole = _lookup(core, cat)
    if whole is not None:
        return text.replace(core, whole, 1)
    # Ghép tham lam: mỗi lần lấy dãy câu dài nhất có trong bảng.
    parts = _SENTENCE_GAP.split(core)
    out: list[str] = []
    i = 0
    while i < len(parts) and len(parts) > 1:
        for j in range(len(parts), i, -1):
            chunk = " ".join(parts[i:j])
            hit = chunk if not has_vietnamese(chunk) else _lookup(chunk, cat)
            if hit is not None:
                out.append(hit)
                i = j
                break
        else:
            return text
    return " ".join(out) if out else text


def localize(text: str) -> str:
    """Dịch khi người dùng chọn tiếng Anh; dùng ở nơi văn bản được LƯU hoặc cắt ngắn trước khi trả."""
    return to_english(text) if is_en() else text


# ---------- câu trả lời JSON ----------

# Chữ của người dùng, hoặc tiếng Việt là nội dung học (nghĩa từ, câu cần dịch): không bao giờ đổi.
KEEP_KEYS = frozenset({
    "content", "display_name", "learning_goal", "answer", "answers", "selected", "text", "email", "comment",
    "meaning_vi", "source_vi", "sentence_vi", "translation_vi", "vi", "words", "pairs", "left", "right",
    "reference", "correct_answers", "wrong", "sentence", "wrong_span", "correction",
})
# Đề luyện là nội dung do giáo viên nhập; trang quản trị và bản xuất dữ liệu cá nhân giữ nguyên văn.
_RAW_PATHS = ("/api/v1/account/export", "/api/v1/exercises/admin", "/api/v1/exams/admin")
_EXAM_PATH = "/api/v1/exams"


def translate_payload(value: Any, *, key: str = "", exam: bool = False) -> Any:
    if isinstance(value, str):
        if key in KEEP_KEYS:
            return value
        if exam and key in {"explanation", "title", "topic", "prompt", "options", "description"}:
            return value
        out = to_english(value)
        if has_vietnamese(out):
            if key == "explanation" or key == "explanation_vi":
                return GENERIC_EXPLANATION
            if key == "common_mistake_vi":
                return ""
        return out
    if isinstance(value, list):
        return [translate_payload(v, key=key, exam=exam) for v in value]
    if isinstance(value, dict):
        # Chữ người học gõ nằm trong answer: {"text": ...} → bỏ qua cả khối.
        # Lời chào và câu xin nói lại của giáo viên/gia sư là câu soạn sẵn nằm trong "content"; chữ người học thì không đụng tới.
        spoken = value.get("role") in ("teacher", "assistant")
        return {k: (to_english(v) if spoken and k == "content" and isinstance(v, str) else v if k in KEEP_KEYS and not isinstance(v, (list, dict)) or k in {"answer", "answers", "pairs"}
                    else translate_payload(v, key=k, exam=exam)) for k, v in value.items()}
    return value


def translate_body(path: str, body: bytes) -> bytes:
    if not body or path.startswith(_RAW_PATHS) or not path.startswith("/api/"):
        return body
    payload = json.loads(body)
    out = translate_payload(payload, exam=path.startswith(_EXAM_PATH))
    return body if out == payload else json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


# ---------- chỉ dẫn cho LLM ----------

_LLM_HEAD = (
    "\n\nOUTPUT LANGUAGE: The learner has set the app to English. This replaces every instruction above that asks for "
    "Vietnamese. Write all explanations, notes, feedback and section labels in simple English at the learner's level, "
)
TUTOR_ENGLISH = _LLM_HEAD + (
    "including every JSON field whose name ends in _vi. Use these labels instead of the Vietnamese ones: "
    "\"Rule:\" for Quy tắc, \"Structure:\" for Cấu trúc, \"Examples:\" for Ví dụ, \"Common mistakes:\" for Lỗi thường gặp, "
    "\"Wrong: ... -> Right: ...\" for Sai/Đúng, \"Quick check:\" for Tự kiểm tra, \"Correct sentence:\" for Câu đúng, "
    "\"Why it is correct:\" for Vì sao đáp án đúng, \"Why it is easy to mix up:\" for Vì sao dễ nhầm, "
    "\"Related rule:\" for Quy tắc liên quan. Write example sentences without a Vietnamese translation. "
    "Use Vietnamese only when the learner asks for a Vietnamese translation or the Vietnamese meaning of a word, "
    "or when you quote a Vietnamese sentence the learner is translating. Keep all other rules above."
)
GRADER_ENGLISH = _LLM_HEAD + "including \"explanation_vi\" and \"feedback_vi\". Keep all other rules above."
TEACHER_ENGLISH = _LLM_HEAD + (
    "including \"explain_vi\" (one short, kind English sentence) and any hint sentence for a learner who is stuck. "
    "Never use Vietnamese. Keep all other rules above."
)


def llm_note(note: str) -> str:
    """Đoạn nối vào cuối system prompt khi người học chọn tiếng Anh; tiếng Việt → rỗng (prompt giữ nguyên từng ký tự)."""
    return note if is_en() else ""
