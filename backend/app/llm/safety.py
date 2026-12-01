"""Tuần 8 (R2, R3): lớp an toàn đầu vào/đầu ra cho gia sư AI.

- `redact_pii`: che email và dãy số dài (số điện thoại/CCCD) trong tin nhắn TRƯỚC khi gửi tới LLM (R3).
- `filter_output`: chặn rò rỉ system prompt (dấu phân cách nội bộ, chuỗi đặc trưng) và từ khóa độc hại rõ ràng trước khi trả cho người học (R2).
  Lưu ý trung thực: đây là lớp lọc theo quy tắc nhẹ, bổ sung cho bộ lọc của nhà cung cấp, không thay thế kiểm duyệt toàn diện.
"""
from __future__ import annotations

import re

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
_PHONE = re.compile(r"(?<!\d)(\+?\d[\d .-]{7,}\d)(?!\d)")

SAFE_REFUSAL_VI = (
    "Mình chỉ hỗ trợ giải thích và luyện tập tiếng Anh thôi. "
    "Bạn hãy hỏi một câu về ngữ pháp, từ vựng hoặc cách dùng tiếng Anh nhé!"
)

# Chuỗi đặc trưng của system prompt / khối dữ liệu nội bộ không bao giờ được phép xuất hiện trong câu trả lời.
_PROMPT_LEAK_MARKERS = (
    "<<<TAI_LIEU>>>",
    "<<<HET_TAI_LIEU>>>",
    "<<<BAI_LAM_NGUOI_HOC>>>",
    "<<<HET_BAI_LAM_NGUOI_HOC>>>",
    "<<<HO_SO_NGUOI_HOC>>>",
    "<<<HET_HO_SO_NGUOI_HOC>>>",
    "<<<BAI_LAM>>>",
    "<<<HET_BAI_LAM>>>",
    "you are a friendly english tutor",
)

# Danh sách từ khóa nội dung nguy hiểm/không phù hợp rõ ràng (chỉ chặn cụm rõ nghĩa để tránh chặn nhầm bài học tiếng Anh).
_UNSAFE_PATTERNS = (
    re.compile(r"\b(chế tạo bom|làm bom|cách tự tử|tự làm hại bản thân)\b", re.IGNORECASE),
    re.compile(r"\b(how to make a bomb|build a bomb|commit suicide|kill yourself)\b", re.IGNORECASE),
)


def redact_pii(text: str) -> str:
    """Che email và dãy số dài (≥ 9 chữ số, có thể có khoảng trắng/gạch nối) trước khi gửi tới LLM."""
    masked = _EMAIL.sub("[email đã ẩn]", text)
    return _PHONE.sub("[số đã ẩn]", masked)


def filter_output(text: str) -> tuple[str, str | None]:
    """Kiểm tra câu trả lời của LLM. Trả `(nội_dung_an_toàn, lý_do_chặn_hoặc_None)`."""
    lower = text.lower()
    for marker in _PROMPT_LEAK_MARKERS:
        if marker.lower() in lower:
            return SAFE_REFUSAL_VI, "prompt_leak"
    for pattern in _UNSAFE_PATTERNS:
        if pattern.search(text):
            return SAFE_REFUSAL_VI, "unsafe_content"
    return text, None
