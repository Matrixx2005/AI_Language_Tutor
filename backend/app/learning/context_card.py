"""Tuần 13 (A1 — sau đăng ký, sản phẩm, KHÔNG thuộc thí nghiệm): thẻ ngữ cảnh người học.

Hàm thuần: không DB, không HTTP, không LLM. Cùng đầu vào → cùng đầu ra.
Thẻ CHỈ chứa: trình độ CEFR, nhóm tuổi, mã lỗi, tên bài, con số, và một dòng tóm tắt phiên trước do hệ thống tự
dựng từ dữ liệu có cấu trúc (SessionHint). KHÔNG có tên thật, email, văn bản gốc do người học gõ.
Taxonomy lỗi CHƯA DUYỆT → nhãn lỗi trong thẻ luôn ghi là "gợi ý" (suggestion).
"""
from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from app.llm.safety import redact_pii

ERROR_WINDOW_DAYS = 14
ERROR_HALF_LIFE_DAYS = 7.0  # lỗi 7 ngày trước nặng bằng nửa lỗi hôm nay
MAX_TOP_ERRORS = 3
MAX_WEAK_LESSONS = 2
WEAK_MASTERY_BELOW = 0.60  # khớp recommendations.WEAK_MASTERY
SESSION_HINT_MAX_CHARS = 120  # mã kịch bản + số lượt + mã lỗi; không bao giờ là văn bản tự do
TITLE_MAX_CHARS = 60
DEFAULT_MAX_CHARS = 600

_CODE = re.compile(r"^[a-z][a-z0-9_]{0,39}$")  # mã lỗi taxonomy: chữ thường + gạch dưới
_LEVEL = re.compile(r"^[A-C][12]$")
_AGE_GROUPS = ("child", "teen", "adult")
# Chỉ giữ chữ (kể cả tiếng Việt), số, khoảng trắng và vài dấu câu an toàn; mọi thứ khác bị bỏ.
_UNSAFE_CHARS = re.compile(r"[^0-9A-Za-zÀ-ỹ ,.:;/()\-]")
_PII_MARK = re.compile(r"\[[^\]]{0,20}đã ẩn\]")  # dấu che của redact_pii


@dataclass(frozen=True)
class MasteryInput:
    document_id: str
    mastery: float  # đã áp dụng quên (caller tính)
    title: str = ""


@dataclass(frozen=True)
class ErrorInput:
    error_type: str
    created_at: datetime


@dataclass(frozen=True)
class SessionHint:
    """Tóm tắt phiên trước CÓ CẤU TRÚC (không nhận chuỗi tự do → không thể lọt văn bản/tên do người học gõ)."""

    scenario_id: str
    turns: int
    top_error: str = ""


@dataclass(frozen=True)
class WeakLesson:
    document_id: str
    title: str
    mastery: float


@dataclass(frozen=True)
class ContextCard:
    level_code: str = ""
    age_group: str = "adult"
    top_errors: tuple[str, ...] = ()
    weak_lessons: tuple[WeakLesson, ...] = ()
    review_count: int = 0
    session_hint: str = ""

    @property
    def is_empty(self) -> bool:
        return not (self.top_errors or self.weak_lessons or self.review_count or self.session_hint)


def _clean_text(text: str, limit: int) -> str:
    text = _PII_MARK.sub("", redact_pii(str(text or "")))
    text = _UNSAFE_CHARS.sub(" ", text)
    return " ".join(text.split())[:limit].strip()


def _render_hint(hint: SessionHint | None, valid_codes: set[str] | None) -> str:
    if not isinstance(hint, SessionHint) or not _CODE.fullmatch(str(hint.scenario_id or "")):
        return ""
    turns = max(0, min(int(hint.turns or 0), 99))
    text = f"practiced {hint.scenario_id} ({turns} turns)"
    err = str(hint.top_error or "")
    if _CODE.fullmatch(err) and (valid_codes is None or err in valid_codes):
        text += f", main mistake (suggestion): {err}"
    return text[:SESSION_HINT_MAX_CHARS]


def error_weight(created_at: datetime, now: datetime) -> float:
    """Trọng số suy giảm theo thời gian: 2^(−tuổi/7 ngày) trong cửa sổ 14 ngày; ngoài cửa sổ/tương lai → 0."""
    age_days = (now - created_at).total_seconds() / 86400
    if age_days < 0 or age_days > ERROR_WINDOW_DAYS:
        return 0.0
    return 2 ** (-age_days / ERROR_HALF_LIFE_DAYS)


def top_error_codes(events: Iterable[ErrorInput], now: datetime, valid_codes: Iterable[str] | None = None) -> tuple[str, ...]:
    allowed = set(valid_codes) if valid_codes is not None else None
    scores: dict[str, float] = {}
    for ev in events:
        code = str(ev.error_type or "")
        if not _CODE.fullmatch(code) or (allowed is not None and code not in allowed):
            continue
        w = error_weight(ev.created_at, now)
        if w > 0:
            scores[code] = scores.get(code, 0.0) + w
    ranked = sorted(scores.items(), key=lambda kv: (-round(kv[1], 9), kv[0]))
    return tuple(code for code, _ in ranked[:MAX_TOP_ERRORS])


def weakest_lessons(rows: Iterable[MasteryInput]) -> tuple[WeakLesson, ...]:
    weak = [r for r in rows if r.mastery < WEAK_MASTERY_BELOW]
    weak.sort(key=lambda r: (round(r.mastery, 9), r.document_id))
    out = []
    for r in weak[:MAX_WEAK_LESSONS]:
        title = _clean_text(r.title, TITLE_MAX_CHARS) or _clean_text(r.document_id, TITLE_MAX_CHARS)
        out.append(WeakLesson(document_id=r.document_id, title=title, mastery=round(max(0.0, min(1.0, r.mastery)), 2)))
    return tuple(out)


def build_context_card(
    profile,
    mastery_rows: Iterable[MasteryInput],
    error_events: Iterable[ErrorInput],
    review_items: int | Iterable,
    session_hint: SessionHint | None,
    now: datetime,
    *,
    valid_error_codes: Iterable[str] | None = None,
) -> ContextCard:
    """`profile` chỉ được đọc 2 thuộc tính: current_level_code, age_group (mọi trường khác bị bỏ qua).
    `session_hint` chỉ nhận SessionHint; chuỗi tự do hay kiểu khác → bỏ qua."""
    level = str(getattr(profile, "current_level_code", "") or "") if profile is not None else ""
    level = level if _LEVEL.fullmatch(level) else ""
    age = str(getattr(profile, "age_group", "") or "") if profile is not None else ""
    age = age if age in _AGE_GROUPS else "adult"
    allowed = set(valid_error_codes) if valid_error_codes is not None else None
    count = review_items if isinstance(review_items, int) else sum(1 for _ in (review_items or ()))
    return ContextCard(
        level_code=level,
        age_group=age,
        top_errors=top_error_codes(error_events or (), now, allowed),
        weak_lessons=weakest_lessons(mastery_rows or ()),
        review_count=max(0, int(count)),
        session_hint=_render_hint(session_hint, allowed),
    )


def render_card_text(card: ContextCard, max_chars: int = DEFAULT_MAX_CHARS) -> str:
    """Đoạn ngắn dán vào system prompt. Luôn ≤ max_chars (bỏ dòng ít quan trọng trước, rồi mới cắt cứng)."""
    head = [
        "Learner card (from this app's records; adapt to it silently, never quote it as data):",
        f"- Level: {card.level_code or 'unknown'}; age group: {card.age_group}",
    ]
    optional = []
    if card.top_errors:
        optional.append(f"- Recurring mistake types (suggestion, unreviewed labels): {', '.join(card.top_errors)}")
    if card.weak_lessons:
        optional.append("- Weakest lessons: " + "; ".join(f"{w.title} ({w.mastery:.2f})" for w in card.weak_lessons))
    if card.review_count:
        optional.append(f"- Words in review: {card.review_count}")
    if card.session_hint:
        optional.append(f"- Last session: {card.session_hint}")
    if not optional:
        optional.append("- New learner: no history yet.")
    tail = ["If the topic fits, add at most one short tip on these points."]
    lines = head + optional + tail
    while len("\n".join(lines)) > max_chars and len(lines) > len(head) + 1:
        lines.pop(-2)  # bỏ dòng tùy chọn cuối cùng (giữ câu kết)
    text = "\n".join(lines)
    if len(text) > max_chars:
        text = text[: max(0, max_chars - 1)].rstrip() + "…" if max_chars > 0 else ""
    return text
