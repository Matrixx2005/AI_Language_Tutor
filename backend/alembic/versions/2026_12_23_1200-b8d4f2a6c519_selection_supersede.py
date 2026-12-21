"""selection events: đánh dấu dòng bị thay thế + log gợi ý bài/DailyPlan (Tuần 17 — sau đăng ký)

Chỉ THÊM 3 cột nullable vào `selection_events`, không đổi dữ liệu cũ:
- `superseded_at`: lần chọn này đã bị một lần chọn mới hơn (cùng người, cùng nguồn) thay thế trước khi được làm.
- `lesson_id`: mã bài học trong đồ thị bài học (gợi ý / DailyPlan), không phải văn bản người học.
- `payload_hash`: SHA-256 của danh sách (lesson_id, reason_code) đã hiện, để không ghi lại khi tải lại trang.
Downgrade: xóa 3 cột (mất đánh dấu thay thế và dòng gợi ý chỉ còn thiếu mã bài).

Revision ID: b8d4f2a6c519
Revises: a7e3c9d1f428
Create Date: 2026-12-23 12:00:00.000000
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "b8d4f2a6c519"
down_revision = "a7e3c9d1f428"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("selection_events", sa.Column("superseded_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("selection_events", sa.Column("lesson_id", sa.String(length=80), nullable=True))
    op.add_column("selection_events", sa.Column("payload_hash", sa.String(length=64), nullable=True))
    op.create_check_constraint("payload_hash_hex", "selection_events",
                               "payload_hash IS NULL OR payload_hash ~ '^[0-9a-f]{64}$'")
    op.create_index("ix_selection_events_user_source_created", "selection_events", ["user_id", "source", "created_at"],
                    unique=False)


def downgrade() -> None:
    op.drop_index("ix_selection_events_user_source_created", table_name="selection_events")
    op.drop_constraint("payload_hash_hex", "selection_events", type_="check")
    op.drop_column("selection_events", "payload_hash")
    op.drop_column("selection_events", "lesson_id")
    op.drop_column("selection_events", "superseded_at")
