"""attempt elapsed: thời gian làm bài tính phía máy chủ (Tuần 15, Phần B — sau đăng ký)

Chỉ THÊM hai cột vào exercise_attempts (nullable / mặc định false), không đổi dữ liệu cũ.
Mức gợi ý đã hiện KHÔNG thêm cột: suy từ attempt_index (docs/tuan-15/HIEN_TRANG.md mục c).
Downgrade: bỏ hai cột (mất số liệu thời gian làm bài, không ảnh hưởng chấm bài hay mastery).

Revision ID: f2c8d4a6b315
Revises: e1b7c3f9a204
Create Date: 2026-12-21 13:00:00.000000
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "f2c8d4a6b315"
down_revision = "e1b7c3f9a204"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("exercise_attempts", sa.Column("elapsed_ms", sa.Integer(), nullable=True))
    op.add_column("exercise_attempts", sa.Column("elapsed_capped", sa.Boolean(), server_default=sa.text("false"), nullable=False))
    op.create_check_constraint(op.f("ck_exercise_attempts_elapsed_ms_range"), "exercise_attempts",
                               "elapsed_ms IS NULL OR (elapsed_ms >= 0 AND elapsed_ms <= 600000)")


def downgrade() -> None:
    op.drop_constraint(op.f("ck_exercise_attempts_elapsed_ms_range"), "exercise_attempts", type_="check")
    op.drop_column("exercise_attempts", "elapsed_capped")
    op.drop_column("exercise_attempts", "elapsed_ms")
