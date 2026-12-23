"""exam attempts: thi thử có giờ + làm lại các câu chưa đúng

Chỉ THÊM 2 cột nullable vào `exam_attempts`, không đổi dữ liệu cũ (lượt cũ = luyện tự do, cả đề):
- `deadline_at`: lượt "Thi thử có giờ" phải nộp trước mốc này; quá mốc (cộng thời gian chờ mạng) máy chủ tự nộp
  bằng các câu đã lưu. NULL = luyện tự do.
- `question_ids`: lượt chỉ làm lại các câu chưa đúng của một lần trước (danh sách question_id). NULL = cả đề.
Lượt làm lại câu chưa đúng không tính giờ (ràng buộc `exam_attempt_review_untimed`).
Downgrade: xóa 2 cột; lượt làm lại câu chưa đúng sẽ hiện như lượt cả đề với điểm trên số câu đã làm.

Revision ID: c3e9a1f7d204
Revises: b8d4f2a6c519
Create Date: 2026-12-24 12:00:00.000000
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "c3e9a1f7d204"
down_revision = "b8d4f2a6c519"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("exam_attempts", sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("exam_attempts", sa.Column("question_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.create_check_constraint("exam_attempt_review_untimed", "exam_attempts", "question_ids IS NULL OR deadline_at IS NULL")


def downgrade() -> None:
    op.drop_constraint("exam_attempt_review_untimed", "exam_attempts", type_="check")
    op.drop_column("exam_attempts", "question_ids")
    op.drop_column("exam_attempts", "deadline_at")
