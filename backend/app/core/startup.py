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
