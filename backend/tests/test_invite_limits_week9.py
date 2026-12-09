"""Tuần 9 (vá 1): kiểm thử mã mời giới hạn lượt dùng (DB nguyên tử, đua đồng thời, băm SHA-256, không hoàn lượt khi xóa)."""
from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import InviteCodeUsage, User
from app.services.invites import consume_invite_code, hash_invite_code, parse_invite_codes


def test_parse_invite_codes_supports_default_and_explicit_limits():
    assert parse_invite_codes("ALPHA, BETA:2 , GAMMA:10", default_max_uses=5) == [
        ("ALPHA", 5),
        ("BETA", 2),
        ("GAMMA", 10),
    ]
    assert parse_invite_codes("BAD:0, BAD2:abc, OK:1", default_max_uses=5) == [("OK", 1)]


def test_invite_limit_exhaustion_same_error_no_refund_and_hashed_storage(
    client, db_session, monkeypatch, caplog
):
    secret_code = "PILOT-SECRET-999"
    settings = get_settings()
    monkeypatch.setattr(settings, "invite_required", True)
    monkeypatch.setattr(settings, "invite_codes", f"{secret_code}:2")
    monkeypatch.setattr(settings, "invite_default_max_uses", 5)

    with caplog.at_level(logging.DEBUG):
        # 1) Mã sai → 403 invite_exhausted
        r_wrong = client.post(
            "/api/v1/auth/register",
            json={"email": "wrong1@example.com", "password": "mat-khau-an-toan", "age_group": "adult", "invite_code": "KHONG-TON-TAI"},
        )
        assert r_wrong.status_code == 403
        assert r_wrong.json()["error"]["code"] == "invite_exhausted"
        wrong_msg = r_wrong.json()["error"]["message"]

        # 2) Dùng đủ 2 lượt hợp lệ
        for i in (1, 2):
            r_ok = client.post(
                "/api/v1/auth/register",
                json={"email": f"inv_u{i}@example.com", "password": "mat-khau-an-toan", "age_group": "adult", "invite_code": secret_code},
            )
            assert r_ok.status_code == 201

        # 3) Lượt thứ 3 → 403 invite_exhausted với CÙNG thông điệp như mã sai (không lộ mã tồn tại)
        r_exhausted = client.post(
            "/api/v1/auth/register",
            json={"email": "inv_u3@example.com", "password": "mat-khau-an-toan", "age_group": "adult", "invite_code": secret_code},
        )
        assert r_exhausted.status_code == 403
        assert r_exhausted.json()["error"]["code"] == "invite_exhausted"
        assert r_exhausted.json()["error"]["message"] == wrong_msg

        # 4) Xóa tài khoản inv_u1 KHÔNG hoàn lượt mã mời
        login = client.post("/api/v1/auth/login", json={"email": "inv_u1@example.com", "password": "mat-khau-an-toan"})
        assert login.status_code == 200
        tok = login.json()["access_token"]
        del_r = client.post(
            "/api/v1/account/delete",
            headers={"Authorization": f"Bearer {tok}"},
            json={"password": "mat-khau-an-toan"},
        )
        assert del_r.status_code == 204

        r_after_del = client.post(
            "/api/v1/auth/register",
            json={"email": "inv_u4@example.com", "password": "mat-khau-an-toan", "age_group": "adult", "invite_code": secret_code},
        )
        assert r_after_del.status_code == 403
        assert r_after_del.json()["error"]["code"] == "invite_exhausted"

        # 5) DB chỉ lưu mã băm SHA-256 (không lưu plaintext), log không lộ plaintext
        rows = list(db_session.scalars(select(InviteCodeUsage)))
        assert len(rows) == 1
        assert rows[0].code_hash == hash_invite_code(secret_code)
        assert rows[0].uses_count == 2
        assert secret_code not in rows[0].code_hash
        assert secret_code not in repr(rows[0])
        assert secret_code not in caplog.text


def test_invite_consume_atomic_under_concurrent_race(db_session):
    """6 luồng đồng thời tiêu thụ cùng mã có max_uses=2 → đúng 2 luồng thành công, 4 luồng bị chặn."""
    engine = db_session.get_bind()
    code_hash = hash_invite_code("RACE-INVITE-CODE-2026")
    with Session(engine) as cleanup:
        cleanup.execute(delete(InviteCodeUsage).where(InviteCodeUsage.code_hash == code_hash))
        cleanup.commit()

    def attempt(_idx: int) -> bool:
        with Session(engine) as s:
            ok = consume_invite_code(s, code_hash, 2)
            s.commit()
            return ok

    try:
        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(attempt, range(6)))
        assert results.count(True) == 2
        assert results.count(False) == 4
    finally:
        with Session(engine) as cleanup:
            cleanup.execute(delete(InviteCodeUsage).where(InviteCodeUsage.code_hash == code_hash))
            cleanup.commit()
