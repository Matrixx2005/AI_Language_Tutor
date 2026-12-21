"""Điểm vào FastAPI. Chạy từ thư mục gốc dự án:

    uvicorn app.main:app --app-dir backend --reload --reload-dir backend

`--reload-dir backend`: chỉ theo dõi code backend (không theo dõi .venv, data, docs).
"""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from app.api import health
from app.api.router import api_router
from app.core.config import get_settings
from app.core.csrf import CSRF_COOKIE, CSRF_HEADER, SESSION_COOKIE, verify_csrf
from app.core.errors import error_body, register_error_handlers
from app.core.limits import AppLimits
from app.core.log_config import configure_logging
from app.core.startup import check_multi_worker_guard, check_production_llm_cap, check_schema_revision
from app.i18n import UI_LANGUAGE_HEADER, localize, set_ui_language, translate_body


async def _to_english_response(path: str, response: Response) -> Response:
    """Dịch thân JSON, giữ nguyên mã trạng thái và mọi tiêu đề (kể cả nhiều Set-Cookie)."""
    body = b"".join([chunk async for chunk in response.body_iterator])
    out = Response(translate_body(path, body), status_code=response.status_code)
    out.raw_headers = [h for h in response.raw_headers if h[0].lower() != b"content-length"] + [
        (b"content-length", str(len(out.body)).encode("ascii"))
    ]
    out.background = response.background
    return out


def create_app() -> FastAPI:
    configure_logging()
    settings = get_settings()
    # Thiếu JWT_SECRET thì dừng ngay khi khởi động, không chạy với secret rỗng/yếu.
    settings.require_jwt_secret()
    check_multi_worker_guard(settings)
    check_production_llm_cap(settings)
    check_schema_revision(settings)  # Sau sự cố Tuần 15: báo rõ khi DB chưa `alembic upgrade head`

    # Production: tắt trang tài liệu API (/docs, /redoc, /openapi.json) để không lộ danh sách endpoint (sau đăng ký).
    hide_docs = settings.environment == "production"
    app = FastAPI(
        title=settings.app_name,
        docs_url=None if hide_docs else "/docs",
        redoc_url=None if hide_docs else "/redoc",
        openapi_url=None if hide_docs else "/openapi.json",
    )
    # Bộ giới hạn tần suất của app này (trong bộ nhớ, một tiến trình). Xem app/core/limits.py.
    app.state.limits = AppLimits(settings)
    # CORS chỉ cho origin cụ thể: CORS_ORIGINS trong .env, hoặc Vite dev khi development.
    cors_origins = settings.effective_cors_origins()
    if cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cors_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", CSRF_HEADER, UI_LANGUAGE_HEADER],
            # Retry-After không thuộc nhóm header "an toàn" của CORS: phải expose thì JavaScript khác
            # origin (Vite :5173 → API :8000) mới đọc được số giây chờ khi bị 429.
            expose_headers=["Retry-After"],
        )
    register_error_handlers(app)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        """Tuần 7B (B5) + Tuần 8 (A4): kiểm tra CSRF cho phiên cookie HttpOnly và gắn tiêu đề bảo mật."""
        # Ngôn ngữ giao diện của request này; contextvar đi theo cả các hàm chạy trong threadpool.
        english = set_ui_language(request.headers.get(UI_LANGUAGE_HEADER)) == "en"
        has_cookie = bool(request.cookies.get(SESSION_COOKIE))
        has_bearer = request.headers.get("authorization", "").lower().startswith("bearer ")
        if not verify_csrf(
            request.method,
            request.url.path,
            has_session_cookie=has_cookie,
            has_bearer=has_bearer,
            cookie_csrf=request.cookies.get(CSRF_COOKIE),
            header_csrf=request.headers.get(CSRF_HEADER),
        ):
            return JSONResponse(
                error_body("csrf_failed", localize("Phiên làm việc không hợp lệ (CSRF). Vui lòng tải lại trang.")),
                status_code=403,
            )
        response = await call_next(request)
        if english and response.headers.get("content-type", "").startswith("application/json"):
            response = await _to_english_response(request.url.path, response)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Cross-Origin-Resource-Policy", "same-site")
        if not request.url.path.startswith(("/docs", "/redoc")):
            response.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")  # dữ liệu cá nhân: không lưu ở cache trung gian
        return response
    app.include_router(health.router)
    app.include_router(api_router)
    return app


app = create_app()
