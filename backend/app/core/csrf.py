"""Tuần 8 (A4): bảo vệ CSRF theo mô hình Double-Submit Cookie cho phiên đăng nhập bằng cookie HttpOnly.

- `alt_session`: cookie HttpOnly chứa JWT (JS không đọc được).
- `alt_csrf`: cookie không HttpOnly chứa mã ngẫu nhiên; frontend đọc và gửi lại qua header `X-CSRF-Token`
  ở mọi request thay đổi trạng thái (POST/PATCH/PUT/DELETE).
- Request dùng `Authorization: Bearer` (Swagger / API test) không cần CSRF vì trình duyệt không tự gửi Bearer header.
"""
from __future__ import annotations

import hmac
import secrets

SESSION_COOKIE = "alt_session"
CSRF_COOKIE = "alt_csrf"
CSRF_HEADER = "X-CSRF-Token"

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
CSRF_EXEMPT_PATHS = frozenset({"/api/v1/auth/login", "/api/v1/auth/register"})


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def verify_csrf(
    method: str,
    path: str,
    *,
    has_session_cookie: bool,
    has_bearer: bool,
    cookie_csrf: str | None,
    header_csrf: str | None,
) -> bool:
    """True nếu request hợp lệ; False → từ chối 403 `csrf_failed`."""
    if method.upper() in SAFE_METHODS:
        return True
    if path in CSRF_EXEMPT_PATHS:
        return True
    if not has_session_cookie or has_bearer:
        return True
    if not cookie_csrf or not header_csrf:
        return False
    return hmac.compare_digest(cookie_csrf, header_csrf)
