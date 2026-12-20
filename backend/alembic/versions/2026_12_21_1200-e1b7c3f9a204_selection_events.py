"""selection events: log quyết định chọn bài (Tuần 15, Phần A — sau đăng ký)

Chỉ THÊM một bảng mới, không đổi bảng cũ. Không lưu câu trả lời hay văn bản người học.
Downgrade: xóa bảng (mất log chọn bài; bài tập, bài làm, mastery không bị ảnh hưởng).

Revision ID: e1b7c3f9a204
Revises: d5a2b8c4e617
Create Date: 2026-12-21 12:00:00.000000
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "e1b7c3f9a204"
down_revision = "d5a2b8c4e617"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "selection_events",
        sa.Column("event_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("language_code", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("clock_timestamp()"), nullable=False),
        sa.Column("source", sa.String(length=24), nullable=False),
        sa.Column("reason_code", sa.String(length=32), nullable=False),
        sa.Column("exercise_id", sa.Uuid(), nullable=True),
        sa.Column("document_id", sa.String(length=80), nullable=True),
        sa.Column("exercise_type", sa.String(length=32), nullable=True),
        sa.Column("level_code", sa.String(length=16), nullable=True),
        sa.Column("mastery_at_pick", sa.Float(), nullable=True),
        sa.Column("candidate_count", sa.Integer(), nullable=False),
        sa.Column("seed", sa.Integer(), nullable=False),
        sa.Column("attempt_id", sa.Uuid(), nullable=True),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("source IN ('exercises_next', 'daily_plan', 'recommendation')", name=op.f("ck_selection_events_source_valid")),
        sa.CheckConstraint("candidate_count >= 0", name=op.f("ck_selection_events_candidate_count_nonneg")),
        sa.CheckConstraint("mastery_at_pick IS NULL OR (mastery_at_pick >= 0 AND mastery_at_pick <= 1)",
                           name=op.f("ck_selection_events_mastery_range")),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], name=op.f("fk_selection_events_user_id_users"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["exercise_id"], ["exercises.exercise_id"], name=op.f("fk_selection_events_exercise_id_exercises"),
                                ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["attempt_id"], ["exercise_attempts.attempt_id"],
                                name=op.f("fk_selection_events_attempt_id_exercise_attempts"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("event_id", name=op.f("pk_selection_events")),
    )
    op.create_index("ix_selection_events_user_created", "selection_events", ["user_id", "created_at"], unique=False)
    op.create_index("ix_selection_events_user_exercise_answered", "selection_events", ["user_id", "exercise_id", "answered_at"],
                    unique=False)


def downgrade() -> None:
    op.drop_index("ix_selection_events_user_exercise_answered", table_name="selection_events")
    op.drop_index("ix_selection_events_user_created", table_name="selection_events")
    op.drop_table("selection_events")
