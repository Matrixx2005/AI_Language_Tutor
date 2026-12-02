"""week12 attempt_index and age_group

Revision ID: f7d2b4e81c09
Revises: e6c1a9f04b12
Create Date: 2026-12-02 22:30:00.000000
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "f7d2b4e81c09"
down_revision = "e6c1a9f04b12"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "exercise_attempts",
        sa.Column("attempt_index", sa.Integer(), server_default="1", nullable=False),
    )
    op.create_check_constraint(
        "attempt_index_range",
        "exercise_attempts",
        "attempt_index >= 1 AND attempt_index <= 3",
    )
    op.add_column(
        "learner_profiles",
        sa.Column("age_group", sa.String(length=16), server_default="child", nullable=False),
    )
    op.create_check_constraint(
        "age_group_valid",
        "learner_profiles",
        "age_group IN ('child', 'teen', 'adult')",
    )


def downgrade() -> None:
    op.drop_constraint("age_group_valid", "learner_profiles", type_="check")
    op.drop_column("learner_profiles", "age_group")
    op.drop_constraint("attempt_index_range", "exercise_attempts", type_="check")
    op.drop_column("exercise_attempts", "attempt_index")
