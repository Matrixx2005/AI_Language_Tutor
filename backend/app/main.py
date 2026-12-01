"""Điểm vào FastAPI. Chạy từ thư mục gốc dự án:

    uvicorn app.main:app --app-dir backend --reload --reload-dir backend

`--reload-dir backend`: chỉ theo dõi code backend (không theo dõi .venv, data, docs).
"""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api import health
from app.api.router import api_router
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.limits import AppLimits
from app.core.log_config import configure_logging


def create_app() -> FastAPI:
    configure_logging()
    settings = get_settings()
    # Thiếu JWT_SECRET thì dừng ngay khi khởi động, không chạy với secret rỗng/yếu.
    settings.require_jwt_secret()

    app = FastAPI(title=settings.app_name)
    # Bộ giới hạn tần suất của app này (trong bộ nhớ, một tiến trình). Xem app/core/limits.py.
    app.state.limits = AppLimits(settings)
    # CORS chỉ cho origin cụ thể: CORS_ORIGINS trong .env, hoặc Vite dev khi development.
    cors_origins = settings.effective_cors_origins()
    if cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cors_origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type"],
            # Retry-After không thuộc nhóm header "an toàn" của CORS: phải expose thì JavaScript khác
            # origin (Vite :5173 → API :8000) mới đọc được số giây chờ khi bị 429.
            expose_headers=["Retry-After"],
        )
    register_error_handlers(app)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        """Tuần 7B (B5): tiêu đề bảo mật cho mọi phản hồi. API chỉ trả JSON nên CSP chặn mọi tài nguyên; riêng trang
        /docs, /redoc (Swagger dùng script từ CDN) không đặt CSP. Không đặt HSTS ở đây (do proxy HTTPS khi triển khai, Tuần 8)."""
        response = await call_next(request)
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
