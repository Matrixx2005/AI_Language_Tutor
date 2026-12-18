"""Máy tự chọn cách trả lời cho gia sư (hàm thuần, 0 LLM): khi nào tra bài học, khi nào AI trả lời thẳng.

Chỉ dùng khi yêu cầu KHÔNG ghi rõ `rag_mode` và máy chủ đã bật RAG. Đánh giá luôn ghi rõ `rag_mode` nên không đi qua đây.

Vì sao chọn như vậy (đo trên dev v2 và câu tự soạn, KHÔNG dùng tập test; mẫu nhỏ, là quy tắc kinh nghiệm):
- Tra bằng `dense`: người học hỏi tiếng Việt, bài học tiếng Anh, BM25 gần như không giúp được.
- `explain`: ngưỡng thấp 0,44 — chỉ 1/71 câu ngữ pháp dev bị mất nguồn, đủ bỏ phần lớn câu ngoài ngữ pháp.
- Hỏi nghĩa từ, dịch, so sánh: ngưỡng 0,50 — "must và have to" vẫn có bài học, "big và large" thì không.
- Có TYPESAFE_API_KEY: Jev chọn bài (đúng 71/71 câu dev, dense 53/71), dùng được cả cho `analyze_text`. Không có key hoặc Jev lỗi
  thì theo các quy tắc còn lại.
- `analyze_text` không có Jev: không tra. Tìm bằng chính câu của người học hay ra sai bài, kéo theo lỗi lưu vào sổ gắn nhầm bài.
"""
from __future__ import annotations

import re
from typing import NamedTuple

from app.llm.tutor_v2 import detect_tutor_mode

EXPLAIN_MIN_SCORE = 0.44
OTHER_MIN_SCORE = 0.50
_AI_ONLY_MODES = frozenset({"analyze_text", "vocab", "check_translation"})
_SMALL_TALK = re.compile(r"^\s*(xin chào|chào|hello|hi|hey|good (morning|afternoon|evening)|cảm ơn|cám ơn|thanks|thank you|tạm biệt|bye)\b", re.IGNORECASE)
_SMALL_TALK_MAX_WORDS = 5


class AutoChoice(NamedTuple):
    mode: str
    min_score: float | None = None  # điểm bài hạng 1 thấp hơn thì bỏ tài liệu, AI trả lời thẳng
    ask_jev: bool = False  # nên hỏi Jev trước (nếu đã có key); `mode` là cách dùng khi không hỏi được


def choose_rag_mode(tutor_mode: str, content: str) -> AutoChoice:
    """`tutor_mode` là nút người học đã chọn (chế độ hiệu lực)."""
    if tutor_mode == "explain_attempt":
        return AutoChoice("dense")  # dùng đúng bài học nguồn của bài làm, không phải tìm
    if tutor_mode in _AI_ONLY_MODES:
        return AutoChoice("llm_only", ask_jev=tutor_mode == "analyze_text")
    if _SMALL_TALK.match(content) and len(content.split()) <= _SMALL_TALK_MAX_WORDS:
        return AutoChoice("llm_only")
    if tutor_mode == "compare" or detect_tutor_mode(content) in ("vocab", "check_translation"):
        return AutoChoice("dense", OTHER_MIN_SCORE, ask_jev=True)
    return AutoChoice("dense", EXPLAIN_MIN_SCORE, ask_jev=True)
