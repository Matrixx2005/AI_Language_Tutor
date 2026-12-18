"""Jev (TypeSafe AI) chọn bài học khớp câu hỏi. Module DUY NHẤT đọc TYPESAFE_API_KEY.

Jev không viết văn bản: nhận câu hỏi + danh sách bài, trả bài hợp nhất và xác suất "có bài nào dạy điều này không".
Tài liệu: https://docs.typesafe.ai/api (POST /v1/systemone), đối chiếu ngày 2026-12-17.
Người gọi phải che PII trước. Không ghi log câu hỏi, key hay nội dung phản hồi.
"""
from __future__ import annotations

import time
from functools import lru_cache
from typing import NamedTuple

import httpx2
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.config import PROJECT_ROOT
from app.retrieval.corpus import load_lessons
from app.retrieval.types import RetrievedDoc

URL = "https://api.typesafe.ai/v1/systemone"
COOLDOWN_SECONDS = 60  # vừa lỗi thì nghỉ một lúc, không bắt mọi câu hỏi chờ hết thời gian
SUMMARY_CHARS = 220
# Đo trên dev (2026-12-17, jev-1.16.0): dưới 0,3 thì bỏ nhầm 1/71 câu có bài, loại đúng 7/7 câu ngoài kho.
COVERED_MIN = 0.3
# Bài thứ 2, 3 chỉ kèm theo khi Jev cũng thấy khá liên quan (câu so sánh hai cấu trúc).
EXTRA_MIN_PROBABILITY = 0.1
MAX_LESSONS = 3


class JevError(Exception):
    """Jev không dùng được lúc này; người gọi quay về cách chọn bài cũ."""


class LessonPick(NamedTuple):
    document_id: str
    probability: float  # độ chắc của bài được chọn
    covered: float  # xác suất có bài học nào dạy đúng điều được hỏi
    others: tuple[tuple[str, float], ...] = ()  # các bài còn lại đáng xem, chắc nhất trước


class JevSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    typesafe_api_key: SecretStr | None = None
    jev_model: str = "jev-1.16.0"  # ghim phiên bản: đổi phiên bản thì phải đo lại ngưỡng
    jev_timeout_seconds: float = Field(default=3.0, gt=0, le=30)

    @property
    def key(self) -> str:
        return self.typesafe_api_key.get_secret_value().strip() if self.typesafe_api_key else ""


class JevLessonPicker:
    def __init__(self, key: str, model: str, timeout: float, http_client: httpx2.Client | None = None) -> None:
        self._model = model
        self._http = http_client or httpx2.Client(timeout=timeout)
        self._headers = {"Authorization": f"Bearer {key}"}
        self._paused_until = 0.0

    def __repr__(self) -> str:
        return "JevLessonPicker()"

    def resume(self) -> None:
        self._paused_until = 0.0

    def pick(self, question: str, language_code: str) -> LessonPick:
        if time.monotonic() < self._paused_until:
            raise JevError("cooldown")
        lessons = {x.document_id: x for x in load_lessons(language_code)}
        if not lessons:
            raise JevError("no_lessons")
        body = {
            "model": self._model,
            "state": {"question": question, "lessons": [x.title for x in lessons.values()]},
            "questions": {
                "lesson": {
                    "type": "choice",
                    "instructions": "A Vietnamese learner of English asked `question`. Which lesson teaches the grammar point needed to answer it?",
                    "criteria": {i: f"{x.title}. {x.content[:SUMMARY_CHARS]}" for i, x in lessons.items()},
                },
                "covered": {
                    "type": "noul",
                    "instructions": "Is `question` about an English grammar point that one of the `lessons` teaches? Answer no for greetings, "
                                    "word meanings, pronunciation, translation requests, or grammar points missing from `lessons`.",
                },
            },
        }
        try:
            response = self._http.post(URL, headers=self._headers, json=body)
            if response.status_code != 200:
                raise JevError(f"http_{response.status_code}")
            answers = response.json()["answers"]
            chosen = answers["lesson"]["choice"]
            probabilities = {str(k): float(v) for k, v in answers["lesson"]["probabilities"].items()}
            others = sorted(((k, p) for k, p in probabilities.items() if k != chosen and k in lessons and p >= EXTRA_MIN_PROBABILITY), key=lambda x: -x[1])
            pick = LessonPick(chosen, probabilities[chosen], float(answers["covered"]["noul"]), tuple(others[:MAX_LESSONS - 1]))
        except JevError:
            self._paused_until = time.monotonic() + COOLDOWN_SECONDS
            raise
        except (httpx2.HTTPError, ValueError, KeyError, TypeError, AttributeError) as exc:
            self._paused_until = time.monotonic() + COOLDOWN_SECONDS
            raise JevError(type(exc).__name__) from None
        if pick.document_id not in lessons:
            raise JevError("unknown_lesson")
        return pick

    def find_lessons(self, question: str, language_code: str) -> list[RetrievedDoc]:
        """Bài học để gia sư dựa vào; [] = không bài nào dạy điều này. Lỗi → JevError."""
        pick = self.pick(question, language_code)
        if pick.covered < COVERED_MIN:
            return []
        lessons = {x.document_id: x for x in load_lessons(language_code)}
        ranked = [(pick.document_id, pick.probability), *pick.others]
        return [
            RetrievedDoc(document_id=i, title=lessons[i].title, level=lessons[i].level, score=p, text=lessons[i].content, rank=n, chunk_id=f"{i}#1")
            for n, (i, p) in enumerate(ranked, start=1)
        ]


@lru_cache
def get_lesson_picker() -> JevLessonPicker | None:
    """None = chưa dán key."""
    settings = JevSettings()
    return JevLessonPicker(settings.key, settings.jev_model, settings.jev_timeout_seconds) if settings.key else None
