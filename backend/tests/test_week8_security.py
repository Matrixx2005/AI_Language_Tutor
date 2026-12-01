"""Tuần 8 (A2, A4, A5, B3'): unit test thuần (không cần DB/Docker/mạng) cho CSRF, giới hạn sinh lại, mã mời, và route export/logout."""
from app.api.routes.auth import is_valid_invite_code
from app.core.csrf import CSRF_COOKIE, CSRF_HEADER, SESSION_COOKIE, new_csrf_token, verify_csrf
from app.llm.safety import should_regenerate
from app.main import create_app


def test_csrf_verification_rules():
    token = new_csrf_token()
    assert len(token) >= 32
    assert verify_csrf("GET", "/api/v1/profile/me", has_session_cookie=True, has_bearer=False, cookie_csrf=token, header_csrf=None) is True
    assert verify_csrf("POST", "/api/v1/auth/login", has_session_cookie=True, has_bearer=False, cookie_csrf=token, header_csrf=None) is True
    assert verify_csrf("POST", "/api/v1/auth/register", has_session_cookie=True, has_bearer=False, cookie_csrf=token, header_csrf=None) is True
    assert verify_csrf("POST", "/api/v1/account/delete", has_session_cookie=True, has_bearer=True, cookie_csrf=token, header_csrf=None) is True
    assert verify_csrf("POST", "/api/v1/account/delete", has_session_cookie=True, has_bearer=False, cookie_csrf=token, header_csrf=None) is False
    assert verify_csrf("PATCH", "/api/v1/profile/me", has_session_cookie=True, has_bearer=False, cookie_csrf=token, header_csrf="wrong") is False
    assert verify_csrf("POST", "/api/v1/account/delete", has_session_cookie=True, has_bearer=False, cookie_csrf=token, header_csrf=token) is True
    assert SESSION_COOKIE == "alt_session" and CSRF_COOKIE == "alt_csrf" and CSRF_HEADER == "X-CSRF-Token"


def test_should_regenerate_respects_max_limit():
    assert should_regenerate(truncated=True, rag_has_docs=True, valid_citations=0, regen_count=0, max_regenerations=0) is False
    assert should_regenerate(truncated=True, rag_has_docs=False, valid_citations=0, regen_count=0, max_regenerations=1) is True
    assert should_regenerate(truncated=True, rag_has_docs=False, valid_citations=0, regen_count=1, max_regenerations=1) is False
    assert should_regenerate(truncated=False, rag_has_docs=True, valid_citations=0, regen_count=0, max_regenerations=1) is True
    assert should_regenerate(truncated=False, rag_has_docs=True, valid_citations=1, regen_count=0, max_regenerations=1) is False


def test_invite_code_validation():
    codes = "DEMO-2026, PILOT-01 ,  ALPHA "
    assert is_valid_invite_code("DEMO-2026", codes) is True
    assert is_valid_invite_code(" PILOT-01 ", codes) is True
    assert is_valid_invite_code("WRONG", codes) is False
    assert is_valid_invite_code("", codes) is False
    assert is_valid_invite_code(None, codes) is False
    assert is_valid_invite_code("DEMO-2026", "") is False


def test_week8_routes_registered_in_openapi():
    paths = create_app().openapi()["paths"]
    assert "/api/v1/auth/logout" in paths and "post" in paths["/api/v1/auth/logout"]
    assert "/api/v1/account/export" in paths and "get" in paths["/api/v1/account/export"]
    assert "/api/v1/account/delete" in paths and "post" in paths["/api/v1/account/delete"]


def test_placement_rate_limiter_blocks_after_cap():
    from app.core.config import Settings
    from app.core.limits import AppLimits

    limits = AppLimits(Settings(_env_file=None, jwt_secret="x" * 32, placement_per_minute=2), clock=lambda: 100.0)
    assert limits.placement_minute.hit("u1").allowed is True
    assert limits.placement_minute.hit("u1").allowed is True
    blocked = limits.placement_minute.hit("u1")
    assert blocked.allowed is False and blocked.retry_after and blocked.retry_after > 0
