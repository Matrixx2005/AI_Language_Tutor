from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ExerciseRead(BaseModel):
    """Bài tập TRƯỚC khi nộp: chỉ đề (prompt). Không có answer_key, explanation hay đáp án."""

    exercise_id: uuid.UUID
    language_code: str
    level_code: str
    exercise_type: str
    document_id: str
    topic: str
    prompt: dict[str, Any]
    review_status: str
    reason: dict[str, str] | None = None  # C3: vì sao được chọn bài này {code, message}


class AnswerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=500)


class AttemptCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: AnswerIn


class Solution(BaseModel):
    correct_answers: list[str]
    explanation: str
    source: dict[str, str]


class AttemptRead(BaseModel):
    """Kết quả SAU khi nộp: chấm điểm, phản hồi, đáp án + giải thích + bài học nguồn."""

    attempt_id: uuid.UUID
    exercise_id: uuid.UUID
    grading_status: str
    graded_by: str
    is_correct: bool | None
    score: float | None
    feedback: dict[str, Any]
    error_types: list[str]
    answer: dict[str, Any]
    created_at: datetime
    solution: Solution | None = None  # chỉ có khi grading_status='graded'
    # Tuần 7A (chỉ thêm, phục vụ giao diện): đề công khai của bài (như ExerciseRead.prompt), không có đáp án.
    exercise_type: str | None = None
    document_id: str | None = None
    prompt: dict[str, Any] | None = None
    # Chỉ có ở phản hồi nộp/chấm lại: sao nhận được (0 nếu sai hoặc không phải lần đầu; None khi chưa chấm) và hộp Leitner.
    stars_earned: int | None = None
    review: dict[str, Any] | None = None


class ReviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approve", "reject", "edit"]
    edits: dict[str, Any] | None = None


class JevLabelRead(BaseModel):
    """Bước 7 (sau đăng ký): nhãn Jev GỢI Ý cho người duyệt; không bao giờ trả cho người học."""

    kind: str
    value: str
    probability: float
    model: str
    status: str


class AdminExerciseRead(BaseModel):
    """Chỉ cho trang duyệt (EXERCISE_ADMIN_ENABLED=true): có đáp án và kết quả kiểm tra."""

    model_config = ConfigDict(from_attributes=True)
    exercise_id: uuid.UUID
    language_code: str
    level_code: str
    exercise_type: str
    document_id: str
    error_type: str
    prompt_payload: dict[str, Any]
    answer_key: dict[str, Any]
    explanation: str
    validation_status: str
    reject_reasons: list[Any]
    generation_meta: dict[str, Any]
    review_status: str
    reviewer: str | None
    reviewed_at: datetime | None
    # Bước 7: nhãn Jev (unreviewed/approved/...) và cờ "Jev không đồng ý" khi lệch BÀI HỌC (không xét cấp độ); None = chưa có nhãn lesson.
    jev_labels: list[JevLabelRead] = []
    jev_disagrees: bool | None = None


class AnalysisErrorCreate(BaseModel):
    """Tuần 9 (A5 + sửa nhanh 2): lưu lỗi chủ động từ phân tích chat (extra='forbid', giới hạn độ dài)."""

    model_config = ConfigDict(extra="forbid")

    error_type: str = Field(min_length=1, max_length=64)
    document_id: str | None = Field(default=None, max_length=80)

    @field_validator("error_type", mode="before")
    @classmethod
    def _strip_error_type(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("document_id", mode="before")
    @classmethod
    def _strip_document_id(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value


class AnalysisErrorRead(BaseModel):
    event_id: uuid.UUID
    error_type: str
    source: str
    document_id: str | None
    created_at: datetime
