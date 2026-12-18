"""Tuần 10 (Phần A): các bảng mới cho Từ vựng (Leitner), Chép chính tả, Báo câu lạ, Gói bài ngắn và Bài hôm nay."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

CODE = 16


class VocabProgress(Base):
    """Tiến độ thẻ từ vựng theo hộp Leitner 1–5 (tách khỏi review_items vì không gắn exercises.exercise_id)."""

    __tablename__ = "vocab_progress"
    __table_args__ = (
        UniqueConstraint("user_id", "language_code", "word", name="uq_vocab_progress_user_lang_word"),
        CheckConstraint("box >= 1 AND box <= 5", name="vocab_box_range"),
        Index("ix_vocab_progress_user_due", "user_id", "due_at"),
    )

    progress_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id", ondelete="RESTRICT"))
    language_code: Mapped[str] = mapped_column(String(CODE), server_default="en")
    word: Mapped[str] = mapped_column(String(64))
    box: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lapses: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_result: Mapped[str | None] = mapped_column(String(16))
    last_submission_key: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp(), onupdate=func.clock_timestamp())


class VocabUserWord(Base):
    """Từ người học tự lưu (gõ vào hoặc lưu từ câu trả lời của gia sư). Tiến độ vẫn nằm ở vocab_progress."""

    __tablename__ = "vocab_user_words"
    __table_args__ = (UniqueConstraint("user_id", "language_code", "word", name="uq_vocab_user_words_user_lang_word"),)

    user_word_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id", ondelete="RESTRICT"))
    language_code: Mapped[str] = mapped_column(String(CODE), server_default="en")
    word: Mapped[str] = mapped_column(String(64))
    meaning_vi: Mapped[str] = mapped_column(String(120), server_default="")  # rỗng = dùng nghĩa trong danh mục
    example_en: Mapped[str] = mapped_column(String(200), server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())


class VocabQuiz(Base):
    """Một lượt ôn/kiểm tra từ vựng. Giữ đáp án ở máy chủ và chống chấm lặp; tự xóa sau vài ngày."""

    __tablename__ = "vocab_quizzes"
    __table_args__ = (Index("ix_vocab_quizzes_user_created", "user_id", "created_at"),)

    quiz_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id", ondelete="RESTRICT"))
    language_code: Mapped[str] = mapped_column(String(CODE), server_default="en")
    kind: Mapped[str] = mapped_column(String(16))
    questions: Mapped[Any] = mapped_column(JSONB)
    results: Mapped[Any] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))  # {question_id: {"status", "near"}}
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())


class DictationAttempt(Base):
    """Lượt làm chép chính tả (không lưu âm thanh; chấm tất định theo từ)."""

    __tablename__ = "dictation_attempts"
    __table_args__ = (Index("ix_dictation_attempts_user_created", "user_id", "created_at"),)

    attempt_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id", ondelete="RESTRICT"))
    language_code: Mapped[str] = mapped_column(String(CODE), server_default="en")
    pair_id: Mapped[str] = mapped_column(String(64))
    user_text: Mapped[str] = mapped_column(Text)
    score: Mapped[float] = mapped_column(Float)
    is_correct: Mapped[bool] = mapped_column(Boolean)
    diff_json: Mapped[Any] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    error_types: Mapped[Any] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    listen_count: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())


class DictationFlag(Base):
    """Lượt người học 'Báo câu lạ' cho câu chép chính tả: ẩn ngay với người báo, ẩn toàn bộ sau >= ngưỡng."""

    __tablename__ = "dictation_flags"
    __table_args__ = (
        UniqueConstraint("user_id", "pair_id", name="uq_dictation_flags_user_pair"),
        Index("ix_dictation_flags_pair", "pair_id"),
    )

    flag_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id", ondelete="RESTRICT"))
    pair_id: Mapped[str] = mapped_column(String(64))
    reason: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())


class StoryPackAttempt(Base):
    """Kết quả bài đố 3 câu của Gói bài ngắn (StoryPack)."""

    __tablename__ = "story_pack_attempts"
    __table_args__ = (Index("ix_story_pack_attempts_user_created", "user_id", "created_at"),)

    attempt_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id", ondelete="RESTRICT"))
    language_code: Mapped[str] = mapped_column(String(CODE), server_default="en")
    pack_id: Mapped[str] = mapped_column(String(64))
    score: Mapped[float] = mapped_column(Float)
    total_questions: Mapped[int] = mapped_column(Integer)
    correct_count: Mapped[int] = mapped_column(Integer)
    answers_json: Mapped[Any] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())


class DailyPlanCompletion(Base):
    """Ghi nhận hoàn thành Bài hôm nay theo ngày địa phương (chỉ ghi khi đủ số bước tối thiểu phía máy chủ)."""

    __tablename__ = "daily_plan_completions"
    __table_args__ = (
        UniqueConstraint("user_id", "language_code", "plan_date", name="uq_daily_plan_user_lang_date"),
    )

    completion_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id", ondelete="RESTRICT"))
    language_code: Mapped[str] = mapped_column(String(CODE), server_default="en")
    plan_date: Mapped[str] = mapped_column(String(10))  # YYYY-MM-DD theo USER_TIMEZONE
    steps_completed: Mapped[int] = mapped_column(Integer)
    steps_total: Mapped[int] = mapped_column(Integer)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())


class DailyPlanSnapshot(Base):
    """Kế hoạch "Bài hôm nay" được CHỐT lần đầu tạo trong ngày (sau đăng ký – sản phẩm, 2026-12-13).

    Trước đây kế hoạch được tính lại mỗi lần tải trang nên làm xong một bước có thể làm bước đó biến mất
    (ví dụ học xong từ mới thì từ đó không còn là "từ mới"). Chốt các bước để tiến độ và huy hiệu đo đúng kế hoạch.
    """

    __tablename__ = "daily_plan_snapshots"
    __table_args__ = (
        UniqueConstraint("user_id", "language_code", "plan_date", name="uq_daily_plan_snapshot_user_lang_date"),
    )

    snapshot_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id", ondelete="RESTRICT"))
    language_code: Mapped[str] = mapped_column(String(CODE), server_default="en")
    plan_date: Mapped[str] = mapped_column(String(10))  # YYYY-MM-DD theo USER_TIMEZONE
    steps: Mapped[Any] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))  # PlanStep.to_dict() bỏ "completed"
    estimated_minutes: Mapped[float] = mapped_column(Float, server_default="0")
    min_steps_to_complete: Mapped[int] = mapped_column(Integer, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())
