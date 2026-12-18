"""Trạng thái hệ thống cho bảng điều khiển (Streamlit, Tuần 5A). Chỉ thông tin KHÔNG bí mật:
nhà cung cấp LLM (fake|gemini), chế độ RAG, các giới hạn đang áp dụng, DB/Qdrant có hoạt động không.
Không bao giờ trả key, mật khẩu, JWT secret, chuỗi kết nối hay URL nội bộ."""
from __future__ import annotations

import urllib.request

from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import DbSession
from app.core import limits as limits_module
from app.core.config import get_settings
from app.core.limits import local_day_bounds
from app.llm.providers import PROVIDERS
from app.llm.usage import llm_calls_between

router = APIRouter(prefix="/system", tags=["system"])


def _qdrant_ok(url: str, timeout: float = 2.0) -> bool:
    try:
        with urllib.request.urlopen(f"{url.rstrip('/')}/readyz", timeout=timeout) as response:  # noqa: S310 (URL cấu hình nội bộ)
            return response.status == 200
    except Exception:
        return False


@router.get("/status")
def system_status(db: DbSession) -> dict:
    settings = get_settings()
    llm_calls_today = None
    try:
        db.execute(text("SELECT 1"))
        database = "ok"
        start, end = local_day_bounds(limits_module.utcnow(), settings.user_timezone)
        llm_calls_today = llm_calls_between(db, start, end)  # C0.1: mọi lời gọi LLM thật hôm nay
    except Exception:
        database = "error"
    rag_used = settings.rag_mode != "llm_only"
    return {
        # Chỉ trả tên đã biết: nếu dán nhầm key vào LLM_PROVIDER thì không để lộ ra đây.
        "llm_provider": settings.llm_provider if settings.llm_provider.strip().lower() in PROVIDERS else "invalid",
        "rag_mode": settings.rag_mode,
        "rag_top_k": settings.rag_top_k,
        "llm_calls_today": llm_calls_today,
        "database": database,
        "qdrant": "ok" if _qdrant_ok(settings.qdrant_url) else ("error" if rag_used else "unavailable"),
        "invite_required": settings.invite_required,
        "data_retention_days": settings.data_retention_days,
        # Tuần 13 (sau đăng ký): cờ tính năng công khai để giao diện hiện/ẩn mục menu (không chứa bí mật).
        "features": {
            "teacher": settings.teacher_enabled,
            "weakness_report": settings.weakness_report_enabled,
            "weekly_letter": settings.weekly_letter_enabled,
        },
        "limits": {
            "chat_max_message_chars": settings.chat_max_message_chars,
            "chat_user_per_minute": settings.chat_user_per_minute,
            "chat_user_per_day": settings.chat_user_per_day,
            "llm_global_per_minute": settings.llm_global_per_minute,
            "llm_global_per_day": settings.llm_global_per_day,
            "auth_login_fails_per_email": settings.auth_login_fails_per_email,
            "auth_login_window_seconds": settings.auth_login_window_seconds,
        },
    }
