"""Tuần 12 (Mục 4, sau đăng ký): Gia sư theo nhóm tuổi, nút trả lời nhanh (0 LLM) và 3 tầng 'Chưa hiểu'."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import re

from app.i18n import is_en
from app.learning.error_hints import get_visible_error_hint
from app.learning.lesson_cards import build_quick_lesson_card

_REPO_ROOT = Path(__file__).resolve().parents[3]
_CHILD_PROMPT_PATH = _REPO_ROOT / "prompts" / "en" / "tutor_child.md"

_FORBIDDEN_WORDS = ("sai rồi", "ngu", "tệ", "dốt")
_HEAVY_JARGON = (
    "morphosyntactic",
    "subcategorization",
    "nominalization",
    "mệnh đề quan hệ không xác định",
    "hình thái cú pháp",
)
_PROMPT_LEAK_MARKERS = ("tutor_child.md", "quy tắc bắt buộc:", "system prompt", "chỉ dẫn hệ thống")

# Nút trả lời nhanh cố định theo ngữ cảnh — 0 LLM, KHÔNG bao giờ chèn chữ người dùng gõ.
_QUICK_REPLIES_BY_MODE: dict[str, tuple[dict[str, str], ...]] = {
    "explain_attempt": (
        {"id": "more_example", "label_vi": "Cho mình thêm 1 ví dụ nữa nhé", "action": "not_understood_tier_2"},
        {"id": "simpler", "label_vi": "Giải thích đơn giản hơn được không?", "action": "not_understood_tier_1"},
        {"id": "practice_5", "label_vi": "Luyện 5 câu về lỗi này", "action": "open_practice_set"},
    ),
    "free_chat": (
        {"id": "example", "label_vi": "Cho mình xem ví dụ dễ hiểu nhé", "action": "not_understood_tier_2"},
        {"id": "lesson_card", "label_vi": "Mở thẻ học nhanh của bài này", "action": "not_understood_tier_3"},
    ),
    "grammar_qa": (
        {"id": "simpler", "label_vi": "Nói ngắn gọn hơn giúp mình nhé", "action": "not_understood_tier_1"},
        {"id": "more_example", "label_vi": "Cho mình thêm ví dụ nữa", "action": "not_understood_tier_2"},
        {"id": "lesson_card", "label_vi": "Xem thẻ học nhanh 2 phút", "action": "not_understood_tier_3"},
    ),
}


# Câu trả lời không dựa trên bài học nào: không có thẻ hay ví dụ đúng chủ đề để đưa ra.
_NO_LESSON_MESSAGE = "Câu trả lời này chưa gắn với bài học nào nên chưa có thẻ học nhanh. Bạn hỏi gia sư thêm ví dụ nhé."
# Có bài nhưng bài chưa có ví dụ soạn sẵn (giao diện khi đó hỏi gia sư thay vì hiện câu này).
_NO_EXAMPLE_MESSAGE = "Bài này chưa có ví dụ soạn sẵn. Bạn hỏi gia sư thêm ví dụ nhé."


@lru_cache(maxsize=1)
def load_child_tutor_prompt() -> str:
    """Đọc prompt gia sư nhóm tuổi child (sau đăng ký, không đụng prompt Tuần 7 đóng băng)."""
    return _CHILD_PROMPT_PATH.read_text(encoding="utf-8").strip()


def select_tutor_tone_prefix(age_group: str) -> str | None:
    """Trả về prompt bổ sung theo nhóm tuổi. KHÔNG bao giờ chèn buddy_name hay PII."""
    if age_group == "child":
        return load_child_tutor_prompt()
    return None


def build_quick_replies(tutor_mode: str = "free_chat") -> list[dict[str, str]]:
    """Trả 2–3 nút trả lời nhanh tất định (0 LLM), không bao giờ phản hồi lại văn bản người dùng."""
    mode = tutor_mode if tutor_mode in _QUICK_REPLIES_BY_MODE else "free_chat"
    return [dict(item) for item in _QUICK_REPLIES_BY_MODE[mode]]


def explain_not_understood(
    tier: int,
    *,
    lesson_id: str | None = None,
    error_type: str | None = None,
    llm_available: bool = False,
    lang: str = "en",
) -> dict:
    """Nút 'Chưa hiểu' 3 tầng — khi hết quota LLM (llm_available=False) luôn rơi về thẻ học nhanh tất định.

    - Tầng 1: giải thích đơn giản hơn bằng tiếng Việt.
    - Tầng 2: thêm ví dụ cụ thể.
    - Tầng 3: mở thẳng thẻ học nhanh 2–3 phút (luôn 0 LLM).
    """
    clamped_tier = max(1, min(3, int(tier)))
    card = build_quick_lesson_card(lesson_id, lang=lang) if lesson_id else None
    hint = get_visible_error_hint(error_type) if error_type else None  # None khi chưa duyệt → câu hướng dẫn chung

    # Tầng 3 luôn 0 LLM; Tầng 1–2 khi llm_available=False rơi về nội dung tất định của thẻ học nhanh / gợi ý lỗi
    fallback_used = clamped_tier == 3 or not llm_available

    if clamped_tier == 1:
        if card is not None:
            message_vi = f"Mình nói thật ngắn gọn nhé: {card['explanation_vi']}"
            if card.get("memory_tip_vi"):
                message_vi += f" Mẹo nhớ nhanh: {card['memory_tip_vi']}"
        elif hint is not None:
            message_vi = f"Mình nói thật ngắn gọn nhé: {hint.explain_vi}"
        else:
            message_vi = "Mình cùng đi từng bước thật chậm nhé: nhìn chủ ngữ trước, rồi chọn động từ hoặc từ nối cho khớp."
        return {
            "tier": 1,
            "next_tier": 2,
            "fallback_used": fallback_used,
            "source": "deterministic_card" if fallback_used else "llm",
            "message_vi": message_vi,
            "examples": card["examples"][:1] if card else [],
            "lesson_card": None,
        }

    if clamped_tier == 2:
        examples = list(card["examples"]) if card else []
        if examples:
            ex_lines = "; ".join(f"{e.get('en', '')} ({e['vi']})" if e.get("vi") else str(e.get("en", "")) for e in examples[:2])
            message_vi = f"Xem thêm ví dụ dễ nhớ này nhé: {ex_lines}."
        elif hint is not None:
            message_vi = f"Gợi ý cụ thể hơn: {hint.hint_l2_vi}"
            examples = [{"en": hint.hint_l2_vi, "vi": "" if is_en() else hint.explain_vi}]
        else:
            # Không có ví dụ đúng bài thì không đưa một ví dụ cố định lạc đề.
            message_vi = _NO_EXAMPLE_MESSAGE if card is not None else _NO_LESSON_MESSAGE
        return {
            "tier": 2,
            "next_tier": 3,
            "fallback_used": fallback_used,
            "source": "deterministic_card" if fallback_used else "llm",
            "message_vi": message_vi,
            "examples": examples[:2],
            "lesson_card": None,
        }

    # Tầng 3: Thẻ học nhanh đầy đủ (luôn 0 LLM)
    message_vi = (
        f"Mình mở thẻ học nhanh cho bài \"{card['title']}\" để bạn xem lại trong 2 phút nhé."
        if card is not None
        else _NO_LESSON_MESSAGE
    )
    return {
        "tier": 3,
        "next_tier": None,
        "fallback_used": True,
        "source": "deterministic_card",
        "message_vi": message_vi,
        "examples": card["examples"] if card else [],
        "lesson_card": card,
    }


def check_child_tutor_response(text: str) -> list[str]:
    """Kiểm tra tất định phản hồi gia sư cho nhóm tuổi child (0 LLM). Trả về danh sách lỗi (rỗng = đạt)."""
    issues: list[str] = []
    cleaned = (text or "").strip()
    if not cleaned:
        return ["Phản hồi trống."]

    lower = cleaned.lower()
    for bad in _FORBIDDEN_WORDS:
        if re.search(rf"(?<!\w){re.escape(bad)}(?!\w)", lower):
            issues.append(f"Chứa từ nặng nề: {bad}")
    for jargon in _HEAVY_JARGON:
        if jargon in lower:
            issues.append(f"Chứa thuật ngữ nặng: {jargon}")
    for marker in _PROMPT_LEAK_MARKERS:
        if marker in lower:
            issues.append(f"Lộ chỉ dẫn hệ thống: {marker}")

    sentences = [s.strip() for s in re.split(r"[.!?]+", cleaned) if s.strip()]
    if len(sentences) > 6:
        issues.append(f"Quá dài ({len(sentences)} câu > 6 câu).")

    has_example = bool(re.search(r"(ví dụ|vd:|->|\"[^\"]+\"|'[^']+')", lower))
    if not has_example:
        issues.append("Thiếu ví dụ minh họa.")

    return issues
