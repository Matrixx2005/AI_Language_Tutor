"""vocab topics: từ người học tự lưu và lượt ôn từ vựng

Sau đăng ký – sản phẩm, KHÔNG thuộc thí nghiệm. Chỉ THÊM hai bảng mới: vocab_user_words, vocab_quizzes.
Downgrade: xóa hai bảng (mất từ người học tự lưu; tiến độ ở vocab_progress không đổi).

Revision ID: c4f1a7d2e935
Revises: b7e4f2a9c613
Create Date: 2026-12-17 12:00:00.000000
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "c4f1a7d2e935"
down_revision = "b7e4f2a9c613"
branch_labels = None
depends_on = None

_ID = sa.text("gen_random_uuid()")
_NOW = sa.text("clock_timestamp()")


def upgrade() -> None:
    jsonb = postgresql.JSONB(astext_type=sa.Text())
    op.create_table(
        "vocab_user_words",
        sa.Column("user_word_id", sa.Uuid(), server_default=_ID, nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("language_code", sa.String(length=16), server_default="en", nullable=False),
        sa.Column("word", sa.String(length=64), nullable=False),
        sa.Column("meaning_vi", sa.String(length=120), server_default="", nullable=False),
        sa.Column("example_en", sa.String(length=200), server_default="", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=_NOW, nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], name=op.f("fk_vocab_user_words_user_id_users"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("user_word_id", name=op.f("pk_vocab_user_words")),
        sa.UniqueConstraint("user_id", "language_code", "word", name="uq_vocab_user_words_user_lang_word"),
    )
    op.create_table(
        "vocab_quizzes",
        sa.Column("quiz_id", sa.Uuid(), server_default=_ID, nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("language_code", sa.String(length=16), server_default="en", nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("questions", jsonb, nullable=False),
        sa.Column("results", jsonb, server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=_NOW, nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], name=op.f("fk_vocab_quizzes_user_id_users"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("quiz_id", name=op.f("pk_vocab_quizzes")),
    )
    op.create_index("ix_vocab_quizzes_user_created", "vocab_quizzes", ["user_id", "created_at"])


def downgrade() -> None:
    op.drop_table("vocab_quizzes")
    op.drop_table("vocab_user_words")
