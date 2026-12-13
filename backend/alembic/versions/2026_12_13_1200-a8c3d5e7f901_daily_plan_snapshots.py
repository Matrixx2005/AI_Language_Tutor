"""daily plan snapshots (chốt kế hoạch "Bài hôm nay" trong ngày)

Sau đăng ký – sản phẩm, KHÔNG thuộc thí nghiệm (2026-12-13, chủ dự án yêu cầu sửa quy tắc huy hiệu).
Chỉ THÊM một bảng mới `daily_plan_snapshots`; không đổi cột hay dữ liệu cũ.
Downgrade: xóa bảng (kế hoạch quay về cách tính lại mỗi lần tải trang; không mất dữ liệu học tập).

Revision ID: a8c3d5e7f901
Revises: 96c099076986
Create Date: 2026-12-13 12:00:00.000000
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "a8c3d5e7f901"
down_revision = "96c099076986"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "daily_plan_snapshots",
        sa.Column("snapshot_id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("language_code", sa.String(length=16), server_default="en", nullable=False),
        sa.Column("plan_date", sa.String(length=10), nullable=False),
        sa.Column("steps", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("estimated_minutes", sa.Float(), server_default="0", nullable=False),
        sa.Column("min_steps_to_complete", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("clock_timestamp()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("snapshot_id"),
        sa.UniqueConstraint("user_id", "language_code", "plan_date", name="uq_daily_plan_snapshot_user_lang_date"),
    )


def downgrade() -> None:
    op.drop_table("daily_plan_snapshots")
