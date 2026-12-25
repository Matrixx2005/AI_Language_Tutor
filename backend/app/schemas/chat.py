from __future__ import annotations

import unicodedata
import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, computed_field, field_validator

MAX_MESSAGE_LINES = 100

# Trần cứng chống gói tin khổng lồ; giới hạn thật (CHAT_MAX_MESSAGE_CHARS) kiểm ở service.
MessageText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000)]


class ChatSessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    session_id: uuid.UUID
    language_code: str
    level_code: str | None
    retrieval_mode: str
    title: str | None
    created_at: datetime
    updated_at: datetime


class ChatMessageCreate(BaseModel):
    """An toàn đầu vào ở mức tối thiểu: bỏ ký tự điều khiển/NUL (giữ xuống dòng và tab), chuẩn hóa
    xuống dòng, giới hạn số dòng. KHÔNG lọc từ khóa kiểu "ignore instructions": chống prompt
    injection dựa vào cấu trúc (nội dung người dùng chỉ nằm trong danh sách tin nhắn)."""

    model_config = ConfigDict(extra="forbid")

    content: MessageText
    # Chế độ trả lời cho riêng tin này; bỏ trống = RAG_MODE của máy chủ. Giá trị lạ → 422.
    rag_mode: Literal["llm_only", "dense", "hybrid"] | None = None
    # Tuần 9 (A1): chế độ gia sư (mặc định None/'explain' = hành vi cũ; 'auto' = bộ phát hiện luật).
    tutor_mode: Literal[
        "explain", "analyze_text", "vocab", "compare", "check_translation", "explain_attempt", "auto"
    ] | None = None
    # C5: "giải thích lỗi của tớ" — bài làm của chính người hỏi, đã chấm xong.
    attempt_id: uuid.UUID | None = None

    @field_validator("content", mode="before")
    @classmethod
    def _strip_control_characters(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        value = value.replace("\r\n", "\n").replace("\r", "\n")
        return "".join(ch for ch in value if ch in "\n\t" or unicodedata.category(ch) != "Cc")

    @field_validator("content")
    @classmethod
    def _limit_lines(cls, value: str) -> str:
        if value.count("\n") + 1 > MAX_MESSAGE_LINES:
            raise ValueError(f"Tin nhắn có tối đa {MAX_MESSAGE_LINES} dòng")
        return value


class SourceRead(BaseModel):
    """Tài liệu đã truy xuất cho một câu trả lời RAG; `n` là số dùng trong trích dẫn [n]."""

    n: int
    document_id: str
    title: str
    level: str
    rank: int
    score: float
    text: str
    cited: bool


class ChatMessageRead(BaseModel):
    """Không trả model/token/độ trễ cho frontend (chi tiết nội bộ, chỉ lưu DB)."""

    model_config = ConfigDict(from_attributes=True)

    message_id: uuid.UUID
    role: str
    content: str
    status: str
    error_code: str | None
    truncated: bool
    created_at: datetime
    rag_mode: str | None = None  # chế độ THỰC SỰ dùng (llm_only khi hạ cấp); None ở dòng người dùng
    rag_fallback: bool = False
    rag_low_confidence: bool = False  # B1: tài liệu không đủ tin cậy → trả lời "không thấy trong bài học"
    sources: list[SourceRead] | None = None
    citations: dict[str, Any] | None = Field(default=None, exclude=True)

    @computed_field
    @property
    def invalid_citations(self) -> list[int]:
        """Số [n] mà AI viết nhưng không thuộc tập đã truy xuất (đã bị xóa khỏi `content`)."""
        return list((self.citations or {}).get("invalid", []))


class ChatTurnRead(BaseModel):
    user_message: ChatMessageRead
    assistant_message: ChatMessageRead
    has_citations: bool = Field(default=False, description="Câu trả lời có ít nhất một trích dẫn [n] hợp lệ")
    pii_redacted: bool = Field(default=False, description="Email/số điện thoại/CCCD trong câu hỏi đã được che trước khi gửi AI")
    output_filtered: bool = Field(default=False, description="Câu trả lời gốc đã được bộ lọc an toàn thay thế")
    tutor_mode: str = Field(default="explain", description="Chế độ gia sư thực tế đã áp dụng")
    analysis: dict[str, Any] | None = Field(default=None, description="Kết quả phân tích có cấu trúc cho analyze_text")
    analysis_unstructured: bool = Field(default=False, description="True khi analyze_text không dựng được JSON hợp lệ sau lần sinh lại")
    vocab_examples: list[dict[str, Any]] | None = Field(default=None, description="Ví dụ từ vựng đã kiểm từ Tatoeba (mode vocab)")
    vocab_word: str | None = Field(default=None, description="Từ người học vừa hỏi (mode vocab), để lưu vào Từ vựng")


class ChatQuotaQuery(BaseModel):
    """Không nhận tham số nào: gửi kèm user_id hay tham số lạ → 422."""

    model_config = ConfigDict(extra="forbid")


class ChatQuotaRead(BaseModel):
    """Lượt hỏi gia sư hôm nay của chính người gọi. `limit`/`remaining` = None khi máy chủ tắt giới hạn ngày."""

    model_config = ConfigDict(extra="forbid")

    used: int = Field(ge=0)
    limit: int | None = Field(ge=1)
    remaining: int | None = Field(ge=0)
    resets_at: datetime


class RagConfigRead(BaseModel):
    default_mode: str
    modes: list[str]
    top_k: int
    show_picker: bool = False
