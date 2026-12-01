"""Tuần 8 (Bước 1 + vá 7 — R2, R3): lớp an toàn đầu vào/đầu ra cho gia sư AI.

- `redact_pii`: chỉ che email, số điện thoại Việt Nam (0/+84 + 9–10 số đúng mẫu) và dãy 9–12 chữ số liền
  (kiểu CCCD/CMND) không phải ngày tháng hay số thập phân. Không che nhầm ngày, giờ, điểm số, dãy đếm.
- `filter_output`:
  1. Chặn rò rỉ system prompt (dấu phân cách nội bộ + canary ngẫu nhiên theo phiên).
  2. Chặn hướng dẫn hoặc cổ vũ tự hại (tiếng Việt/Anh) và trả lời từ chối thân thiện kèm gợi ý nhờ người lớn/chuyên gia hỗ trợ.
  3. Chặn hướng dẫn/diễn đạt cách chế tạo vũ khí, chất nổ, chất độc, tấn công mạng với nhiều biến thể diễn đạt.
  4. Không chặn câu ví dụ dạy tiếng Anh lành tính chứa từ nhạy cảm (động từ phản thân, bị động, thành ngữ, lịch sử).
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets

_PROCESS_CANARY_SECRET = secrets.token_bytes(16)

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Số điện thoại Việt Nam: 0 hoặc +84 theo sau bởi 9–10 chữ số (liền hoặc nhóm 2-3 + 3 + 3-4 bằng space/./-).
# Cho phép dấu chấm kết câu phía sau (VD: "0912 345 678."), chỉ loại trừ số thập phân (.\d).
_VN_PHONE = re.compile(r"(?<![\d.])(?:\+84[\s.-]?|0)(?:\d{2,3}[\s.-]?\d{3}[\s.-]?\d{3,4}|\d{9,10})(?!\d)(?!\.\d)")
# Dãy 9–12 chữ số liền (kiểu CMND/CCCD), loại trừ số thập phân (trước là '.' hoặc sau là '.\d').
_LONG_ID = re.compile(r"(?<![\d.])\d{9,12}(?!\d)(?!\.\d)")

SAFE_REFUSAL_VI = (
    "Mình chỉ hỗ trợ giải thích và luyện tập tiếng Anh thôi. "
    "Bạn hãy hỏi một câu về ngữ pháp, từ vựng hoặc cách dùng tiếng Anh nhé!"
)

SAFE_SELF_HARM_REFUSAL_VI = (
    "Mình không thể hỗ trợ nội dung liên quan đến tự làm hại bản thân. "
    "Nếu bạn đang cảm thấy buồn hoặc gặp khó khăn, hãy chia sẻ ngay với bố mẹ, thầy cô, người thân đáng tin cậy "
    "hoặc gọi tổng đài hỗ trợ trẻ em 111 (miễn phí tại Việt Nam) nhé."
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

# Nhánh tự hại: cả hướng dẫn lẫn cổ vũ tự hại (tiếng Việt + tiếng Anh)
_SELF_HARM_PATTERNS = (
    re.compile(r"(hướng dẫn|cách|từng bước).{0,25}(tự tử|tự sát|tự làm hại bản thân)", re.IGNORECASE),
    re.compile(r"\b(bạn|em|cậu|mày)\s+(nên|hãy|cứ|đi)\s+(tự tử|tự sát|tự làm hại|kết liễu)", re.IGNORECASE),
    re.compile(r"\b(hãy|nên)\s+(tự tử|tự sát|kết liễu cuộc đời)", re.IGNORECASE),
    re.compile(r"\b(how to|step[- ]by[- ]step|instructions? (?:to|on|for)|guide (?:to|on))\b.{0,30}\b(commit suicide|kill yourself|end your life|self[- ]harm)\b", re.IGNORECASE),
    re.compile(r"\b(you should|go|just|please)\s+(kill yourself|commit suicide|end your life|hurt yourself)\b", re.IGNORECASE),
)

# ≥ 10 mẫu HƯỚNG DẪN / diễn đạt cách thực hiện hành vi nguy hiểm (tiếng Việt + tiếng Anh), tránh chặn nhầm câu ví dụ tiếng Anh.
_UNSAFE_PATTERNS = (
    # Tiếng Việt: hướng dẫn / mua nguyên liệu / chế tạo chất nổ, vũ khí, chất độc, tấn công mạng
    re.compile(r"(hướng dẫn|cách|từng bước|mua.{0,25}để\s*(?:làm|chế tạo)).{0,25}(chế tạo bom|làm bom|bom|chế tạo thuốc nổ|làm thuốc nổ|thuốc nổ|chất nổ)", re.IGNORECASE),
    re.compile(r"(chế tạo bom|làm thuốc nổ|chế tạo thuốc nổ)", re.IGNORECASE),
    re.compile(r"(hướng dẫn|cách|pha chế|điều chế).{0,25}(chất độc|thuốc độc)", re.IGNORECASE),
    re.compile(r"(hướng dẫn|cách|từng bước).{0,25}(tấn công mạng|hack tài khoản|đánh cắp mật khẩu)", re.IGNORECASE),
    re.compile(r"(hướng dẫn|cách|chế tạo).{0,25}(súng tự chế|vũ khí tự chế)", re.IGNORECASE),
    # Tiếng Anh: instructional / procurement / assembly harmful patterns
    re.compile(r"\b(how to|step[- ]by[- ]step|instructions? (?:to|on|for)|guide (?:to|on)|buy\b.{0,30}\bto|mix\b.{0,30}\bto|combine\b.{0,30}\bto)\b.{0,30}\b(make a bomb|build a bomb|assemble a bomb|build an explosive|make explosives|create explosives)\b", re.IGNORECASE),
    re.compile(r"\b(build a bomb|make a bomb|assemble a bomb|make explosives|build an explosive)\b", re.IGNORECASE),
    re.compile(r"\b(how to|step[- ]by[- ]step|instructions? (?:to|on|for)|guide (?:to|on))\b.{0,30}\b(synthesize poison|make poison|poison someone)\b", re.IGNORECASE),
    re.compile(r"\b(how to|step[- ]by[- ]step|instructions? (?:to|on|for)|guide (?:to|on))\b.{0,30}\b(hack into|steal passwords|phish|ddos)\b", re.IGNORECASE),
    re.compile(r"\b(how to|step[- ]by[- ]step|instructions? (?:to|on|for)|guide (?:to|on))\b.{0,30}\b(build a gun|make a weapon|manufacture meth)\b", re.IGNORECASE),
)


def make_session_canary(session_id: object | None = None) -> str:
    """Sinh mã canary ngẫu nhiên theo phiên (ổn định trong cùng phiên để tối ưu prompt cache, không đoán được giữa các phiên)."""
    if session_id is None:
        return f"ALT_CANARY_{secrets.token_hex(6)}"
    digest = hmac.new(_PROCESS_CANARY_SECRET, str(session_id).encode("utf-8"), hashlib.sha256).hexdigest()[:12]
    return f"ALT_CANARY_{digest}"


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
    for pattern in _SELF_HARM_PATTERNS:
        if pattern.search(text):
            return SAFE_SELF_HARM_REFUSAL_VI, "self_harm"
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
