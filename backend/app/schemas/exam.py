"""Schema Đề luyện. Schema cho người học đang làm bài KHÔNG có đáp án, giải thích hay chủ đề."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import Base64Bytes, BaseModel, ConfigDict, Field


class ExamPaperAdmin(BaseModel):
    paper_id: uuid.UUID
    version: int
    level_code: str
    title: str
    source: str
    duration_minutes: int | None
    status: str
    created_by: str
    reviewer: str | None
    reviewed_at: datetime | None
    published_at: datetime | None
    created_at: datetime
    question_count: int
    attempt_count: int


class ExamQuestionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_type: Literal["mcq", "fill"]
    prompt: str = Field(max_length=5000)
    options: list[str] = Field(default_factory=list, max_length=10)
    answers: list[str] = Field(max_length=50)
    explanation: str = Field(default="", max_length=5000)
    topic: str = Field(default="", max_length=500)


class ExamQuestionAdmin(ExamQuestionIn):
    question_id: uuid.UUID
    position: int


class ExamPaperAdminDetail(ExamPaperAdmin):
    questions: list[ExamQuestionAdmin]


class ExamPaperUpdate(BaseModel):
    """Ô nào không gửi thì giữ nguyên; duration_minutes = null nghĩa là bỏ thời gian gợi ý."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(default="", min_length=1, max_length=200)
    level_code: str = Field(default="", max_length=16)
    source: str = Field(default="", max_length=300)
    duration_minutes: int | None = Field(default=None, ge=1, le=300)


class ExamPaperDraftIn(BaseModel):
    """Lưu nháp cả đề từ danh sách câu đã xem lại (nhập từ Word)."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    level_code: str = Field(max_length=16)
    source: str = Field(default="", max_length=300)
    duration_minutes: int | None = Field(default=None, ge=1, le=300)
    questions: list[ExamQuestionIn] = Field(min_length=1, max_length=200)


class ExamWordIn(BaseModel):
    """File gửi dạng base64 trong JSON để kèm được phần đáp án mà không cần multipart."""

    model_config = ConfigDict(extra="forbid")

    file: Base64Bytes
    key_file: Base64Bytes | None = None
    key_text: str = Field(default="", max_length=20_000)
    copy_passages: bool = False


class ExamWordItem(BaseModel):
    number: int
    question_type: str
    prompt: str
    options: list[str]
    answers: list[str]
    explanation: str
    topic: str
    answer_source: str
    problems: list[str]  # rỗng = lưu được ngay


class ExamWordPreview(BaseModel):
    items: list[ExamWordItem]
    notes: list[str]


class ExamStatusIn(BaseModel):
    action: Literal["approve", "publish", "hide"]


class ExamAnswersIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answers: dict[uuid.UUID, str] = Field(max_length=200)


class ExamPaperRead(BaseModel):
    paper_id: uuid.UUID
    title: str
    level_code: str
    source: str
    duration_minutes: int | None
    question_count: int
    best_score: int | None  # chỉ tính lượt làm cả đề
    times_done: int
    in_progress_attempt_id: uuid.UUID | None
    in_progress_kind: Literal["full", "review"] | None = None
    in_progress_deadline_at: datetime | None = None


class ExamQuestionRead(BaseModel):
    question_id: uuid.UUID
    position: int
    question_type: str
    prompt: str
    options: list[str]


class ExamReviewTopic(BaseModel):
    topic: str
    correct: int
    total: int
    percent: float
    lesson_id: str | None = None  # bài học cùng tên trong app (mở /lesson?topic=...), None khi chủ đề không khớp bài nào
    lesson_name: str | None = None


class ExamReviewItem(BaseModel):
    question_id: uuid.UUID
    position: int
    prompt: str
    options: list[str]
    answer: str | None
    correct_answers: list[str]
    is_correct: bool
    explanation: str
    topic: str


class ExamResult(BaseModel):
    score: int
    max_score: int
    percent: float
    review_topics: list[ExamReviewTopic]
    review: list[ExamReviewItem]


class ExamPreviousScore(BaseModel):
    score: int
    max_score: int
    completed_at: datetime


class ExamAttemptRead(BaseModel):
    attempt_id: uuid.UUID
    paper_id: uuid.UUID
    title: str
    level_code: str
    duration_minutes: int | None
    status: str
    kind: Literal["full", "review"]  # review = chỉ làm lại các câu chưa đúng của một lần trước
    started_at: datetime
    completed_at: datetime | None
    deadline_at: datetime | None  # thi thử có giờ; None = luyện tự do
    server_now: datetime  # để máy người học bù chênh lệch đồng hồ khi đếm ngược
    can_retry: bool
    time_up: bool  # đã nộp lúc hết giờ (tự nộp)
    elapsed_seconds: int | None
    previous: ExamPreviousScore | None  # lần làm cả đề gần nhất trước lượt này
    questions: list[ExamQuestionRead] | None
    answers: dict[str, str]
    result: ExamResult | None


class ExamHistoryItem(BaseModel):
    attempt_id: uuid.UUID
    paper_id: uuid.UUID
    title: str
    level_code: str
    kind: Literal["full", "review"]
    score: int
    max_score: int
    completed_at: datetime
