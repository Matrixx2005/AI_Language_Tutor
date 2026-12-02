"""Tuần 9 (Sửa nhanh 2): kiểm thử chặt POST /api/v1/errors/from-analysis trên PostgreSQL thật.

Kiểm: schema extra='forbid', document_id > 80 ký tự, document_id lạ (không tạo ErrorEvent/TopicMastery),
error_type lạ, vượt giới hạn tần suất theo người dùng (30 lượt/giờ), và cô lập giữa 2 người dùng.
"""
from __future__ import annotations

from sqlalchemy import func, select

from app.core.rate_limit import SlidingWindowLimiter
from app.models import ErrorEvent, TopicMastery


def test_from_analysis_validates_schema_and_document_id_and_creates_no_garbage(client, register_and_login, db_session):
    headers = register_and_login()

    # 1) Thừa trường (extra='forbid') → 422
    r_extra = client.post(
        "/api/v1/errors/from-analysis",
        headers=headers,
        json={"error_type": "article", "document_id": None, "extra_field": "bad"},
    )
    assert r_extra.status_code == 422

    # 2) document_id > 80 ký tự → 422
    r_long = client.post(
        "/api/v1/errors/from-analysis",
        headers=headers,
        json={"error_type": "article", "document_id": "x" * 81},
    )
    assert r_long.status_code == 422

    # 3) error_type lạ → 422 invalid_error_type
    r_bad_err = client.post(
        "/api/v1/errors/from-analysis",
        headers=headers,
        json={"error_type": "not_in_taxonomy", "document_id": None},
    )
    assert r_bad_err.status_code == 422
    assert r_bad_err.json()["error"]["code"] == "invalid_error_type"

    # 4) document_id lạ (không thuộc corpus ngôn ngữ) → 422 invalid_document_id, KHÔNG tạo ErrorEvent hay TopicMastery
    r_bad_doc = client.post(
        "/api/v1/errors/from-analysis",
        headers=headers,
        json={"error_type": "article", "document_id": "gram-en-fake-nonexistent-999"},
    )
    assert r_bad_doc.status_code == 422
    assert r_bad_doc.json()["error"]["code"] == "invalid_document_id"
    assert db_session.scalar(select(func.count()).select_from(ErrorEvent)) == 0
    assert db_session.scalar(select(func.count()).select_from(TopicMastery)) == 0

    # 5) Hợp lệ (document_id có trong corpus) → 201 và lưu source='chat_analysis'
    r_ok = client.post(
        "/api/v1/errors/from-analysis",
        headers=headers,
        json={"error_type": "article", "document_id": "gram-en-a1-articles-003"},
    )
    assert r_ok.status_code == 201
    body = r_ok.json()
    assert body["source"] == "chat_analysis"
    assert body["error_type"] == "article"
    assert body["document_id"] == "gram-en-a1-articles-003"
    assert db_session.scalar(select(func.count()).select_from(ErrorEvent)) == 1
    assert db_session.scalar(select(func.count()).select_from(TopicMastery)) == 1


def test_from_analysis_enforces_per_user_rate_limit_and_isolation(client, register_and_login):
    headers_a = register_and_login("user_a_analysis@example.com")
    headers_b = register_and_login("user_b_analysis@example.com")

    # Đặt giới hạn nhỏ (2 lượt/giờ) trong app.state.limits để kiểm nhanh không cần gửi 31 request
    client.app.state.limits.analysis_error_hour = SlidingWindowLimiter(2, 3600)

    for _ in range(2):
        res = client.post(
            "/api/v1/errors/from-analysis",
            headers=headers_a,
            json={"error_type": "article", "document_id": None},
        )
        assert res.status_code == 201

    # Lượt thứ 3 của A → 429 analysis_error_rate_limited kèm Retry-After
    r_limited = client.post(
        "/api/v1/errors/from-analysis",
        headers=headers_a,
        json={"error_type": "article", "document_id": None},
    )
    assert r_limited.status_code == 429
    assert r_limited.json()["error"]["code"] == "analysis_error_rate_limited"
    assert "retry-after" in {k.lower() for k in r_limited.headers}

    # Người dùng B KHÔNG bị ảnh hưởng bởi giới hạn của A và KHÔNG thấy lỗi của A
    r_b_summary = client.get("/api/v1/errors/summary", headers=headers_b)
    assert r_b_summary.status_code == 200
    assert r_b_summary.json()["top_error_types"] == []

    r_b_save = client.post(
        "/api/v1/errors/from-analysis",
        headers=headers_b,
        json={"error_type": "tense_form", "document_id": None},
    )
    assert r_b_save.status_code == 201


def test_analysis_error_schema_and_document_id_pure_unit():
    """Test thuần (không cần DB): kiểm extra='forbid', max_length=80, và invalid_document_id không ghi gì vào DB."""
    import uuid
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    import pytest
    from pydantic import ValidationError

    from app.core.errors import AppError
    from app.schemas.exercise import AnalysisErrorCreate
    from app.services.learning import save_error_from_chat_analysis

    with pytest.raises(ValidationError):
        AnalysisErrorCreate(error_type="article", document_id="a" * 81)
    with pytest.raises(ValidationError):
        AnalysisErrorCreate(error_type="article", unexpected="x")

    db = MagicMock()
    user = SimpleNamespace(user_id=uuid.uuid4(), profile=SimpleNamespace(language_code="en"))
    with pytest.raises(AppError) as exc:
        save_error_from_chat_analysis(db, user, error_type="article", document_id="nonexistent-doc-id")
    assert exc.value.status_code == 422
    assert exc.value.code == "invalid_document_id"
    assert db.add.call_count == 0
    assert db.commit.call_count == 0
