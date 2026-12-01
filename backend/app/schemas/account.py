from __future__ import annotations

from pydantic import BaseModel, ConfigDict, SecretStr, field_validator

from app.schemas.auth import PASSWORD_MAX_LENGTH


class AccountDeleteRequest(BaseModel):
    """Xác nhận lại bằng mật khẩu: token bị đánh cắp (ví dụ qua XSS) không đủ để xóa tài khoản."""

    model_config = ConfigDict(extra="forbid")

    password: SecretStr

    @field_validator("password")
    @classmethod
    def _password_length(cls, value: SecretStr) -> SecretStr:
        if not 1 <= len(value.get_secret_value()) <= PASSWORD_MAX_LENGTH:
            raise ValueError(f"Mật khẩu dài từ 1 đến {PASSWORD_MAX_LENGTH} ký tự")
        return value
