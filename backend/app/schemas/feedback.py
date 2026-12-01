from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class FeedbackIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_type: Literal["chat_message", "exercise_attempt"]
    target_id: uuid.UUID
    rating: Literal["up", "down"]
    comment: str | None = Field(default=None, max_length=300)


class FeedbackRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    feedback_id: uuid.UUID
    target_type: str
    target_id: uuid.UUID
    rating: str
    comment: str | None
    rag_mode: str | None
    exercise_type: str | None
    updated_at: datetime
