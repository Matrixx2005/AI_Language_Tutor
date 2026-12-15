"""Tạo tài khoản web ngay trong cửa sổ lệnh (quan_ly_de.bat gọi script này qua start.ps1 -Admin).

  python scripts/create_admin.py ban@example.com

Email đã có tài khoản: không đổi gì. Chưa có: hỏi lại email, đặt mật khẩu (gõ không hiện chữ) rồi tạo tài khoản người lớn.
Đây là tài khoản học bình thường; quyền admin đến từ EXERCISE_ADMIN_EMAILS. Chạy trên máy chủ nên không cần mã mời.
Mật khẩu không nhận qua tham số, không in, không ghi log.
"""
from __future__ import annotations

import getpass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from pydantic import ValidationError  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.errors import AppError  # noqa: E402
from app.models import User  # noqa: E402
from app.schemas.auth import (  # noqa: E402
    PASSWORD_MAX_LENGTH,
    PASSWORD_MIN_LENGTH,
    RegisterRequest,
    normalize_email,
)
from app.services.auth import register_user  # noqa: E402

PASSWORD_TRIES = 5


def ensure_account(session: Session, raw_email: str, *, ask=input, ask_password=getpass.getpass) -> int:
    """Trả mã thoát: 0 = tài khoản dùng được, 1 = chưa tạo."""
    email = normalize_email(raw_email)
    if session.scalar(select(User.user_id).where(User.email == email)) is not None:
        print(f"{email} đã có tài khoản. Dùng mật khẩu cũ để đăng nhập.")
        return 0

    print(f"{email} chưa có tài khoản.")
    if ask("Tạo tài khoản mới với email này? (c/k): ").strip().lower() not in ("c", "y"):
        print("Chưa tạo tài khoản.")
        return 1

    print(f"Đặt mật khẩu từ {PASSWORD_MIN_LENGTH} đến {PASSWORD_MAX_LENGTH} ký tự. Khi gõ, màn hình không hiện chữ.")
    for _ in range(PASSWORD_TRIES):
        password = ask_password("Mật khẩu: ")
        try:
            data = RegisterRequest(email=email, password=password, age_group="adult")
        except ValidationError as exc:
            errors = exc.errors(include_input=False, include_url=False)
            if any(error["loc"][:1] == ("email",) for error in errors):
                print("Email không hợp lệ.")
                return 1
            print(errors[0]["msg"].removeprefix("Value error, ") + ".")
            continue
        if ask_password("Nhập lại mật khẩu: ") != password:
            print("Hai lần nhập không giống nhau.")
            continue
        try:
            register_user(session, data)
        except AppError as exc:
            print(exc.message)
            return 1
        print(f"Đã tạo tài khoản {email}.")
        return 0
    print("Chưa tạo tài khoản.")
    return 1


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    if len(argv) != 1:
        print("Cách dùng: python scripts/create_admin.py <email>")
        return 2
    from app.db.session import get_sessionmaker

    try:
        with get_sessionmaker()() as session:
            return ensure_account(session, argv[0])
    except (KeyboardInterrupt, EOFError):
        print("\nĐã hủy, chưa tạo tài khoản.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
