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


def test_production_gemini_requires_positive_daily_cap():
    prod_zero = Settings(environment="production", llm_provider="gemini", llm_global_per_day=0)
    with pytest.raises(RuntimeError, match="LLM_GLOBAL_PER_DAY"):
        from app.core.startup import check_production_llm_cap
        check_production_llm_cap(prod_zero)

    # Production + gemini + hạn mức > 0 → cho phép
    from app.core.startup import check_production_llm_cap
    check_production_llm_cap(Settings(environment="production", llm_provider="gemini", llm_global_per_day=180))
    # Production + fake + hạn mức 0 → cho phép
    check_production_llm_cap(Settings(environment="production", llm_provider="fake", llm_global_per_day=0))
    # Development + gemini + hạn mức 0 → cho phép
    check_production_llm_cap(Settings(environment="development", llm_provider="gemini", llm_global_per_day=0))


def test_login_omits_access_token_in_production_body_but_sets_httponly_cookie(client, monkeypatch):
    from app.core.config import get_settings

    # Đăng ký ở dev rồi đăng nhập khi ENVIRONMENT=production
    assert client.post(
        "/api/v1/auth/register",
        json={"email": "prod_login@example.com", "password": "mat-khau-an-toan", "age_group": "adult"},
    ).status_code == 201

    settings = get_settings()
    monkeypatch.setattr(settings, "environment", "production")
    r_prod = client.post(
        "/api/v1/auth/login",
        json={"email": "prod_login@example.com", "password": "mat-khau-an-toan"},
    )
    assert r_prod.status_code == 200
    assert "access_token" not in r_prod.json()
    assert r_prod.json()["expires_in"] > 0
    raw_cookies = [v for k, v in r_prod.headers.multi_items() if k.lower() == "set-cookie"]
    assert any(c.lower().startswith("alt_session=") and "httponly" in c.lower() for c in raw_cookies)
    assert any(c.lower().startswith("alt_csrf=") for c in raw_cookies)
