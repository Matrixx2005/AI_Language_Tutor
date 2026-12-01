"""Tuần 9 (A5): thêm cột source ('exercise' | 'chat_analysis') vào bảng error_events.

Revision ID: b91c4e2d7f01
Revises: 88919251c4c0
Create Date: 2026-12-01 22:30:00.000000
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b91c4e2d7f01"
down_revision: str | Sequence[str] | None = "88919251c4c0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "error_events",
        sa.Column("source", sa.String(length=24), nullable=False, server_default="exercise"),
    )
    op.create_check_constraint(
        "error_event_source_valid",
        "error_events",
        "source IN ('exercise', 'chat_analysis')",
    )


def downgrade() -> None:
    op.drop_constraint("error_event_source_valid", "error_events", type_="check")
    op.drop_column("error_events", "source")
