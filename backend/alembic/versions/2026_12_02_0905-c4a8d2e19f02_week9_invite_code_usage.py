"""Tuần 9 (vá 1): thêm bảng invite_code_usage để đếm nguyên tử số lượt dùng mã mời (lưu băm SHA-256).

Revision ID: c4a8d2e19f02
Revises: b91c4e2d7f01
Create Date: 2026-12-02 09:05:00.000000
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c4a8d2e19f02"
down_revision: str | Sequence[str] | None = "b91c4e2d7f01"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "invite_code_usage",
        sa.Column("code_hash", sa.String(length=64), primary_key=True),
        sa.Column("uses_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_uses", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.clock_timestamp()),
        sa.CheckConstraint("uses_count >= 0", name="invite_uses_non_negative"),
        sa.CheckConstraint("max_uses >= 1", name="invite_max_uses_positive"),
    )


def downgrade() -> None:
    op.drop_table("invite_code_usage")
