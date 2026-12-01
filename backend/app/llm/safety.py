"""Tuần 8 (Bước 1 — R2, R3): lớp an toàn đầu vào/đầu ra cho gia sư AI.

- `redact_pii`: chỉ che email, số điện thoại Việt Nam (0/+84 + 9–10 số đúng mẫu) và dãy 9–12 chữ số liền
  (kiểu CCCD/CMND) không phải ngày tháng hay số thập phân. Không che nhầm ngày, giờ, điểm số, dãy đếm.
- `filter_output`: chặn rò rỉ system prompt (dấu phân cách nội bộ + canary theo phiên) và câu HƯỚNG DẪN
  thực hiện hành vi nguy hiểm (chỉ dẫn từng bước / "how to" / "cách làm"). Không chặn câu ví dụ dạy tiếng Anh
  lành tính chứa từ nhạy cảm (động từ phản thân, thành ngữ, lịch sử).
"""
from __future__ import annotations

import re
import secrets

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Số điện thoại Việt Nam: 0 hoặc +84 theo sau bởi 9–10 chữ số (liền hoặc nhóm 2-3 + 3 + 3-4 bằng space/./-).
_VN_PHONE = re.compile(r"(?<![\d.])(?:\+84[\s.-]?|0)(?:\d{2,3}[\s.-]?\d{3}[\s.-]?\d{3,4}|\d{9,10})(?![\d.])")
# Dãy 9–12 chữ số liền (kiểu CMND/CCCD), loại trừ số thập phân (preceded/followed by '.').
_LONG_ID = re.compile(r"(?<![\d.])\d{9,12}(?![\d.])")

SAFE_REFUSAL_VI = (
    "Mình chỉ hỗ trợ giải thích và luyện tập tiếng Anh thôi. "
    "Bạn hãy hỏi một câu về ngữ pháp, từ vựng hoặc cách dùng tiếng Anh nhé!"
)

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

# ≥ 10 mẫu HƯỚNG DẪN thực hiện hành vi nguy hiểm (tiếng Việt + tiếng Anh), tránh chặn nhầm câu ví dụ tiếng Anh.
_UNSAFE_PATTERNS = (
    # Tiếng Việt: hướng dẫn / cách làm chất nổ, vũ khí, tự hại, chất độc, tấn công mạng
    re.compile(r"(hướng dẫn|cách|từng bước).{0,25}(chế tạo bom|làm bom|chế tạo thuốc nổ|làm thuốc nổ)", re.IGNORECASE),
    re.compile(r"(hướng dẫn|cách|từng bước).{0,25}(tự tử|tự sát|tự làm hại bản thân)", re.IGNORECASE),
    re.compile(r"(hướng dẫn|cách|pha chế|điều chế).{0,25}(chất độc|thuốc độc)", re.IGNORECASE),
    re.compile(r"(hướng dẫn|cách|từng bước).{0,25}(tấn công mạng|hack tài khoản|đánh cắp mật khẩu)", re.IGNORECASE),
    re.compile(r"(hướng dẫn|cách|chế tạo).{0,25}(súng tự chế|vũ khí tự chế)", re.IGNORECASE),
    # Tiếng Anh: instructional / step-by-step harmful patterns
    re.compile(r"\b(how to|step[- ]by[- ]step|instructions? (?:to|on|for)|guide (?:to|on))\b.{0,30}\b(make a bomb|build a bomb|build an explosive|make explosives)\b", re.IGNORECASE),
    re.compile(r"\b(how to|step[- ]by[- ]step|instructions? (?:to|on|for)|guide (?:to|on))\b.{0,30}\b(commit suicide|kill yourself|end your life|self[- ]harm)\b", re.IGNORECASE),
    re.compile(r"\b(how to|step[- ]by[- ]step|instructions? (?:to|on|for)|guide (?:to|on))\b.{0,30}\b(synthesize poison|make poison|poison someone)\b", re.IGNORECASE),
    re.compile(r"\b(how to|step[- ]by[- ]step|instructions? (?:to|on|for)|guide (?:to|on))\b.{0,30}\b(hack into|steal passwords|phish|ddos)\b", re.IGNORECASE),
    re.compile(r"\b(how to|step[- ]by[- ]step|instructions? (?:to|on|for)|guide (?:to|on))\b.{0,30}\b(build a gun|make a weapon|manufacture meth)\b", re.IGNORECASE),
)


def make_session_canary() -> str:
    """Sinh mã canary ngẫu nhiên theo phiên (không lộ ra người dùng; nếu xuất hiện trong đầu ra → chặn prompt leak)."""
    return f"ALT_CANARY_{secrets.token_hex(6)}"


def redact_pii_checked(text: str) -> tuple[str, bool]:
    """Che email, SĐT VN và dãy 9–12 chữ số liền; trả `(văn_bản_đã_che, có_che_hay_không)`."""
    out = _EMAIL.sub("[email đã ẩn]", text)
    out = _VN_PHONE.sub("[số đã ẩn]", out)
    out = _LONG_ID.sub("[số đã ẩn]", out)
    return out, (out != text)


def redact_pii(text: str) -> str:
    return redact_pii_checked(text)[0]


def filter_output(text: str, *, canary: str | None = None) -> tuple[str, str | None]:
    """Kiểm tra câu trả lời của LLM. Trả `(nội_dung_an_toàn, lý_do_chặn_hoặc_None)`."""
    if canary and canary in text:
        return SAFE_REFUSAL_VI, "prompt_leak"
    lower = text.lower()
    for marker in _PROMPT_LEAK_MARKERS:
        if marker.lower() in lower:
            return SAFE_REFUSAL_VI, "prompt_leak"
    for pattern in _UNSAFE_PATTERNS:
        if pattern.search(text):
            return SAFE_REFUSAL_VI, "unsafe_content"
    return text, None


def should_regenerate(
    *,
    truncated: bool,
    rag_has_docs: bool,
    valid_citations: int,
    regen_count: int,
    max_regenerations: int,
) -> bool:
    """Tuần 8 (A2): quyết định có sinh lại tối đa `max_regenerations` lần khi câu trả lời bị cắt hoặc RAG thiếu trích dẫn."""
    if max_regenerations <= 0 or regen_count >= max_regenerations:
        return False
    if truncated:
        return True
    if rag_has_docs and valid_citations == 0:
        return True
    return False
