"""Jev chấm SƠ BỘ câu dịch Việt→Anh (đúng/sai + xác suất) trước khi gọi Gemini.

Chỉ dùng để TIẾT KIỆM lượt Gemini khi Jev rất chắc bài làm đúng; mọi trường hợp còn lại vẫn do Gemini chấm.
Mặc định TẮT (JEV_PREGRADE_ENABLED=false). Đo trên benchmark (lỗi giả lập, nhãn chưa duyệt): chưa phải bằng chứng
trên bài làm thật, nên phải đo lại ngưỡng trước khi bật cho người học. Không ghi log nội dung bài làm.
Người gọi phải che PII trước (submit_attempt đã che).
"""
from __future__ import annotations

import time
from functools import lru_cache

import httpx2
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.config import PROJECT_ROOT

URL = "https://api.typesafe.ai/v1/systemone"
CORRECT_MIN = 0.9  # chỉ khi xác suất "đúng" >= ngưỡng này mới bỏ qua Gemini
COOLDOWN_SECONDS = 60


class JevPregradeSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    typesafe_api_key: SecretStr | None = None
    jev_model: str = "jev-1.16.0"
    jev_timeout_seconds: float = Field(default=3.0, gt=0, le=30)
    jev_pregrade_enabled: bool = False
    jev_pregrade_correct_min: float = Field(default=CORRECT_MIN, ge=0.5, le=1.0)


class JevPregrader:
    def __init__(self, key: str, model: str, timeout: float, correct_min: float = CORRECT_MIN,
                 http_client: httpx2.Client | None = None) -> None:
        self._model, self._min = model, correct_min
        self._http = http_client or httpx2.Client(timeout=timeout)
        self._headers = {"Authorization": f"Bearer {key}"}
        self._paused_until = 0.0

    def __repr__(self) -> str:
        return "JevPregrader()"

    def resume(self) -> None:
        self._paused_until = 0.0

    def probability(self, source_vi: str, answer: str) -> float | None:
        """Xác suất Jev cho rằng câu dịch đúng; None = không có câu trả lời, đang nghỉ sau lỗi, hoặc lỗi."""
        if time.monotonic() < self._paused_until or not answer.strip():
            return None
        body = {
            "model": self._model,
            "state": {"exercise_type": "translate_vi_en", "question": source_vi, "learner_answer": answer},
            "questions": {"is_correct": {
                "type": "noul",
                "instructions": "A Vietnamese learner translated `question` into English as `learner_answer`. "
                                "Is the translation correct in grammar, spelling and meaning?"}},
        }
        try:
            response = self._http.post(URL, headers=self._headers, json=body)
            if response.status_code != 200:
                raise ValueError("http")
            return float(response.json()["answers"]["is_correct"]["noul"])
        except (httpx2.HTTPError, ValueError, KeyError, TypeError, AttributeError):
            self._paused_until = time.monotonic() + COOLDOWN_SECONDS
            return None

    def is_confidently_correct(self, source_vi: str, answer: str) -> bool:
        """True chỉ khi Jev rất chắc câu dịch đúng. Mọi lỗi/không chắc → False (để Gemini chấm)."""
        p = self.probability(source_vi, answer)
        return p is not None and p >= self._min


@lru_cache
def get_pregrader() -> JevPregrader | None:
    """None = tắt hoặc chưa có key."""
    s = JevPregradeSettings()
    key = s.typesafe_api_key.get_secret_value().strip() if s.typesafe_api_key else ""
    if not (s.jev_pregrade_enabled and key):
        return None
    return JevPregrader(key, s.jev_model, s.jev_timeout_seconds, s.jev_pregrade_correct_min)
