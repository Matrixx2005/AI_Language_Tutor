"""scripts/create_admin.py: tạo tài khoản trong cửa sổ lệnh."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

from sqlalchemy import func, select

from app.models import User

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
ca = importlib.import_module("create_admin")

PASSWORD = "mat-khau-thu-123"


def _run(session, email, passwords=(), answer="c"):
    queue = iter(passwords)
    return ca.ensure_account(session, email, ask=lambda _: answer, ask_password=lambda _: next(queue))


def _count(session):
    return session.scalar(select(func.count()).select_from(User))


def test_new_account_can_log_in_and_password_is_not_printed(client, db_session, capsys):
    assert _run(db_session, "  Admin.New@Example.com ", [PASSWORD, PASSWORD]) == 0
    assert PASSWORD not in capsys.readouterr().out
    user = db_session.scalar(select(User).where(User.email == "admin.new@example.com"))
    assert user.profile.age_group == "adult"
    response = client.post("/api/v1/auth/login", json={"email": "admin.new@example.com", "password": PASSWORD})
    assert response.status_code == 200


def test_existing_account_is_left_alone(db_session):
    _run(db_session, "admin.new@example.com", [PASSWORD, PASSWORD])
    before = db_session.scalar(select(User.password_hash).where(User.email == "admin.new@example.com"))
    assert _run(db_session, "ADMIN.NEW@example.com") == 0  # không hỏi mật khẩu
    assert db_session.scalar(select(User.password_hash).where(User.email == "admin.new@example.com")) == before


def test_bad_passwords_are_asked_again(db_session, capsys):
    email = "admin.new@example.com"
    assert _run(db_session, email, ["ngan", email, PASSWORD, "khac-nhau-123", PASSWORD, PASSWORD]) == 0
    out = capsys.readouterr().out
    assert "từ 8 đến 128" in out and "trùng với email" in out and "không giống nhau" in out


def test_declined_invalid_email_or_too_many_tries_create_nothing(db_session):
    before = _count(db_session)
    assert _run(db_session, "admin.new@example.com", answer="k") == 1
    assert _run(db_session, "khong-phai-email", [PASSWORD]) == 1
    assert _run(db_session, "admin.new@example.com", ["ngan"] * ca.PASSWORD_TRIES) == 1
    assert _count(db_session) == before
