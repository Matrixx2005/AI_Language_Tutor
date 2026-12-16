"""Tuần 9 (Phần A — A1–A6): Gia sư AI phân tích sâu (sau đăng ký Tuần 7, tách khỏi H1–H3).

- `TUTOR_MODES`: explain (mặc định = hành vi cũ), analyze_text, vocab, compare, check_translation, explain_attempt.
- `detect_tutor_mode`: bộ phát hiện luật đơn giản (0 lời gọi LLM).
- `TextAnalysisResult` + `parse_and_validate_analysis`: kiểm lược đồ JSON chặt, lọc mã lỗi theo taxonomy,
  ép quy tắc "câu đúng thì không báo lỗi", chỉ giữ trích dẫn RAG hợp lệ.
- `render_analysis_plain_text`: dựng văn bản thuần thân thiện (không Markdown) từ JSON đã kiểm.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.i18n import localize

logger = logging.getLogger("app.tutor_v2")

TutorMode = Literal["explain", "analyze_text", "vocab", "compare", "check_translation", "explain_attempt"]
TUTOR_MODES: tuple[str, ...] = (
    "explain",
    "analyze_text",
    "vocab",
    "compare",
    "check_translation",
    "explain_attempt",
)

ANALYZE_MAX_CHARS = 600
ANALYZE_MAX_SENTENCES = 6
MAX_EXAMPLES_EXPLAIN = 3
MAX_EXAMPLES_V2 = 5
ANALYZE_FALLBACK_VI = (
    "Mình chưa thể phân tích trọn vẹn câu này lúc này. "
    "Bạn hãy bấm gửi lại hoặc tách ngắn câu hơn để mình kiểm tra giúp nhé!"
)

_RAW_JSON_HINT_RE = re.compile(r'^\s*(?:\{|```(?:json)?\s*\{)|"(?:sentences|is_correct|errors|corrected_sentence)"\s*:', re.IGNORECASE)


def looks_like_raw_json(text: str) -> bool:
    """Phát hiện văn bản JSON thô hoặc JSON bị cắt dở để KHÔNG bao giờ đổ thẳng ra bong bóng chat."""
    return bool(_RAW_JSON_HINT_RE.search(text or ""))

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)
_MARKDOWN_CLEAN_RE = re.compile(r"[*`#]")

# Luật phát hiện chế độ đơn giản (không gọi LLM) khi client gửi tutor_mode="auto".
_COMPARE_HINTS = re.compile(
    r"\b(khác nhau|khác gì|so sánh|phân biệt|vs\.?|versus|difference between|compare)\b",
    re.IGNORECASE,
)
_TRANSLATE_HINTS = re.compile(
    r"\b(dịch|bản dịch|translate|translation|sang tiếng anh|sang tiếng việt)\b",
    re.IGNORECASE,
)
_VOCAB_HINTS = re.compile(
    r"\b(nghĩa là gì|từ vựng|có nghĩa|meaning of|what does .+ mean|collocation|đồng nghĩa|trái nghĩa)\b",
    re.IGNORECASE,
)
_ANALYZE_HINTS = re.compile(
    r"\b(sửa câu|kiểm tra câu|phân tích câu|câu này đúng|check my sentence|correct this|fix my sentence|đúng ngữ pháp không)\b",
    re.IGNORECASE,
)


def detect_tutor_mode(content: str, *, has_attempt: bool = False) -> TutorMode:
    """Phát hiện chế độ gia sư bằng luật đơn giản (0 lời gọi LLM). Mặc định trả 'explain'."""
    if has_attempt:
        return "explain_attempt"
    text = content.strip()
    if _ANALYZE_HINTS.search(text):
        return "analyze_text"
    if _TRANSLATE_HINTS.search(text):
        return "check_translation"
    if _COMPARE_HINTS.search(text):
        return "compare"
    if _VOCAB_HINTS.search(text):
        return "vocab"
    return "explain"


def split_sentences_for_analysis(text: str) -> list[str]:
    """Tách đoạn văn thành danh sách câu (tối đa 6 câu cho analyze_text)."""
    parts = [p.strip() for p in _SENTENCE_SPLIT_RE.split(text.strip()) if p.strip()]
    return parts


class SentenceErrorItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    wrong_span: str = Field(min_length=1, max_length=200)
    error_type: str = Field(min_length=1, max_length=64)
    correction: str = Field(min_length=1, max_length=200)
    explanation_vi: str = Field(min_length=1, max_length=400)


class SentenceAnalysis(BaseModel):
    model_config = ConfigDict(extra="ignore")

    sentence: str = Field(min_length=1, max_length=300)
    is_correct: bool
    errors: list[SentenceErrorItem] = Field(default_factory=list, max_length=6)
    corrected_sentence: str | None = Field(default=None, max_length=350)
    note_vi: str = Field(default="", max_length=300)


class CefrEstimate(BaseModel):
    model_config = ConfigDict(extra="ignore")

    level: Literal["A1", "A2", "B1", "B2", "unknown"] = "unknown"
    confidence: Literal["low", "medium", "high"] = "low"
    disclaimer_vi: str = Field(
        default="Đây chỉ là ước lượng tham khảo dựa trên đoạn ngắn bạn gửi.",
        max_length=240,
    )


class TextAnalysisResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    sentences: list[SentenceAnalysis] = Field(min_length=1, max_length=ANALYZE_MAX_SENTENCES)
    strengths_vi: list[str] = Field(min_length=1, max_length=4)
    cefr_estimate: CefrEstimate
    related_lesson_citations: list[int] = Field(default_factory=list, max_length=5)
    self_check_question: str = Field(min_length=1, max_length=300)


def _strip_json_fences(raw_text: str) -> str:
    cleaned = _FENCE_RE.sub("", raw_text.strip()).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        return cleaned[start : end + 1]
    return cleaned


def _clean_plain(text: str) -> str:
    return _MARKDOWN_CLEAN_RE.sub("", text).strip()


def parse_and_validate_analysis(
    raw_text: str,
    *,
    valid_error_types: set[str],
    max_citation: int = 0,
) -> tuple[TextAnalysisResult | None, list[str]]:
    """Kiểm tra JSON đầu ra của `analyze_text`.

    - Chỉ chấp nhận `error_type` nằm trong `valid_error_types` (từ `languages/<code>.yaml`).
      Mã lạ bị LOẠI BỎ và ghi log (không ghi nội dung người học).
    - Ép quy tắc: nếu `is_correct=True` thì `errors=[]` và có ghi chú "Câu này đúng."
    - Chỉ giữ `related_lesson_citations` nằm trong `1..max_citation`.
    """
    try:
        payload = json.loads(_strip_json_fences(raw_text))
        parsed = TextAnalysisResult.model_validate(payload)
    except (ValueError, TypeError, ValidationError):
        return None, []

    dropped_codes: list[str] = []
    sanitized_sentences: list[SentenceAnalysis] = []

    for s in parsed.sentences:
        if s.is_correct:
            # Quy tắc bắt buộc: câu đúng thì KHÔNG báo lỗi.
            note = _clean_plain(s.note_vi) or "Câu này đúng."
            sanitized_sentences.append(
                SentenceAnalysis(
                    sentence=_clean_plain(s.sentence),
                    is_correct=True,
                    errors=[],
                    corrected_sentence=None,
                    note_vi=note,
                )
            )
            continue

        kept_errors: list[SentenceErrorItem] = []
        for err in s.errors:
            if err.error_type not in valid_error_types:
                dropped_codes.append(err.error_type)
                logger.warning("tutor_v2 dropped_unknown_error_type code=%s", err.error_type)
                continue
            kept_errors.append(
                SentenceErrorItem(
                    wrong_span=_clean_plain(err.wrong_span),
                    error_type=err.error_type,
                    correction=_clean_plain(err.correction),
                    explanation_vi=_clean_plain(err.explanation_vi),
                )
            )

        if not kept_errors:
            # Không còn lỗi hợp lệ sau khi lọc taxonomy → không bịa lỗi.
            sanitized_sentences.append(
                SentenceAnalysis(
                    sentence=_clean_plain(s.sentence),
                    is_correct=True,
                    errors=[],
                    corrected_sentence=None,
                    note_vi=_clean_plain(s.note_vi) or "Câu này đúng.",
                )
            )
        else:
            sanitized_sentences.append(
                SentenceAnalysis(
                    sentence=_clean_plain(s.sentence),
                    is_correct=False,
                    errors=kept_errors,
                    corrected_sentence=_clean_plain(s.corrected_sentence) if s.corrected_sentence else None,
                    note_vi=_clean_plain(s.note_vi),
                )
            )

    valid_cites = sorted({n for n in parsed.related_lesson_citations if 1 <= n <= max_citation})
    strengths = [_clean_plain(x) for x in parsed.strengths_vi if _clean_plain(x)] or [
        "Bạn đã cố gắng diễn đạt ý bằng tiếng Anh rất rõ ràng!"
    ]
    disclaimer = _clean_plain(parsed.cefr_estimate.disclaimer_vi)
    if "ước lượng" not in disclaimer.lower() and "estimate" not in disclaimer.lower():
        disclaimer = f"Ước lượng tham khảo: {disclaimer}" if disclaimer else "Đây chỉ là ước lượng tham khảo dựa trên đoạn ngắn bạn gửi."

    result = TextAnalysisResult(
        sentences=sanitized_sentences,
        strengths_vi=strengths,
        cefr_estimate=CefrEstimate(
            level=parsed.cefr_estimate.level,
            confidence=parsed.cefr_estimate.confidence,
            disclaimer_vi=disclaimer,
        ),
        related_lesson_citations=valid_cites,
        self_check_question=_clean_plain(parsed.self_check_question),
    )
    return result, dropped_codes


_CONFIDENCE_VI = {"low": "thấp", "medium": "vừa", "high": "cao"}


def render_analysis_plain_text(analysis: TextAnalysisResult, *, level_code: str = "A2") -> str:
    """Văn bản thuần theo ngôn ngữ người học đang chọn (nội dung tin nhắn được lưu nên dịch ngay tại đây)."""
    text = _render_analysis_vi(analysis, level_code=level_code)
    return "\n".join(localize(line) for line in text.split("\n"))


def _render_analysis_vi(analysis: TextAnalysisResult, *, level_code: str) -> str:
    """Dựng văn bản thuần (không Markdown) từ kết quả phân tích đã kiểm lược đồ."""
    short_mode = level_code in ("A1", "A2")
    lines: list[str] = ["Phân tích từng câu:"]
    for idx, s in enumerate(analysis.sentences, start=1):
        if s.is_correct:
            lines.append(f"- Câu {idx}: \"{s.sentence}\" -> {s.note_vi or 'Câu này đúng.'}")
        else:
            lines.append(f"- Câu {idx}: \"{s.sentence}\"")
            for err in s.errors:
                expl = err.explanation_vi[:180] if short_mode else err.explanation_vi
                lines.append(f"  + Lỗi ({err.error_type}): \"{err.wrong_span}\" -> \"{err.correction}\" ({expl})")
            if s.corrected_sentence:
                lines.append(f"  + Câu gợi ý sửa: {s.corrected_sentence}")

    lines.append("")
    lines.append("Điểm tốt:")
    for st in analysis.strengths_vi:
        lines.append(f"- {st}")

    conf_vi = _CONFIDENCE_VI.get(analysis.cefr_estimate.confidence, "thấp")
    lines.append("")
    lines.append(
        f"Ước lượng trình độ (CEFR): {analysis.cefr_estimate.level} (độ tin cậy: {conf_vi}). "
        f"{analysis.cefr_estimate.disclaimer_vi}"
    )

    if analysis.related_lesson_citations:
        cite_str = ", ".join(f"[{n}]" for n in analysis.related_lesson_citations)
        lines.append(f"Bài học liên quan: {cite_str}")

    lines.append("")
    lines.append(f"Tự kiểm tra: {analysis.self_check_question}")
    return "\n".join(lines)
