"""exam papers (Đề luyện do admin tải lên)

Sau đăng ký – sản phẩm, KHÔNG thuộc thí nghiệm. Chỉ THÊM ba bảng mới: exam_papers, exam_questions, exam_attempts.
Downgrade: xóa ba bảng (mất đề đã tải lên và lịch sử làm đề).

Revision ID: b7e4f2a9c613
Revises: a8c3d5e7f901
Create Date: 2026-12-15 12:00:00.000000
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "b7e4f2a9c613"
down_revision = "a8c3d5e7f901"
branch_labels = None
depends_on = None

_ID = sa.text("gen_random_uuid()")
_NOW = sa.text("clock_timestamp()")


def _jsonb(default: str | None = None) -> dict:
    return {"server_default": sa.text(f"'{default}'::jsonb")} if default else {}


def upgrade() -> None:
    jsonb = postgresql.JSONB(astext_type=sa.Text())
    op.create_table(
        "exam_papers",
        sa.Column("paper_id", sa.Uuid(), server_default=_ID, nullable=False),
        sa.Column("family_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("language_code", sa.String(length=16), server_default="en", nullable=False),
        sa.Column("level_code", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("source", sa.String(length=300), server_default="", nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=16), server_default="draft", nullable=False),
        sa.Column("created_by", sa.String(length=120), nullable=False),
        sa.Column("reviewer", sa.String(length=120), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=_NOW, nullable=False),
        sa.CheckConstraint("status IN ('draft', 'approved', 'published', 'hidden')", name=op.f("ck_exam_papers_exam_paper_status_valid")),
        sa.CheckConstraint("duration_minutes IS NULL OR duration_minutes BETWEEN 1 AND 300", name=op.f("ck_exam_papers_exam_paper_duration_range")),
        sa.PrimaryKeyConstraint("paper_id", name=op.f("pk_exam_papers")),
        sa.UniqueConstraint("family_id", "version", name="uq_exam_papers_family_version"),
    )
    op.create_index("ix_exam_papers_list", "exam_papers", ["language_code", "status", "level_code"])
    op.create_table(
        "exam_questions",
        sa.Column("question_id", sa.Uuid(), server_default=_ID, nullable=False),
        sa.Column("paper_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("question_type", sa.String(length=8), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("options", jsonb, nullable=False, **_jsonb("[]")),
        sa.Column("answers", jsonb, nullable=False),
        sa.Column("explanation", sa.Text(), server_default="", nullable=False),
        sa.Column("topic", sa.String(length=120), server_default="", nullable=False),
        sa.CheckConstraint("question_type IN ('mcq', 'fill')", name=op.f("ck_exam_questions_exam_question_type_valid")),
        sa.ForeignKeyConstraint(["paper_id"], ["exam_papers.paper_id"], name=op.f("fk_exam_questions_paper_id_exam_papers"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("question_id", name=op.f("pk_exam_questions")),
        sa.UniqueConstraint("paper_id", "position", name="uq_exam_questions_paper_position"),
    )
    op.create_table(
        "exam_attempts",
        sa.Column("attempt_id", sa.Uuid(), server_default=_ID, nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("paper_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="in_progress", nullable=False),
        sa.Column("answers", jsonb, nullable=False, **_jsonb("{}")),
        sa.Column("correct_ids", jsonb, nullable=False, **_jsonb("[]")),
        sa.Column("score", sa.Integer(), nullable=True),
        sa.Column("max_score", sa.Integer(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=_NOW, nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('in_progress', 'completed')", name=op.f("ck_exam_attempts_exam_attempt_status_valid")),
        sa.CheckConstraint("status = 'in_progress' OR (completed_at IS NOT NULL AND score IS NOT NULL AND max_score IS NOT NULL)",
                           name=op.f("ck_exam_attempts_exam_attempt_completed_has_score")),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], name=op.f("fk_exam_attempts_user_id_users"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["paper_id"], ["exam_papers.paper_id"], name=op.f("fk_exam_attempts_paper_id_exam_papers"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("attempt_id", name=op.f("pk_exam_attempts")),
    )
    op.create_index("ix_exam_attempts_user_started", "exam_attempts", ["user_id", "started_at"])
    op.create_index("uq_exam_attempts_one_in_progress", "exam_attempts", ["user_id", "paper_id"], unique=True,
                    postgresql_where=sa.text("status = 'in_progress'"))


def downgrade() -> None:
    op.drop_table("exam_attempts")
    op.drop_table("exam_questions")
    op.drop_table("exam_papers")
