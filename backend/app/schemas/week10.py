"""Tuần 10 (A1–A6): Schema Pydantic (mọi đầu vào đều `extra='forbid'`)."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class VocabReviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    word: str = Field(min_length=1, max_length=64)
    remembered: bool
    # Tự đánh giá "gần nhớ": giữ nguyên hộp, ôn lại ngày mai, không tính là quên (ưu tiên hơn `remembered`).
    near: bool = False
    submission_key: str | None = Field(default=None, max_length=64)


class DictationSubmitIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pair_id: str = Field(min_length=1, max_length=64)
    user_text: str = Field(min_length=1, max_length=300)
    listen_count: int = Field(default=1, ge=1, le=50)


class DictationFlagIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pair_id: str = Field(min_length=1, max_length=64)
    reason: str | None = Field(default=None, max_length=200)


class StoryQuizSubmitIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answers: dict[str, str] = Field(min_length=1, max_length=10)
