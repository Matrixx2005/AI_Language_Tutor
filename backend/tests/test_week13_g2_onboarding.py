"""Tuần 13 – Lượt 4 (G2): bắt buộc chọn nhóm tuổi tường minh khi đăng ký, không mặc định ngầm."""
from __future__ import annotations

import importlib
import sys
import uuid

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT
from app.models import User
from app.schemas.auth import RegisterRequest

REGISTER = "/api/v1/auth/register"
LOGIN = "/api/v1/auth/login"
PROFILE_ME = "/api/v1/profile/me"
PASSWORD = "mat-khau-an-toan-g2"

SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


def test_register_missing_age_group_returns_422_and_creates_no_user(client, db_session):
    email = f"missing-age-{uuid.uuid4().hex[:8]}@example.com"
    r = client.post(REGISTER, json={"email": email, "password": PASSWORD})
    assert r.status_code == 422
    err = r.json()["error"]
    assert err["code"] == "validation_error"
    assert any(d["field"] == "age_group" for d in err["details"])
    count = db_session.scalar(select(func.count()).select_from(User).where(User.email == email))
    assert count == 0


@pytest.mark.parametrize("bad_age", ["teen", "senior", "unknown", "", None, 12])
def test_register_invalid_age_group_returns_422_and_creates_no_user(client, db_session, bad_age):
    email = f"bad-age-{uuid.uuid4().hex[:8]}@example.com"
    r = client.post(REGISTER, json={"email": email, "password": PASSWORD, "age_group": bad_age})
    assert r.status_code == 422
    assert db_session.scalar(select(func.count()).select_from(User).where(User.email == email)) == 0


@pytest.mark.parametrize("age_group", ["adult", "child"])
def test_register_accepts_explicit_adult_and_child_and_profile_can_switch(client, age_group):
    email = f"ok-{age_group}-{uuid.uuid4().hex[:8]}@example.com"
    r = client.post(REGISTER, json={"email": email, "password": PASSWORD, "age_group": age_group})
    assert r.status_code == 201, r.text
    assert r.json()["age_group"] == age_group

    login = client.post(LOGIN, json={"email": email, "password": PASSWORD})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    me = client.get(PROFILE_ME, headers=headers)
    assert me.status_code == 200 and me.json()["age_group"] == age_group

    flipped = "child" if age_group == "adult" else "adult"
    patched = client.patch(PROFILE_ME, headers=headers, json={"age_group": flipped})
    assert patched.status_code == 200 and patched.json()["age_group"] == flipped


def test_seed_demo_learner_passes_explicit_age_group(monkeypatch, test_engine):
    seed_mod = importlib.import_module("seed_demo_learner")
    from app.services.account import delete_account

    seen_requests: list[RegisterRequest] = []
    real_register_user = __import__("app.services.auth", fromlist=["register_user"]).register_user

    def _spy_register_user(db, req: RegisterRequest, **kw):
        assert "age_group" in req.model_fields_set, "seed_demo_learner phải truyền tường minh age_group vào RegisterRequest"
        seen_requests.append(req)
        return real_register_user(db, req, **kw)

    monkeypatch.setattr("app.services.auth.register_user", _spy_register_user)
    monkeypatch.setenv(seed_mod.PASSWORD_ENV, "demo-seed-g2-pass")

    email = f"demo-g2-{uuid.uuid4().hex[:8]}@example.com"
    try:
        rc = seed_mod.main(["--target", "test", "--email", email, "--age", "adult"])
        assert rc == 0
        assert len(seen_requests) == 1 and seen_requests[0].age_group == "adult"
    finally:
        with Session(test_engine) as db:
            u = db.scalar(select(User).where(User.email == email))
            if u is not None:
                delete_account(db, u)


def test_schema_itself_rejects_other_age_groups():
    """Chặn ngay ở lược đồ, không chỉ dựa vào kiểm tra trong service (service chạy sau bước trừ lượt mã mời)."""
    for bad in ("teen", "", None):
        with pytest.raises(ValueError):
            RegisterRequest(email="a@example.com", password=PASSWORD, age_group=bad)
