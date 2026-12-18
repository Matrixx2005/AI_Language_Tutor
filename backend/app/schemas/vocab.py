"""Schema đầu vào của trang Từ vựng (`extra='forbid'`)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class VocabWordIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    word: str = Field(min_length=1, max_length=64)
    meaning_vi: str = Field(default="", max_length=120)
    example_en: str = Field(default="", max_length=200)


class VocabQuizIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["due", "check", "set", "hard"]
    set_id: str | None = Field(default=None, max_length=40)
    words: list[str] = Field(default_factory=list, max_length=20)


class VocabAnswerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: str = Field(min_length=1, max_length=8)
    answer: str = Field(max_length=120)
