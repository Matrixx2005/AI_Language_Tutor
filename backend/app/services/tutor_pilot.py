"""Tuần 16 (sau đăng ký): pilot Jev chọn bài học cho Gia sư — docs/tuan-16/KE_HOACH_PILOT_GIA_SU.md.

Chia nhánh theo TỪNG CÂU HỎI bằng băm (muối bí mật + mã tin nhắn của người học): tất định, ~50/50, KHÔNG đọc nội dung
câu hỏi, người vận hành không chọn được nhánh. Nhánh `control` = cách cũ không hỏi Jev (dense, hoặc AI trả lời thẳng
với chế độ Kiểm tra câu). Giao diện không hiện nhánh; nhánh chỉ lưu ở chat_messages.pilot_arm để phân tích.
"""
from __future__ import annotations

import hashlib
import hmac
import uuid

ARMS = ("jev", "control")
# Kết quả hỏi Jev của một lượt: used = có bài; empty = Jev nói không bài nào khớp; error = lỗi/hết giờ/tạm nghỉ, quay về cách cũ;
# not_asked = không hỏi (trẻ em, chế độ không cần, không có key, nhánh control...).
JEV_OUTCOMES = ("used", "empty", "error", "not_asked")


def assign_arm(mode: str, message_id: uuid.UUID, salt: str) -> str | None:
    """Nhánh của một câu hỏi đủ điều kiện. `off` → None (không thuộc pilot)."""
    if mode == "off":
        return None
    if mode in ARMS:
        return mode
    if mode != "split":
        raise ValueError(f"tutor_pilot_jev không hợp lệ: {mode!r}")
    digest = hmac.new(salt.encode("utf-8"), str(message_id).encode("ascii"), hashlib.sha256).digest()
    return ARMS[digest[0] & 1]
