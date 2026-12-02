"""Tuần 9 (vá 1): phân tích và tiêu thụ nguyên tử mã mời có giới hạn lượt dùng.

- Hỗ trợ `INVITE_CODES` dạng `MA1,MA2:10,MA3` (không ghi số lượt → dùng `INVITE_DEFAULT_MAX_USES`, mặc định 5).
- So sánh hằng thời gian (`hmac.compare_digest`), chỉ lưu băm SHA-256 trong bảng `invite_code_usage`.
- Đếm nguyên tử bằng `INSERT ... ON CONFLICT DO UPDATE ... WHERE uses_count < :max_uses RETURNING uses_count`.
- Xóa tài khoản KHÔNG hoàn lượt.
"""
from __future__ import annotations

import hashlib
import hmac

from sqlalchemy import text
from sqlalchemy.orm import Session


def hash_invite_code(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def parse_invite_codes(configured_codes: str, default_max_uses: int = 5) -> list[tuple[str, int]]:
    """Phân tích chuỗi `MA` hoặc `MA:SO_LUOT` cách nhau bằng dấu phẩy."""
    out: list[tuple[str, int]] = []
    fallback = max(1, int(default_max_uses))
    for raw in configured_codes.split(","):
        item = raw.strip()
        if not item:
            continue
        if ":" in item:
            code_part, limit_part = item.rsplit(":", 1)
            code = code_part.strip()
            try:
                max_uses = int(limit_part.strip())
            except ValueError:
                continue
            if code and max_uses >= 1:
                out.append((code, max_uses))
        else:
            out.append((item, fallback))
    return out


def match_invite_code(
    submitted: str | None, configured_codes: str, default_max_uses: int = 5
) -> tuple[str, int] | None:
    """So khớp hằng thời gian mã mời. Trả `(sha256_hex, max_uses)` nếu khớp, hoặc `None`."""
    if not submitted or not submitted.strip():
        return None
    candidate = submitted.strip()
    entries = parse_invite_codes(configured_codes, default_max_uses)
    matched_limit: int | None = None
    for code, max_uses in entries:
        if hmac.compare_digest(candidate, code):
            matched_limit = max_uses
    if matched_limit is None:
        return None
    return hash_invite_code(candidate), matched_limit


def consume_invite_code(session: Session, code_hash: str, max_uses: int) -> bool:
    """Tăng `uses_count` nguyên tử trong PostgreSQL; trả True nếu còn lượt, False nếu đã hết lượt."""
    stmt = text(
        """
        INSERT INTO invite_code_usage (code_hash, uses_count, max_uses, updated_at)
        VALUES (:code_hash, 1, :max_uses, clock_timestamp())
        ON CONFLICT (code_hash) DO UPDATE
        SET uses_count = invite_code_usage.uses_count + 1,
            max_uses = :max_uses,
            updated_at = clock_timestamp()
        WHERE invite_code_usage.uses_count < :max_uses
        RETURNING uses_count
        """
    )
    row = session.execute(stmt, {"code_hash": code_hash, "max_uses": max_uses}).first()
    return row is not None
