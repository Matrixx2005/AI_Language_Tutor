"""Kiểm tra và chấm câu hỏi đề luyện. Hàm thuần."""
from __future__ import annotations

import hashlib
import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from app.core.languages import NormalizationConfig
from app.exercises.normalize import normalize_answer

MAX_PROMPT = 2000
MAX_OPTION = 300
MAX_ANSWERS = 10
MAX_EXPLANATION = 2000
MAX_TOPIC = 120
MAX_QUESTIONS = 200
LETTERS = "ABCD"
UNDERLINE = re.compile(r"<u>(.+?)</u>")  # định dạng duy nhất được hiểu trong đề; giao diện tự vẽ, không chèn HTML


def without_underline(text: str) -> str:
    return UNDERLINE.sub(r"\1", text)


@dataclass(frozen=True)
class QuestionDraft:
    question_type: str  # mcq | fill
    prompt: str
    options: list[str] = field(default_factory=list)
    answers: list[str] = field(default_factory=list)
    explanation: str = ""
    topic: str = ""


def plain_key(text: str) -> str:
    """Bỏ dấu + chữ thường + gộp khoảng trắng: 'Trắc nghiệm' → 'trac nghiem' (so tiêu đề cột, dạng câu)."""
    decomposed = unicodedata.normalize("NFD", (text or "").replace("đ", "d").replace("Đ", "D"))
    return re.sub(r"\s+", " ", "".join(c for c in decomposed if not unicodedata.combining(c))).strip().lower()


TYPE_NAMES = {"trac nghiem": "mcq", "mcq": "mcq", "dien tu": "fill", "fill": "fill"}


def validate(q: QuestionDraft, norm: NormalizationConfig) -> list[str]:
    """Danh sách lỗi tiếng Việt; rỗng = hợp lệ. Dùng chung cho file Excel và sửa từng câu."""
    errors: list[str] = []
    if not q.prompt:
        errors.append("Thiếu câu hỏi.")
    if len(q.prompt) > MAX_PROMPT:
        errors.append(f"Câu hỏi dài quá {MAX_PROMPT} ký tự.")
    if len(q.explanation) > MAX_EXPLANATION:
        errors.append(f"Giải thích dài quá {MAX_EXPLANATION} ký tự.")
    if len(q.topic) > MAX_TOPIC:
        errors.append(f"Chủ đề dài quá {MAX_TOPIC} ký tự.")
    if any(len(t) > MAX_OPTION for t in [*q.options, *q.answers]):
        errors.append(f"Lựa chọn hoặc đáp án dài quá {MAX_OPTION} ký tự.")
    if any(re.search(r"</?u>", without_underline(t)) for t in [q.prompt, q.explanation, *q.options]):
        errors.append("Phần gạch chân phải ghi đủ cặp <u>…</u> trên cùng một dòng.")
    if not q.answers:
        errors.append("Thiếu đáp án.")
    if q.question_type == "mcq":
        if not 2 <= len(q.options) <= len(LETTERS):
            errors.append("Câu trắc nghiệm cần từ 2 đến 4 lựa chọn.")
        if any(not o for o in q.options):
            errors.append("Có lựa chọn bị bỏ trống ở giữa.")
        elif len(set(q.options)) != len(q.options):
            errors.append("Có hai lựa chọn giống nhau.")
        if q.answers and (len(q.answers) != 1 or q.answers[0] not in q.options):
            errors.append("Đáp án phải là đúng một trong các lựa chọn.")
    elif q.question_type == "fill":
        if q.options:
            errors.append("Câu điền từ phải để trống các cột A, B, C, D.")
        if any(re.search(r"</?u>", a) for a in q.answers):
            errors.append("Đáp án điền từ không dùng được <u>…</u>.")
        if len(q.answers) > MAX_ANSWERS:
            errors.append(f"Nhiều hơn {MAX_ANSWERS} đáp án.")
        if any(not normalize_answer(a, norm) for a in q.answers):
            errors.append("Có đáp án trống hoặc chỉ gồm dấu câu.")
    else:
        errors.append("Dạng câu phải là 'trắc nghiệm' hoặc 'điền từ'.")
    return errors


def from_cells(cells: Mapping[str, str]) -> tuple[QuestionDraft | None, list[str]]:
    """Một dòng Excel (khóa cột đã chuẩn hóa) → câu hỏi. Trả lỗi riêng của cách ghi trong file."""
    get = lambda k: (cells.get(k) or "").strip()  # noqa: E731
    kind = TYPE_NAMES.get(plain_key(get("dang cau")))
    if kind is None:
        return None, ["Cột 'Dạng câu' phải ghi 'trắc nghiệm' hoặc 'điền từ'."]
    options = [get(x.lower()) for x in LETTERS]
    while options and not options[-1]:
        options.pop()
    raw = get("dap an")
    if kind == "fill":
        answers = list(dict.fromkeys(a.strip() for a in raw.split("|") if a.strip()))
    elif raw.upper() in LETTERS and len(raw) == 1:
        index = LETTERS.index(raw.upper())
        if index >= len(options) or not options[index]:
            return None, [f"Đáp án là {raw.upper()} nhưng cột {raw.upper()} đang trống."]
        if raw in options and options[index] != raw:
            return None, [f"Đáp án '{raw}' vừa là chữ cái vừa là nội dung một lựa chọn. Hãy đổi chữ cái cho rõ."]
        answers = [options[index]]
    else:
        answers = [raw] if raw else []
    return QuestionDraft(kind, get("cau hoi"), options, answers, get("giai thich"), get("chu de")), []


def duplicate_of(drafts: Sequence[tuple[int, QuestionDraft]]) -> dict[int, int]:
    """{dòng trùng: dòng đầu tiên} — trùng khi cùng câu hỏi và cùng lựa chọn."""
    seen: dict[tuple, int] = {}
    out: dict[int, int] = {}
    for row, q in drafts:
        key = (q.prompt.casefold(), tuple(sorted(q.options)))
        if key in seen:
            out[row] = seen[key]
        else:
            seen[key] = row
    return out


# Lựa chọn nhắc tới vị trí của lựa chọn khác ("All of the above", "Cả A và B"): xáo thứ tự thì câu mất nghĩa.
_POSITIONAL = re.compile(
    r"\b(all|none|both|neither)\b.*\b(above|below|these|those|them)\b|\btat ca\b|\bca hai\b"
    r"|\bkhong (co )?(dap an|cau|phuong an|lua chon|y) nao\b")
_LETTER_PAIR = re.compile(r"\b[A-D]\s*(?:,|&|and|or|nor|và|hoặc)\s*[A-D]\b")


def can_shuffle(options: Sequence[str]) -> bool:
    return not any(_POSITIONAL.search(plain_key(o)) or _LETTER_PAIR.search(o) for o in options)


def shuffled(options: Sequence[str], seed: str) -> list[str]:
    """Thứ tự lựa chọn riêng cho một lượt làm: cùng `seed` thì luôn cùng thứ tự (tải lại trang không bị đảo)."""
    if not can_shuffle(options):
        return list(options)
    return sorted(options, key=lambda o: hashlib.sha256(f"{seed}\x1f{o}".encode()).digest())


def is_correct(question_type: str, accepted: Iterable[str], answer: str | None, norm: NormalizationConfig) -> bool:
    if not answer:
        return False
    if question_type == "mcq":
        return answer in accepted
    given = normalize_answer(answer, norm)
    return bool(given) and given in {normalize_answer(a, norm) for a in accepted}
