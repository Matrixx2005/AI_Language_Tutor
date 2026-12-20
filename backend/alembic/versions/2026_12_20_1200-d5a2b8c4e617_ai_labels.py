"""ai labels: nhãn do AI (Jev) gán, chỉ là gợi ý cho người duyệt

Sau đăng ký – sản phẩm, KHÔNG thuộc thí nghiệm (docs/JEV_BUOC_7_KE_HOACH.md). Chỉ THÊM một bảng mới: ai_labels.
Nhãn luôn tạo ở trạng thái unreviewed; API người học không đọc bảng này.
Downgrade: xóa bảng (mất các nhãn gợi ý, không ảnh hưởng bài tập/bài làm).

Revision ID: d5a2b8c4e617
Revises: c4f1a7d2e935
Create Date: 2026-12-20 12:00:00.000000
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "d5a2b8c4e617"
down_revision = "c4f1a7d2e935"
branch_labels = None
depends_on = None

_ID = sa.text("gen_random_uuid()")
_NOW = sa.text("clock_timestamp()")


def upgrade() -> None:
    op.create_table(
        "ai_labels",
        sa.Column("label_id", sa.Uuid(), server_default=_ID, nullable=False),
        sa.Column("target_kind", sa.String(length=16), nullable=False),
        sa.Column("target_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("value", sa.String(length=80), nullable=False),
        sa.Column("probability", sa.Float(), nullable=False),
        sa.Column("model", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=24), server_default="unreviewed", nullable=False),
        sa.Column("reviewer", sa.String(length=120), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=_NOW, nullable=False),
        sa.CheckConstraint("target_kind IN ('exercise', 'attempt')", name=op.f("ck_ai_labels_target_kind_valid")),
        sa.CheckConstraint("kind IN ('lesson', 'level', 'error_type')", name=op.f("ck_ai_labels_kind_valid")),
        sa.CheckConstraint("status IN ('unreviewed', 'approved', 'rejected_by_human')", name=op.f("ck_ai_labels_status_valid")),
        sa.CheckConstraint("probability >= 0 AND probability <= 1", name=op.f("ck_ai_labels_probability_range")),
        sa.PrimaryKeyConstraint("label_id", name=op.f("pk_ai_labels")),
        sa.UniqueConstraint("target_kind", "target_id", "kind", "model", name="uq_ai_labels_target_kind_model"),
    )
    op.create_index("ix_ai_labels_target", "ai_labels", ["target_kind", "target_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_ai_labels_target", table_name="ai_labels")
    op.drop_table("ai_labels")
