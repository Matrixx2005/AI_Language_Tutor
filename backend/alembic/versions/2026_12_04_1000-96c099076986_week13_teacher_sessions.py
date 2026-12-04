"""week13 teacher sessions + error_events source 'teacher'

Tuần 13 (B — sau đăng ký, sản phẩm, KHÔNG thuộc thí nghiệm). Đã được người dùng đồng ý (chỉ 2 thay đổi):
  1) thêm 'teacher' vào CHECK error_event_source_valid (không đổi cột/dữ liệu cũ);
  2) tạo bảng phiên hội thoại teacher_sessions + teacher_turns.
Downgrade: xóa 2 bảng mới, khôi phục CHECK cũ. TỪ CHỐI downgrade nếu đã có error_events.source='teacher'
(không tự sửa/xóa dữ liệu người học) — xử lý tay trước khi hạ cấp.

Revision ID: 96c099076986
Revises: f7d2b4e81c09
Create Date: 2026-12-04 10:00:00.000000
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "96c099076986"
down_revision = "f7d2b4e81c09"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("error_event_source_valid", "error_events", type_="check")
    op.create_check_constraint("error_event_source_valid", "error_events", "source IN ('exercise', 'chat_analysis', 'teacher')")

    op.create_table(
        "teacher_sessions",
        sa.Column("session_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("language_code", sa.String(length=16), server_default="en", nullable=False),
        sa.Column("scenario_id", sa.String(length=32), nullable=False),
        sa.Column("level_code", sa.String(length=16), nullable=False),
        sa.Column("age_group", sa.String(length=16), nullable=False),
        sa.Column("goals", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="open", nullable=False),
        sa.Column("turn_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error_events_added", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("clock_timestamp()"), nullable=False),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), server_default=sa.text("clock_timestamp()"), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("summary", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.CheckConstraint("status IN ('open', 'ended', 'expired')", name="teacher_session_status_valid"),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("session_id"),
    )
    op.create_index("ix_teacher_sessions_user_created", "teacher_sessions", ["user_id", "created_at"])

    op.create_table(
        "teacher_turns",
        sa.Column("turn_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("turn_index", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("content", sa.Text(), server_default="", nullable=False),
        sa.Column("corrections", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("model_id", sa.String(length=100), nullable=True),
        sa.Column("status", sa.String(length=16), server_default="ok", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("clock_timestamp()"), nullable=False),
        sa.CheckConstraint("role IN ('user', 'teacher')", name="teacher_turn_role_valid"),
        sa.ForeignKeyConstraint(["session_id"], ["teacher_sessions.session_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("turn_id"),
    )
    op.create_index("ix_teacher_turns_session_turn", "teacher_turns", ["session_id", "turn_index"])


def downgrade() -> None:
    bind = op.get_bind()
    n = bind.execute(sa.text("SELECT count(*) FROM error_events WHERE source = 'teacher'")).scalar() or 0
    if n:
        raise RuntimeError(f"Từ chối downgrade: còn {n} error_events.source='teacher'. Xử lý tay trước (không tự đổi dữ liệu).")
    op.drop_index("ix_teacher_turns_session_turn", table_name="teacher_turns")
    op.drop_table("teacher_turns")
    op.drop_index("ix_teacher_sessions_user_created", table_name="teacher_sessions")
    op.drop_table("teacher_sessions")
    op.drop_constraint("error_event_source_valid", "error_events", type_="check")
    op.create_check_constraint("error_event_source_valid", "error_events", "source IN ('exercise', 'chat_analysis')")
