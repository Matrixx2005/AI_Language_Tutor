"""Tuần 9 (vá sau 2): kiểm thử chặn multi-worker ở production (WEB_CONCURRENCY & --workers)."""
from __future__ import annotations

import logging

import pytest

from app.core.config import Settings
from app.core.startup import check_multi_worker_guard, detect_worker_count


def test_detect_worker_count_from_env_and_argv():
    assert detect_worker_count(env={}, argv=["uvicorn"]) == 1
    assert detect_worker_count(env={"WEB_CONCURRENCY": "4"}, argv=["uvicorn"]) == 4
    assert detect_worker_count(env={}, argv=["uvicorn", "--workers", "3"]) == 3
    assert detect_worker_count(env={}, argv=["uvicorn", "--workers=2"]) == 2
    assert detect_worker_count(env={"WEB_CONCURRENCY": "2"}, argv=["uvicorn", "-w", "5"]) == 5


def test_multi_worker_warns_in_dev_and_blocks_in_production_unless_allowed(caplog):
    dev_settings = Settings(environment="development", allow_multi_worker=False)
    with caplog.at_level(logging.WARNING):
        assert check_multi_worker_guard(dev_settings, env={"WEB_CONCURRENCY": "2"}, argv=[]) == 2
    assert "multi_worker_warning" in caplog.text

    prod_settings = Settings(environment="production", allow_multi_worker=False)
    with pytest.raises(RuntimeError, match="Từ chối khởi động ở ENVIRONMENT=production"):
        check_multi_worker_guard(prod_settings, env={"WEB_CONCURRENCY": "2"}, argv=[])
    with pytest.raises(RuntimeError, match="Từ chối khởi động ở ENVIRONMENT=production"):
        check_multi_worker_guard(prod_settings, env={}, argv=["uvicorn", "--workers", "2"])

    # Khi 1 worker hoặc ALLOW_MULTI_WORKER=true → cho phép khởi động
    assert check_multi_worker_guard(prod_settings, env={"WEB_CONCURRENCY": "1"}, argv=[]) == 1
    prod_allowed = Settings(environment="production", allow_multi_worker=True)
    assert check_multi_worker_guard(prod_allowed, env={"WEB_CONCURRENCY": "4"}, argv=[]) == 4
