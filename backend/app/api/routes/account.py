"""Tuần 8: POST /account/delete — người dùng tự xóa tài khoản và toàn bộ dữ liệu học tập."""
from typing import Annotated

from fastapi import APIRouter, Body, Request, Response, status

from app.api.deps import CurrentUser, DbSession, Limits
from app.core.config import get_settings
from app.core.csrf import CSRF_COOKIE, SESSION_COOKIE
from app.core.errors import AppError
from app.core.limits import client_ip, log_rejection, rate_limit_error
from app.core.security import verify_password
from app.schemas.account import AccountDeleteRequest
from app.services.account import delete_account, export_account_data

router = APIRouter(prefix="/account", tags=["account"])

DELETE_EXAMPLES = {"xac_nhan": {"summary": "Xác nhận bằng mật khẩu hiện tại", "value": {"password": "matkhau123"}}}
LIMITED_MESSAGE = "Bạn đã nhập sai mật khẩu quá nhiều lần. Vui lòng thử lại sau."


@router.get("/export")
def export_my_account(user: CurrentUser, session: DbSession) -> dict:
    """Tuần 8 (A5): xuất toàn bộ dữ liệu học tập của chính người dùng dạng JSON (không bao gồm mật khẩu)."""
    return export_account_data(session, user)


@router.post("/delete", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_my_account(
    data: Annotated[AccountDeleteRequest, Body(openapi_examples=DELETE_EXAMPLES)],
    request: Request,
    user: CurrentUser,
    session: DbSession,
    limits: Limits,
) -> Response:
    """Xóa vĩnh viễn tài khoản: hồ sơ, chat, bài làm, lỗi, lịch ôn, kết quả placement, phản hồi.

    - Phải nhập lại mật khẩu. Sai → **403** `password_incorrect` (không dùng 401 để giao diện không tự đăng xuất).
    - Lần sai được tính chung bộ đếm với đăng nhập sai (theo email và IP) → quá ngưỡng trả 429 `auth_rate_limited`.
    - Sổ `llm_usage` (không có nội dung) được giữ để đếm hạn mức, chỉ bỏ liên kết với tài khoản.
    - Sau khi xóa, token cũ trả 401.
    """
    ip = client_ip(request, get_settings().trusted_proxy_count)
    email_key, ip_key = f"login-email-ip:{user.email}:{ip}", f"login-ip:{ip}"
    for kind, limiter, key in (("login_email", limits.login_email, email_key), ("login_ip", limits.login_ip, ip_key)):
        decision = limiter.check(key)
        if not decision.allowed:
            log_rejection(kind, user_id=user.user_id, retry_after=decision.retry_after)
            raise rate_limit_error(429, "auth_rate_limited", LIMITED_MESSAGE, decision.retry_after)

    is_valid, _ = verify_password(data.password.get_secret_value(), user.password_hash)
    if not is_valid:
        limits.login_email.record(email_key)
        limits.login_ip.record(ip_key)
        raise AppError(403, "password_incorrect", "Mật khẩu không đúng.")

    delete_account(session, user)
    limits.login_email.reset(email_key)
    resp = Response(status_code=status.HTTP_204_NO_CONTENT)
    resp.delete_cookie(SESSION_COOKIE, path="/")
    resp.delete_cookie(CSRF_COOKIE, path="/")
    return resp
