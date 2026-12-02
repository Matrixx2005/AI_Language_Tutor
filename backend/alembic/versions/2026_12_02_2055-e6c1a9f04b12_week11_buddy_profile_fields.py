"""week11 buddy profile fields

Revision ID: e6c1a9f04b12
Revises: d5b9e3f28a03
Create Date: 2026-12-02 20:55:00.000000
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "e6c1a9f04b12"
down_revision = "d5b9e3f28a03"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "learner_profiles",
        sa.Column("buddy_kind", sa.String(length=16), server_default="dino", nullable=False),
    )
    op.add_column(
        "learner_profiles",
        sa.Column("buddy_color", sa.String(length=16), server_default="cam", nullable=False),
    )
    op.add_column(
        "learner_profiles",
        sa.Column("buddy_name", sa.String(length=14), server_default="Bé Mèo", nullable=False),
    )
    op.create_check_constraint(
        "buddy_kind_valid",
        "learner_profiles",
        "buddy_kind IN ('dino', 'turtle', 'bunny')",
    )
    op.create_check_constraint(
        "buddy_color_valid",
        "learner_profiles",
        "buddy_color IN ('cam', 'xanh_la', 'xanh_duong', 'hong', 'tim', 'vang')",
    )
    op.create_check_constraint(
        "buddy_name_length",
        "learner_profiles",
        "char_length(buddy_name) >= 1 AND char_length(buddy_name) <= 14",
    )


def downgrade() -> None:
    op.drop_constraint("buddy_name_length", "learner_profiles", type_="check")
    op.drop_constraint("buddy_color_valid", "learner_profiles", type_="check")
    op.drop_constraint("buddy_kind_valid", "learner_profiles", type_="check")
    op.drop_column("learner_profiles", "buddy_name")
    op.drop_column("learner_profiles", "buddy_color")
    op.drop_column("learner_profiles", "buddy_kind")
