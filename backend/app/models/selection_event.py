"""Tuần 15 (Phần A — sau đăng ký): log quyết định chọn bài, để sau này đánh giá cá nhân hóa (pilot có nhóm đối chứng).

Mỗi dòng = một lần máy chọn bài cho người học, kèm lý do và trạng thái lúc chọn. KHÔNG lưu câu trả lời hay văn bản người học gõ.
Khi người học nộp bài, `attempt_id`/`answered_at` được gắn vào sự kiện khớp (app/services/selection_log.py).
Xóa tài khoản: xóa tường minh trong services/account.py (FK user RESTRICT như các bảng khác, để quên xóa là lỗi ngay).
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

SOURCES = ("exercises_next", "daily_plan", "recommendation")


class SelectionEvent(Base):
    __tablename__ = "selection_events"
    __table_args__ = (
        CheckConstraint("source IN ('exercises_next', 'daily_plan', 'recommendation')", name="source_valid"),
        CheckConstraint("candidate_count >= 0", name="candidate_count_nonneg"),
        CheckConstraint("mastery_at_pick IS NULL OR (mastery_at_pick >= 0 AND mastery_at_pick <= 1)", name="mastery_range"),
        Index("ix_selection_events_user_created", "user_id", "created_at"),
        Index("ix_selection_events_user_exercise_answered", "user_id", "exercise_id", "answered_at"),
        CheckConstraint("payload_hash IS NULL OR payload_hash ~ '^[0-9a-f]{64}$'", name="payload_hash_hex"),
        Index("ix_selection_events_user_source_created", "user_id", "source", "created_at"),
    )

    event_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id", ondelete="RESTRICT"))
    language_code: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())
    source: Mapped[str] = mapped_column(String(24))
    reason_code: Mapped[str] = mapped_column(String(32))
    # Bài tập/bài làm có thể bị script dọn dẹp xóa (load_test, seed_demo) → chỉ bỏ liên kết, không chặn.
    exercise_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("exercises.exercise_id", ondelete="SET NULL"))
    document_id: Mapped[str | None] = mapped_column(String(80))
    exercise_type: Mapped[str | None] = mapped_column(String(32))
    level_code: Mapped[str | None] = mapped_column(String(16))
    mastery_at_pick: Mapped[float | None] = mapped_column(Float)  # mastery SAU quên của chủ đề lúc chọn; None = chưa làm chủ đề này
    candidate_count: Mapped[int] = mapped_column(Integer)
    seed: Mapped[int] = mapped_column(Integer)
    attempt_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("exercise_attempts.attempt_id", ondelete="SET NULL"))
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Tuần 17: bị lần chọn mới hơn (cùng người, cùng nguồn) thay thế trước khi được làm → không tính vào mẫu số "tỉ lệ làm".
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lesson_id: Mapped[str | None] = mapped_column(String(80))  # mã bài trong đồ thị bài học (gợi ý/DailyPlan)
    payload_hash: Mapped[str | None] = mapped_column(String(64))  # SHA-256 bộ gợi ý đã hiện (chống ghi lại khi tải lại)

    def __repr__(self) -> str:
        return f"SelectionEvent(event_id={self.event_id}, source={self.source!r}, reason={self.reason_code!r})"
