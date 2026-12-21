"""Tuần 9 (vá sau 2 & 3): kiểm tra an toàn khi khởi động backend (multi-worker & hạn mức Gemini production)."""
from __future__ import annotations

import logging
import os
import sys
from collections.abc import Mapping, Sequence

from app.core.config import Settings

logger = logging.getLogger("app.startup")


def detect_worker_count(
    env: Mapping[str, str] | None = None,
    argv: Sequence[str] | None = None,
) -> int:
    """Đọc số worker từ biến môi trường WEB_CONCURRENCY và tham số dòng lệnh --workers / -w."""
    source_env = os.environ if env is None else env
    source_argv = sys.argv if argv is None else argv
    workers = 1

    raw_env = (source_env.get("WEB_CONCURRENCY") or "").strip()
    if raw_env:
        try:
            workers = max(workers, int(raw_env))
        except ValueError:
            pass

    args = list(source_argv)
    for idx, arg in enumerate(args):
        val: str | None = None
        if arg.startswith("--workers="):
            val = arg.split("=", 1)[1]
        elif arg in ("--workers", "-w") and idx + 1 < len(args):
            val = args[idx + 1]
        if val is not None:
            try:
                workers = max(workers, int(val))
            except ValueError:
                pass
    return workers


def check_multi_worker_guard(
    settings: Settings,
    *,
    env: Mapping[str, str] | None = None,
    argv: Sequence[str] | None = None,
) -> int:
    """Kiểm tra A6/R6: cảnh báo khi > 1 worker; ở production từ chối khởi động trừ khi ALLOW_MULTI_WORKER=true."""
    workers = detect_worker_count(env=env, argv=argv)
    if workers > 1:
        logger.warning(
            "startup multi_worker_warning workers=%d environment=%s: "
            "giới hạn tốc độ nằm trong bộ nhớ 1 tiến trình, chạy nhiều worker sẽ làm chia nhỏ ngưỡng chặn.",
            workers,
            settings.environment,
        )
        if settings.environment == "production" and not settings.allow_multi_worker:
            raise RuntimeError(
                f"Từ chối khởi động ở ENVIRONMENT=production với {workers} worker vì giới hạn tốc độ nằm trong "
                "bộ nhớ 1 tiến trình. Hãy chạy với --workers 1 (WEB_CONCURRENCY=1) hoặc đặt ALLOW_MULTI_WORKER=true "
                "nếu đã có bộ giới hạn tập trung (Redis/proxy)."
            )
    return workers


def check_production_llm_cap(settings: Settings) -> None:
    """Tuần 9 (vá sau 3): ở production, cấm chạy LLM_PROVIDER=gemini nếu LLM_GLOBAL_PER_DAY <= 0 hoặc thiếu."""
    if settings.environment == "production" and settings.llm_provider.strip().lower() == "gemini":
        if not settings.llm_global_per_day or settings.llm_global_per_day <= 0:
            raise RuntimeError(
                "Từ chối khởi động production với LLM_PROVIDER=gemini khi LLM_GLOBAL_PER_DAY=0 hoặc chưa đặt. "
                "Hãy đặt hạn mức ngày thấp (ví dụ LLM_GLOBAL_PER_DAY=180) trong .env.production để tránh cháy hạn mức."
            )


_SCHEMA_CHECKED = False


def schema_revision_status(db_revisions: set[str], head_revisions: set[str]) -> str:
    """Hàm thuần: 'ok' khi DB đang ở đúng đầu chuỗi migration; 'missing' khi DB chưa có bảng alembic_version
    (chưa migrate); 'outdated' khi DB khác đầu chuỗi (thường là chưa chạy `alembic upgrade head`)."""
    if not db_revisions:
        return "missing"
    return "ok" if db_revisions == head_revisions else "outdated"


def check_schema_revision(settings: Settings, engine=None, alembic_ini: str | None = None) -> str | None:
    """Sau sự cố Tuần 15 (mã mới chạy trên DB chưa `alembic upgrade head` → UndefinedColumn khi nộp bài):
    so phiên bản DB với đầu chuỗi migration khi khởi động. Chỉ ĐỌC. Ghi lỗi rõ ràng; ở production thì từ chối khởi động.
    DB không kết nối được → chỉ cảnh báo (backend vẫn khởi động lười như trước). Mỗi tiến trình kiểm một lần."""
    global _SCHEMA_CHECKED
    if _SCHEMA_CHECKED and engine is None:
        return None
    _SCHEMA_CHECKED = True
    try:
        from pathlib import Path

        from alembic.config import Config
        from alembic.script import ScriptDirectory
        from sqlalchemy import text

        from app.db.session import get_engine

        ini = alembic_ini or str(Path(__file__).resolve().parents[2] / "alembic.ini")
        heads = set(ScriptDirectory.from_config(Config(ini)).get_heads())
        with (engine or get_engine()).connect() as conn:
            exists = conn.execute(text("SELECT to_regclass('public.alembic_version')")).scalar()
            current = {r[0] for r in conn.execute(text("SELECT version_num FROM alembic_version"))} if exists else set()
    except Exception as exc:  # DB chưa chạy / thiếu alembic: không chặn khởi động lười
        logger.warning("startup schema_check_skipped error=%s", type(exc).__name__)
        return None
    status = schema_revision_status(current, heads)
    if status != "ok":
        # Thông báo cho người vận hành (log + RuntimeError), không gửi cho người học.
        logger.error("startup schema_mismatch status=%s db=%s head=%s — chạy `alembic upgrade head` (sao lưu trước) rồi khởi động lại",
                     status, sorted(current) or "chưa migrate", sorted(heads))
        if settings.environment == "production":
            raise RuntimeError(f"Từ chối khởi động production: cấu trúc DB ({status}) không khớp mã: DB ở "
                               f"{sorted(current) or 'chưa migrate'}, mã cần {sorted(heads)}. "
                               "Chạy `alembic upgrade head` (sao lưu trước) rồi khởi động lại.")
    return status
