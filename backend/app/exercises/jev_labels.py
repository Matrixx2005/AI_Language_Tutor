"""Bước 7 (sau đăng ký): Jev GỢI Ý nhãn cho người duyệt — không bao giờ tự sửa nội dung người học thấy.

Hướng 1 — tag_exercise: bài tập do AI sinh thuộc bài học nào, cấp độ nào (chỉ gửi nội dung bài tập).
Hướng 2 — classify_error: bài làm sai thuộc loại lỗi nào trong error_taxonomy (gửi câu hỏi, câu trả lời đã che PII,
đáp án tham chiếu; chỉ tài khoản người lớn — người gọi lọc). Không gửi user_id/email/age_group/attempt_id.

Mọi lỗi (HTTP, hết giờ, phản hồi hỏng) → None và nghỉ 60 giây. Jev chọn id ngoài danh sách → None, KHÔNG tự đổi
thành "other". Kết quả chỉ được ghi vào ai_labels với trạng thái unreviewed (app.services.ai_labels.record).
Không ghi log nội dung gửi đi hay phản hồi. Ghim jev-1.16.0: đổi phiên bản thì phải đo lại (scripts/measure_jev_labels.py).
"""
from __future__ import annotations

import time
from collections.abc import Mapping, Sequence
from typing import NamedTuple

import httpx2

from app.retrieval.jev import JevSettings

URL = "https://api.typesafe.ai/v1/systemone"
COOLDOWN_SECONDS = 60
SUMMARY_CHARS = 220
LEVELS = ("A1", "A2", "B1")


class ExerciseTag(NamedTuple):
    document_id: str
    document_p: float
    level: str
    level_p: float


class ErrorTag(NamedTuple):
    error_type: str
    probability: float


class _Unknown(Exception):
    """Jev trả id ngoài danh sách: không phải lỗi dịch vụ, không nghỉ."""


def _choice(answers: dict, name: str, allowed: Mapping[str, object] | Sequence[str]) -> tuple[str, float]:
    chosen = str(answers[name]["choice"])
    if chosen not in allowed:
        raise _Unknown(name)
    return chosen, float(answers[name]["probabilities"][chosen])


class JevLabeler:
    def __init__(self, key: str, model: str, timeout: float, http_client: httpx2.Client | None = None) -> None:
        self.model = model
        self._http = http_client or httpx2.Client(timeout=timeout)
        self._headers = {"Authorization": f"Bearer {key}"}
        self._paused_until = 0.0

    def __repr__(self) -> str:
        return "JevLabeler()"

    def resume(self) -> None:
        self._paused_until = 0.0

    def _ask(self, state: dict, questions: dict) -> dict | None:
        if time.monotonic() < self._paused_until:
            return None
        try:
            response = self._http.post(URL, headers=self._headers, json={"model": self.model, "state": state, "questions": questions})
            if response.status_code != 200:
                raise ValueError("http")
            answers = response.json()["answers"]
            if not isinstance(answers, dict):
                raise TypeError("answers")
            return answers
        except (httpx2.HTTPError, ValueError, KeyError, TypeError, AttributeError):
            self._paused_until = time.monotonic() + COOLDOWN_SECONDS
            return None

    def _parse(self, read):
        try:
            return read()
        except _Unknown:
            return None
        except (KeyError, ValueError, TypeError, AttributeError):  # phản hồi thiếu trường → coi như lỗi dịch vụ
            self._paused_until = time.monotonic() + COOLDOWN_SECONDS
            return None

    def tag_exercise(self, text: str, lessons: Mapping[str, str], levels: Sequence[str] = LEVELS) -> ExerciseTag | None:
        """lessons: document_id → mô tả ngắn (tiêu đề + đoạn đầu). Một lần gọi, hai câu hỏi choice."""
        if not text.strip() or not lessons or not levels:
            return None
        questions = {
            "lesson": {
                "type": "choice",
                "instructions": "`exercise` is an English exercise for Vietnamese learners. Which lesson teaches the grammar point it practises?",
                "criteria": {i: str(d)[:SUMMARY_CHARS] for i, d in lessons.items()},
            },
            "level": {
                "type": "choice",
                "instructions": "Which CEFR level does `exercise` fit best?",
                "criteria": {lv: f"CEFR {lv}" for lv in levels},
            },
        }
        answers = self._ask({"exercise": text}, questions)
        if answers is None:
            return None

        def read() -> ExerciseTag:
            doc, doc_p = _choice(answers, "lesson", lessons)
            level, level_p = _choice(answers, "level", levels)
            return ExerciseTag(doc, doc_p, level, level_p)
        return self._parse(read)

    def classify_error(self, question: str, answer: str, reference: str, taxonomy: Mapping[str, str]) -> ErrorTag | None:
        """taxonomy: id loại lỗi → mô tả. Người gọi đã che PII trong answer và chỉ gửi bài làm của người lớn."""
        if not answer.strip() or not taxonomy:
            return None
        questions = {"error_type": {
            "type": "choice",
            "instructions": "A Vietnamese learner answered `question` with `learner_answer`; a correct answer is `reference`. "
                            "Which kind of mistake is the main error in `learner_answer`?",
            "criteria": {i: str(d)[:SUMMARY_CHARS] for i, d in taxonomy.items()},
        }}
        answers = self._ask({"question": question, "learner_answer": answer, "reference": reference}, questions)
        if answers is None:
            return None
        return self._parse(lambda: ErrorTag(*_choice(answers, "error_type", taxonomy)))


def make_labeler() -> JevLabeler | None:
    """Chỉ script gọi (sau cờ --i-know-real-jev). None = chưa có key. Không cache: mỗi lần chạy script một client."""
    settings = JevSettings()
    return JevLabeler(settings.key, settings.jev_model, settings.jev_timeout_seconds) if settings.key else None
