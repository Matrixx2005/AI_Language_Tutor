"""Trang tài liệu API: mở khi development, tắt hẳn khi production (tối ưu giao diện mục 1d, sau đăng ký)."""
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

DOC_PATHS = ("/docs", "/redoc", "/openapi.json")


def _client(monkeypatch, environment: str) -> TestClient:
    settings = Settings(_env_file=None, environment=environment, jwt_secret="test-only-secret-that-is-at-least-32-bytes")
    monkeypatch.setattr("app.main.get_settings", lambda: settings)
    return TestClient(create_app())


def test_docs_open_in_development(monkeypatch: pytest.MonkeyPatch) -> None:
    with _client(monkeypatch, "development") as client:
        assert [client.get(p).status_code for p in DOC_PATHS] == [200, 200, 200]


def test_docs_hidden_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    with _client(monkeypatch, "production") as client:
        assert [client.get(p).status_code for p in DOC_PATHS] == [404, 404, 404]
        assert client.get("/health").status_code == 200  # app vẫn chạy bình thường
