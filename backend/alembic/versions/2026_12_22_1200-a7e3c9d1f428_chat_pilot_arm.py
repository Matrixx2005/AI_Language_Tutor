"""chat pilot arm: nhánh pilot Gia sư và kết quả hỏi Jev (Tuần 16 — sau đăng ký)

Chỉ THÊM hai cột cho phép trống vào chat_messages, không đổi dữ liệu cũ.
Downgrade: bỏ hai cột (mất thông tin nhánh pilot; chat, trích dẫn, phản hồi không ảnh hưởng).

Revision ID: a7e3c9d1f428
Revises: f2c8d4a6b315
Create Date: 2026-12-22 12:00:00.000000
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "a7e3c9d1f428"
down_revision = "f2c8d4a6b315"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("chat_messages", sa.Column("pilot_arm", sa.String(length=8), nullable=True))
    op.add_column("chat_messages", sa.Column("jev_outcome", sa.String(length=12), nullable=True))
    op.create_check_constraint(op.f("ck_chat_messages_pilot_arm_valid"), "chat_messages",
                               "pilot_arm IS NULL OR pilot_arm IN ('jev', 'control')")
    op.create_check_constraint(op.f("ck_chat_messages_jev_outcome_valid"), "chat_messages",
                               "jev_outcome IS NULL OR jev_outcome IN ('used', 'empty', 'error', 'not_asked')")


def downgrade() -> None:
    op.drop_constraint(op.f("ck_chat_messages_jev_outcome_valid"), "chat_messages", type_="check")
    op.drop_constraint(op.f("ck_chat_messages_pilot_arm_valid"), "chat_messages", type_="check")
    op.drop_column("chat_messages", "jev_outcome")
    op.drop_column("chat_messages", "pilot_arm")
