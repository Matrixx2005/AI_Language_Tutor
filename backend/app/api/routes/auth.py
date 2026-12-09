from typing import Annotated
import hmac

from fastapi import APIRouter, Body, Request, Response, status

from app.api.deps import DbSession, Limits
from app.core.config import get_settings
from app.core.csrf import CSRF_COOKIE, SESSION_COOKIE, new_csrf_token
from app.core.errors import AppError
from app.core.limits import client_ip, log_rejection, rate_limit_error
from app.core.security import create_access_token
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, normalize_email
from app.schemas.profile import ProfileRead
from app.services import auth as auth_service
from app.services.invites import match_invite_code
from app.services.profile import to_profile_read

router = APIRouter(prefix="/auth", tags=["auth"])

REGISTER_EXAMPLES = {
    "day_du": {
        "summary": "Đăng ký có tên hiển thị",
        "value": {"email": "minh@example.com", "password": "matkhau123", "age_group": "adult", "display_name": "Minh"},
    },
    "toi_thieu": {
        "summary": "Đăng ký chế độ cho bé",
        "value": {"email": "lan@example.com", "password": "matkhau123", "age_group": "child"},
    },
}
LOGIN_EXAMPLES = {
    "dang_nhap": {
        "summary": "Đăng nhập tài khoản ví dụ",
        "value": {"email": "minh@example.com", "password": "matkhau123"},
    },
}

AUTH_LIMITED_MESSAGE = "Bạn đã thử quá nhiều lần. Vui lòng thử lại sau."
INVITE_ERROR_MESSAGE = "Mã mời không hợp lệ hoặc đã hết lượt sử dụng."


def is_valid_invite_code(submitted: str | None, configured_codes: str, default_max_uses: int = 5) -> bool:
    """So sánh hằng thời gian mã mời người dùng nhập với danh sách mã mời cấu hình (B3' + Tuần 9 vá 1)."""
    return match_invite_code(submitted, configured_codes, default_max_uses) is not None


def _cookie_secure(settings) -> bool:
    if settings.cookie_secure is not None:
        return settings.cookie_secure
    return settings.environment == "production"


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=ProfileRead)
def register(
    data: Annotated[RegisterRequest, Body(openapi_examples=REGISTER_EXAMPLES)],
    request: Request,
    session: DbSession,
    limits: Limits,
) -> ProfileRead:
    """Tạo tài khoản và hồ sơ học tập. Mật khẩu 8–128 ký tự, không trùng email.
    Khi `INVITE_REQUIRED=true`: yêu cầu mã mời hợp lệ còn lượt (sai hoặc hết lượt → 403 `invite_exhausted`,
    cùng thông điệp chung để không lộ mã tồn tại hay không)."""
    settings = get_settings()
    ip = client_ip(request, settings.trusted_proxy_count)
    decision = limits.register_ip.hit(f"register-ip:{ip}")
    if not decision.allowed:
        log_rejection("register_ip", ip=ip, retry_after=decision.retry_after)
        raise rate_limit_error(429, "auth_rate_limited", AUTH_LIMITED_MESSAGE, decision.retry_after)
    invite_match: tuple[str, int] | None = None
    if settings.invite_required:
        invite_match = match_invite_code(data.invite_code, settings.invite_codes, settings.invite_default_max_uses)
        if invite_match is None:
            raise auth_service.invite_exhausted()
    return to_profile_read(auth_service.register_user(session, data, invite_match=invite_match))


@router.post("/login", response_model=TokenResponse, response_model_exclude_none=True)
def login(
    data: Annotated[LoginRequest, Body(openapi_examples=LOGIN_EXAMPLES)],
    request: Request,
    response: Response,
    session: DbSession,
    limits: Limits,
) -> TokenResponse:
    """Đăng nhập: đặt cookie HttpOnly `alt_session` + cookie `alt_csrf` (A4).
    Khi `ENVIRONMENT=production`: KHÔNG trả `access_token` trong JSON body (chỉ dùng cookie HttpOnly);
    giữ `access_token` cho dev/Swagger. Khóa sai theo cặp email+IP (A6) và theo IP → 429 `auth_rate_limited`."""
    settings = get_settings()
    ip = client_ip(request, settings.trusted_proxy_count)
    email_ip_key = f"login-email-ip:{normalize_email(data.email)}:{ip}"
    ip_key = f"login-ip:{ip}"

    for kind, limiter, key in (("login_email", limits.login_email, email_ip_key), ("login_ip", limits.login_ip, ip_key)):
        decision = limiter.check(key)
        if not decision.allowed:
            log_rejection(kind, ip=ip, retry_after=decision.retry_after)
            raise rate_limit_error(429, "auth_rate_limited", AUTH_LIMITED_MESSAGE, decision.retry_after)

    try:
        user = auth_service.authenticate(session, data)
    except AppError as error:
        if error.code == "invalid_credentials":
            limits.login_email.record(email_ip_key)
            limits.login_ip.record(ip_key)
        raise
    limits.login_email.reset(email_ip_key)
    token, expires_in = create_access_token(user.user_id)
    secure = _cookie_secure(settings)
    response.set_cookie(
        SESSION_COOKIE, token, max_age=expires_in, httponly=True, samesite="lax", secure=secure, path="/"
    )
    response.set_cookie(
        CSRF_COOKIE, new_csrf_token(), max_age=expires_in, httponly=False, samesite="lax", secure=secure, path="/"
    )
    body_token = None if settings.environment == "production" else token
    return TokenResponse(access_token=body_token, expires_in=expires_in)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def logout(response: Response) -> Response:
    """Đăng xuất: xóa cookie phiên `alt_session` và cookie `alt_csrf`."""
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
