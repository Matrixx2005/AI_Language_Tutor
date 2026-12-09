"""Kiểm thử Backend Tuần 11: hồ sơ bạn đồng hành (GET /me, PATCH /me/buddy, PII, CSRF, rate limit, cô lập)."""
from __future__ import annotations

from app.core.csrf import CSRF_COOKIE, CSRF_HEADER


def test_buddy_defaults_valid_update_and_user_isolation(client, register_and_login):
    headers_a = register_and_login("buddy_a@example.com")
    headers_b = register_and_login("buddy_b@example.com")

    # 1) Giá trị mặc định ở GET /me và GET /profile/me
    me = client.get("/api/v1/me", headers=headers_a)
    assert me.status_code == 200
    body = me.json()
    assert body["buddy_kind"] == "dino"
    assert body["buddy_color"] == "cam"
    assert body["buddy_name"] == "Bé Mèo"

    # 2) Cập nhật hợp lệ (có cắt khoảng trắng & loại ký tự điều khiển)
    upd = client.patch(
        "/api/v1/me/buddy",
        headers=headers_a,
        json={"buddy_kind": "bunny", "buddy_color": "hong", "buddy_name": "  Thỏ \x07Bông  "},
    )
    assert upd.status_code == 200
    ub = upd.json()
    assert ub["buddy_kind"] == "bunny"
    assert ub["buddy_color"] == "hong"
    assert ub["buddy_name"] == "Thỏ Bông"

    # 3) Tên rỗng → quay về tên mặc định theo nhân vật
    upd2 = client.patch(
        "/api/v1/me/buddy",
        headers=headers_a,
        json={"buddy_kind": "turtle", "buddy_color": "xanh_la", "buddy_name": "   "},
    )
    assert upd2.status_code == 200
    assert upd2.json()["buddy_name"] == "Rùa Bảo"

    # 4) Người A sửa không ảnh hưởng người B
    me_b = client.get("/api/v1/me", headers=headers_b).json()
    assert me_b["buddy_kind"] == "dino"
    assert me_b["buddy_color"] == "cam"
    assert me_b["buddy_name"] == "Bé Mèo"


def test_buddy_validation_enum_extra_length_and_pii_block(client, register_and_login):
    headers = register_and_login("buddy_val@example.com")

    # Enum nhân vật sai → 422
    assert client.patch(
        "/api/v1/me/buddy",
        headers=headers,
        json={"buddy_kind": "lego_man", "buddy_color": "cam", "buddy_name": "Bé Mèo"},
    ).status_code == 422

    # Enum màu sai → 422
    assert client.patch(
        "/api/v1/me/buddy",
        headers=headers,
        json={"buddy_kind": "dino", "buddy_color": "den", "buddy_name": "Bé Mèo"},
    ).status_code == 422

    # Trường lạ (extra="forbid") → 422
    assert client.patch(
        "/api/v1/me/buddy",
        headers=headers,
        json={"buddy_kind": "dino", "buddy_color": "cam", "buddy_name": "Bé Mèo", "is_admin": True},
    ).status_code == 422

    # Tên quá 14 ký tự → 422
    assert client.patch(
        "/api/v1/me/buddy",
        headers=headers,
        json={"buddy_kind": "dino", "buddy_color": "cam", "buddy_name": "123456789012345"},
    ).status_code == 422

    # Tên chứa số điện thoại → 422 và KHÔNG lưu
    r_phone = client.patch(
        "/api/v1/me/buddy",
        headers=headers,
        json={"buddy_kind": "turtle", "buddy_color": "vang", "buddy_name": "0912345678"},
    )
    assert r_phone.status_code == 422

    # Tên chứa email → 422 và KHÔNG lưu
    r_email = client.patch(
        "/api/v1/me/buddy",
        headers=headers,
        json={"buddy_kind": "turtle", "buddy_color": "vang", "buddy_name": "a@b.co"},
    )
    assert r_email.status_code == 422

    # Xác nhận dữ liệu cũ không bị ghi đè
    me = client.get("/api/v1/me", headers=headers).json()
    assert me["buddy_kind"] == "dino"
    assert me["buddy_name"] == "Bé Mèo"


def test_buddy_csrf_required_with_cookie_auth(client):
    # Đăng ký + đăng nhập bằng cookie (không gửi Bearer header)
    client.post(
        "/api/v1/auth/register",
        json={"email": "buddy_csrf@example.com", "password": "mat-khau-an-toan", "age_group": "child"},
    )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "buddy_csrf@example.com", "password": "mat-khau-an-toan"},
    )
    assert login.status_code == 200
    csrf_token = client.cookies.get(CSRF_COOKIE)
    assert csrf_token

    # Thiếu header CSRF → 403
    r_no_csrf = client.patch(
        "/api/v1/me/buddy",
        json={"buddy_kind": "bunny", "buddy_color": "tim", "buddy_name": "Bông"},
    )
    assert r_no_csrf.status_code == 403

    # Đủ header CSRF → 200
    r_ok = client.patch(
        "/api/v1/me/buddy",
        headers={CSRF_HEADER: csrf_token},
        json={"buddy_kind": "bunny", "buddy_color": "tim", "buddy_name": "Bông"},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["buddy_name"] == "Bông"


def test_buddy_rate_limit_20_per_hour(client, register_and_login):
    headers = register_and_login("buddy_rl@example.com")
    for i in range(20):
        r = client.patch(
            "/api/v1/me/buddy",
            headers=headers,
            json={"buddy_kind": "dino", "buddy_color": "cam", "buddy_name": f"Meo {i}"},
        )
        assert r.status_code == 200
    r_21 = client.patch(
        "/api/v1/me/buddy",
        headers=headers,
        json={"buddy_kind": "dino", "buddy_color": "cam", "buddy_name": "Meo 21"},
    )
    assert r_21.status_code == 429


def test_legacy_account_without_explicit_buddy_gets_defaults_from_get_me(client, register_and_login, db_session):
    """Tài khoản cũ sau migration luôn nhận đủ 3 trường bạn đồng hành mặc định qua GET /me."""
    from sqlalchemy import select
    from app.models.learner_profile import LearnerProfile
    from app.models.user import User

    headers = register_and_login("legacy_buddy@example.com")
    user = db_session.scalar(select(User).where(User.email == "legacy_buddy@example.com"))
    profile = db_session.scalar(select(LearnerProfile).where(LearnerProfile.user_id == user.user_id))
    assert profile is not None
    assert profile.buddy_kind == "dino"
    assert profile.buddy_color == "cam"
    assert profile.buddy_name == "Bé Mèo"

    me = client.get("/api/v1/me", headers=headers)
    assert me.status_code == 200
    body = me.json()
    assert body["buddy_kind"] == "dino"
    assert body["buddy_color"] == "cam"
    assert body["buddy_name"] == "Bé Mèo"

