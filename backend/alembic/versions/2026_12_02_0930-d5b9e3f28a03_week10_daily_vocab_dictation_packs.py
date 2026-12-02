"""Tuần 10 (Phần A): thêm 5 bảng (vocab_progress, dictation_attempts, dictation_flags, story_pack_attempts,
daily_plan_completions) và cột learner_profiles.vocab_daily_new_limit.

Revision ID: d5b9e3f28a03
Revises: c4a8d2e19f02
Create Date: 2026-12-02 09:30:00.000000
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "d5b9e3f28a03"
down_revision: str | Sequence[str] | None = "c4a8d2e19f02"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "learner_profiles",
        sa.Column("vocab_daily_new_limit", sa.Integer(), nullable=False, server_default="5"),
    )
    op.create_check_constraint(
        "vocab_daily_new_limit_range",
        "learner_profiles",
        "vocab_daily_new_limit >= 1 AND vocab_daily_new_limit <= 20",
    )

    op.create_table(
        "vocab_progress",
        sa.Column("progress_id", sa.UUID(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", sa.UUID(), sa.ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False),
        sa.Column("language_code", sa.String(16), nullable=False, server_default="en"),
        sa.Column("word", sa.String(64), nullable=False),
        sa.Column("box", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("lapses", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_result", sa.String(16), nullable=True),
        sa.Column("last_submission_key", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.clock_timestamp()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.clock_timestamp()),
        sa.UniqueConstraint("user_id", "language_code", "word", name="uq_vocab_progress_user_lang_word"),
        sa.CheckConstraint("box >= 1 AND box <= 5", name="vocab_box_range"),
    )
    op.create_index("ix_vocab_progress_user_due", "vocab_progress", ["user_id", "due_at"])

    op.create_table(
        "dictation_attempts",
        sa.Column("attempt_id", sa.UUID(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", sa.UUID(), sa.ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False),
        sa.Column("language_code", sa.String(16), nullable=False, server_default="en"),
        sa.Column("pair_id", sa.String(64), nullable=False),
        sa.Column("user_text", sa.Text(), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("is_correct", sa.Boolean(), nullable=False),
        sa.Column("diff_json", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("error_types", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("listen_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.clock_timestamp()),
    )
    op.create_index("ix_dictation_attempts_user_created", "dictation_attempts", ["user_id", "created_at"])

    op.create_table(
        "dictation_flags",
        sa.Column("flag_id", sa.UUID(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", sa.UUID(), sa.ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False),
        sa.Column("pair_id", sa.String(64), nullable=False),
        sa.Column("reason", sa.String(200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.clock_timestamp()),
        sa.UniqueConstraint("user_id", "pair_id", name="uq_dictation_flags_user_pair"),
    )
    op.create_index("ix_dictation_flags_pair", "dictation_flags", ["pair_id"])

    op.create_table(
        "story_pack_attempts",
        sa.Column("attempt_id", sa.UUID(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", sa.UUID(), sa.ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False),
        sa.Column("language_code", sa.String(16), nullable=False, server_default="en"),
        sa.Column("pack_id", sa.String(64), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("total_questions", sa.Integer(), nullable=False),
        sa.Column("correct_count", sa.Integer(), nullable=False),
        sa.Column("answers_json", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.clock_timestamp()),
    )
    op.create_index("ix_story_pack_attempts_user_created", "story_pack_attempts", ["user_id", "created_at"])

    op.create_table(
        "daily_plan_completions",
        sa.Column("completion_id", sa.UUID(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", sa.UUID(), sa.ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False),
        sa.Column("language_code", sa.String(16), nullable=False, server_default="en"),
        sa.Column("plan_date", sa.String(10), nullable=False),
        sa.Column("steps_completed", sa.Integer(), nullable=False),
        sa.Column("steps_total", sa.Integer(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.clock_timestamp()),
        sa.UniqueConstraint("user_id", "language_code", "plan_date", name="uq_daily_plan_user_lang_date"),
    )


def downgrade() -> None:
    op.drop_table("daily_plan_completions")
    op.drop_index("ix_story_pack_attempts_user_created", table_name="story_pack_attempts")
    op.drop_table("story_pack_attempts")
    op.drop_index("ix_dictation_flags_pair", table_name="dictation_flags")
    op.drop_table("dictation_flags")
    op.drop_index("ix_dictation_attempts_user_created", table_name="dictation_attempts")
    op.drop_table("dictation_attempts")
    op.drop_index("ix_vocab_progress_user_due", table_name="vocab_progress")
    op.drop_table("vocab_progress")
    op.drop_constraint("vocab_daily_new_limit_range", "learner_profiles", type_="check")
    op.drop_column("learner_profiles", "vocab_daily_new_limit")
