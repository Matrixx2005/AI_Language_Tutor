"""Ghi nhận sử dụng LLM (Tuần 6A, C0.1): MỘT điểm chung ở tầng ứng dụng — không nhồi vào provider.

- `TrackedLLM` bọc LLMService: mỗi lời gọi THẬT (consumes_quota=True) ghi một dòng `llm_usage` với purpose
  (chat | grading | generation | rewrite | other), model, user_id, trạng thái và token. Nhà cung cấp giả lập (fake) không ghi.
- `LLM_GLOBAL_PER_DAY` đếm từ bảng này (tổng `calls`, gồm thử lại/model dự phòng) theo ngày địa phương USER_TIMEZONE.
- Ghi bằng `db` của request NGAY SAU khi lời gọi kết thúc (không có giao dịch nào mở trong lúc gọi LLM).
"""
from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.llm.errors import LLMError
from app.models import LlmUsage

PURPOSES = ("chat", "grading", "generation", "rewrite", "other")


def record_usage(db: Session, *, purpose: str, status: str, model_id: str | None, user_id: uuid.UUID | None = None,
                 language_code: str | None = None, calls: int = 1, input_tokens: int | None = None,
                 output_tokens: int | None = None, error_code: str | None = None) -> None:
    if purpose not in PURPOSES:
        purpose = "other"
    db.add(LlmUsage(purpose=purpose, status=status, model_id=model_id, user_id=user_id, language_code=language_code,
                    calls=max(1, calls), input_tokens=input_tokens, output_tokens=output_tokens, error_code=error_code))
    db.commit()


class TrackedLLM:
    """Có cùng giao diện generate()/consumes_quota với LLMService; thêm ghi nhận sử dụng."""

    def __init__(self, llm, db: Session, *, purpose: str, user_id: uuid.UUID | None = None, language_code: str | None = None):
        self.llm, self.db, self.purpose, self.user_id, self.language_code = llm, db, purpose, user_id, language_code

    @property
    def consumes_quota(self) -> bool:
        return getattr(self.llm, "consumes_quota", True)

    def __getattr__(self, name):  # model, max_retries... chuyển tiếp cho LLMService
        return getattr(self.llm, name)

    def generate(self, request):
        try:
            result = self.llm.generate(request)
        except LLMError as error:
            if self.consumes_quota:
                record_usage(self.db, purpose=self.purpose, status="error", model_id=getattr(self.llm, "model", None),
                             user_id=self.user_id, language_code=self.language_code, error_code=error.code)
            raise
        if self.consumes_quota:
            record_usage(self.db, purpose=self.purpose, status="ok", model_id=result.model, user_id=self.user_id,
                         language_code=self.language_code, calls=result.attempts or 1,
                         input_tokens=result.input_tokens, output_tokens=result.output_tokens)
        return result


def llm_calls_between(db: Session, start, end) -> int:
    return int(db.scalar(select(func.coalesce(func.sum(LlmUsage.calls), 0)).where(LlmUsage.ts >= start, LlmUsage.ts < end)) or 0)
