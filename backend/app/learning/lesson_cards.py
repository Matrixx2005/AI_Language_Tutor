"""Tuần 12 (Mục 3 — sau đăng ký): Thẻ học nhanh (2–3 phút) rút gọn TẤT ĐỊNH từ 33 bài ngữ pháp (0 LLM)."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from app.core.config import PROJECT_ROOT, get_settings
from app.i18n import is_en
from app.learning.display_names import lesson_name
from app.retrieval.corpus import load_lessons

DRAFT_CARDS_PATH = PROJECT_ROOT / "data" / "extended" / "lesson_cards_draft.json"
EXAMPLES_PATH = PROJECT_ROOT / "data" / "extended" / "lesson_card_examples_v1.json"
_SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


@lru_cache(maxsize=4)
def _load_approved_drafts(path: Path = DRAFT_CARDS_PATH, *, include_unreviewed: bool = False) -> dict[str, dict]:
    """Chỉ nạp bản thảo đã được duyệt (`review_status == 'approved'`); bản chưa duyệt chỉ khi SHOW_UNREVIEWED_CONTENT."""
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        items = raw.get("cards", raw) if isinstance(raw, dict) else raw
        if not isinstance(items, list):
            return {}
        return {
            str(it["lesson_id"]): it
            for it in items
            if isinstance(it, dict) and it.get("lesson_id")
            and (include_unreviewed or it.get("review_status") == "approved")
        }
    except (OSError, ValueError, TypeError):
        return {}


@lru_cache(maxsize=4)
def _load_examples(path: Path = EXAMPLES_PATH, *, include_unreviewed: bool = False) -> dict[str, list[dict[str, str]]]:
    """Ví dụ Anh–Việt soạn sẵn theo bài (duyệt bằng scripts/lesson_examples_xlsx.py).

    Chỉ câu `approved`; câu `unreviewed` chỉ khi SHOW_UNREVIEWED_CONTENT; câu `rejected` không bao giờ.
    """
    if not path.is_file():
        return {}
    try:
        items = json.loads(path.read_text(encoding="utf-8")).get("examples", [])
    except (OSError, ValueError, TypeError, AttributeError):
        return {}
    allowed = {"approved", "unreviewed"} if include_unreviewed else {"approved"}
    out: dict[str, list[dict[str, str]]] = {}
    for it in items:
        if isinstance(it, dict) and it.get("lesson_id") and it.get("en") and it.get("review_status") in allowed:
            out.setdefault(str(it["lesson_id"]), []).append({"en": str(it["en"]), "vi": str(it.get("vi") or "")})
    return out


def lesson_examples(lesson_id: str) -> list[dict[str, str]]:
    """Tối đa 3 ví dụ đã duyệt của bài; giao diện tiếng Anh không kèm bản dịch tiếng Việt."""
    found = _load_examples(EXAMPLES_PATH, include_unreviewed=get_settings().show_unreviewed_content).get(lesson_id, [])[:3]
    return [{"en": e["en"], "vi": "" if is_en() else e["vi"]} for e in found]


def _short_sentences(text: str, max_sentences: int = 2) -> str:
    clean = " ".join((text or "").split()).strip()
    if not clean:
        return ""
    parts = _SENT_SPLIT_RE.split(clean)
    return " ".join(parts[:max_sentences]).strip()


def build_quick_lesson_card(lesson_id: str, lang: str = "en") -> dict | None:
    """Dựng thẻ học nhanh 2–3 phút tất định: tên bài, 1–2 câu giải thích, tối đa 3 ví dụ EN–VI, 1 mẹo nhớ."""
    lessons = {l.document_id: l for l in load_lessons(lang)}
    lesson = lessons.get(lesson_id)
    if lesson is None:
        return None

    title = lesson_name(lang, lesson_id, lesson.title)
    # Bản thảo là tiếng Việt; giao diện tiếng Anh đọc thẳng corpus (vốn là tiếng Anh).
    approved = None if is_en() else _load_approved_drafts(
        include_unreviewed=get_settings().show_unreviewed_content).get(lesson_id)
    if approved and approved.get("examples"):
        return {
            "lesson_id": lesson_id,
            "level": lesson.level,
            "title": str(approved.get("title_vi") or title),
            "explanation_vi": str(approved["explanation_vi"]),
            "examples": list(approved.get("examples", []))[:3],
            "memory_tip_vi": str(approved.get("memory_tip_vi") or ""),
            "estimated_minutes": 2,
        }

    # Rút gọn tất định trực tiếp từ corpus ngữ pháp
    raw_path = PROJECT_ROOT / "data" / "processed" / "grammar_lessons_v1.json"
    raw_items = json.loads(raw_path.read_text(encoding="utf-8"))
    if isinstance(raw_items, dict):
        raw_items = raw_items.get("lessons", raw_items.get("items", []))
    raw_doc = next((x for x in raw_items if x.get("document_id") == lesson_id), {})

    explanation = _short_sentences(
        str(raw_doc.get("summary_vi") or raw_doc.get("explanation_vi") or raw_doc.get("content") or lesson.title),
        max_sentences=2,
    )
    if approved:  # bản thảo chỉ có lời giải thích: giữ ví dụ và mẹo nhớ dựng từ corpus
        explanation = str(approved["explanation_vi"])
    if not explanation:
        explanation = f"Bài học ngắn giúp bạn nắm chắc chủ điểm {title} ở mức {lesson.level}."

    raw_examples = raw_doc.get("examples") or []
    examples: list[dict[str, str]] = []
    for ex in raw_examples[:3]:
        if isinstance(ex, dict):
            en = str(ex.get("en") or ex.get("example") or ex.get("sentence") or "").strip()
            vi = str(ex.get("vi") or ex.get("translation_vi") or ex.get("meaning_vi") or "").strip()
            if en:
                examples.append({"en": en, "vi": vi})
        elif isinstance(ex, str) and ex.strip():
            examples.append({"en": ex.strip(), "vi": ""})
    if not examples:  # corpus không có trường ví dụ riêng: dùng ví dụ soạn sẵn đã duyệt
        examples = lesson_examples(lesson_id)

    raw_mistakes = raw_doc.get("common_mistakes") or []
    tip = ""
    if raw_mistakes and isinstance(raw_mistakes[0], dict):
        tip = _short_sentences(str(raw_mistakes[0].get("explanation_vi") or raw_mistakes[0].get("note") or ""), 1)
    if not tip and examples:
        tip = f"Đọc to 3 ví dụ trên rồi thử đặt 1 câu ngắn của riêng bạn về {title} nhé!"
    elif not tip:  # bài chưa có ví dụ soạn sẵn: đừng nhắc tới "ví dụ trên"
        tip = f"Thử đặt 1 câu ngắn của riêng bạn về {title} nhé!"

    return {
        "lesson_id": lesson_id,
        "level": lesson.level,
        "title": title,
        "explanation_vi": explanation,
        "examples": examples,
        "memory_tip_vi": tip,
        "estimated_minutes": 2,
    }
