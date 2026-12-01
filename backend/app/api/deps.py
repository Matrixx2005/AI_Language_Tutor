"""Dependency dùng chung cho route: session DB và người dùng hiện tại (từ Bearer token)."""
from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.csrf import SESSION_COOKIE
from app.core.errors import AppError
from app.core.limits import AppLimits, get_limits
from app.core.security import InvalidTokenError, TokenExpiredError, decode_access_token
from app.db.session import get_db
from app.llm import get_llm_service
from app.llm.errors import LLMConfigError
from app.llm.service import LLMService
from app.models import User

DbSession = Annotated[Session, Depends(get_db)]

# auto_error=False: tự trả 401 theo định dạng lỗi chung thay vì 403 mặc định.
_bearer = HTTPBearer(auto_error=False, description="Access token từ /api/v1/auth/login")
_WWW_AUTHENTICATE = {"WWW-Authenticate": "Bearer"}


def _unauthorized(code: str, message: str) -> AppError:
    return AppError(401, code, message, headers=_WWW_AUTHENTICATE)


def get_current_user(
    request: Request,
    session: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    raw_token = credentials.credentials if credentials is not None else request.cookies.get(SESSION_COOKIE)
    if not raw_token:
        raise _unauthorized("not_authenticated", "Bạn cần đăng nhập.")
    try:
        user_id = decode_access_token(raw_token)
    except TokenExpiredError:
        raise _unauthorized("token_expired", "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.") from None
    except InvalidTokenError:
        raise _unauthorized("invalid_token", "Phiên đăng nhập không hợp lệ.") from None

    user = session.get(User, user_id)
    if user is None:  # token hợp lệ nhưng tài khoản không còn
        raise _unauthorized("invalid_token", "Phiên đăng nhập không hợp lệ.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_llm() -> LLMService:
    """LLM dùng cho request. Test thay bằng FakeLLM qua dependency_overrides."""
    try:
        return get_llm_service()
    except LLMConfigError:
        raise AppError(503, "llm_not_configured", "Gia sư AI chưa được cấu hình trên máy chủ.") from None


LLM = Annotated[LLMService, Depends(get_llm)]


def get_retriever_for():
    """Hàm mode → Retriever. Dựng LƯỜI (model/Qdrant chỉ tải khi thật sự dùng RAG). Test thay qua
    dependency_overrides bằng bản dùng Qdrant :memory: và bộ nhúng giả."""
    from app.retrieval.service import build_retriever

    return build_retriever


RetrieverFor = Annotated[object, Depends(get_retriever_for)]
Limits = Annotated[AppLimits, Depends(get_limits)]
