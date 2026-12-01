"""Tuần 9 (B4): sinh bài tập dịch (translate_vi_en) và điền từ (cloze) từ kho Tatoeba mở rộng.

- Qua đúng bộ kiểm tra `app.exercises.validators.validate_draft`.
- Đánh dấu `review_status="unreviewed"` và `source="tatoeba_extended"`.
- KHÔNG đụng tới bất kỳ bài tập nào đã duyệt trong DB hay bộ corpus đóng băng.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.languages import get_language_config
from app.exercises.validators import Draft, content_hash, validate_draft
from app.retrieval.corpus import load_lessons

TATOEBA_PATH = ROOT / "data" / "extended" / "tatoeba_en_vi.json"
OUT_PATH = ROOT / "data" / "extended" / "tatoeba_exercises_draft.json"
_WORD_RE = re.compile(r"\b[A-Za-z]+\b")

# Từ mục tiêu cho bài cloze gắn với bài học ngữ pháp chuẩn trong corpus đóng băng
_CLOZE_RULES: tuple[tuple[str, str, str, str], ...] = (
    ("in", "preposition", "gram-en-a1-prepositions-time-016", "Chọn giới từ đúng theo ngữ cảnh thời gian/nơi chốn."),
    ("on", "preposition", "gram-en-a1-prepositions-place-017", "Chọn giới từ chỉ vị trí hoặc ngày phù hợp."),
    ("at", "preposition", "gram-en-a1-prepositions-time-016", "Chọn giới từ at trước giờ hoặc địa điểm cụ thể."),
    ("can", "modal_verb", "gram-en-a1-can-ability-019", "Động từ khuyết thiếu can diễn tả khả năng, theo sau là động từ nguyên mẫu."),
    ("will", "future_form", "gram-en-a2-will-future-024", "Dùng will + động từ nguyên mẫu cho hành động tương lai."),
    ("have", "tense_form", "gram-en-a2-present-perfect-011", "Kiểm tra dạng động từ/trợ động từ phù hợp với chủ ngữ và thì."),
)


def generate_drafts(items: list[dict], *, max_translate: int = 30, max_cloze: int = 30) -> tuple[list[dict], int]:
    config = get_language_config("en")
    lessons = load_lessons("en")
    lesson_ids = {l.document_id for l in lessons}
    level_doc = {
        "A1": "gram-en-a1-present-simple-002",
        "A2": "gram-en-a2-past-simple-006",
        "B1": "gram-en-b1-modals-013",
    }

    existing_hashes: set[str] = set()
    accepted: list[dict] = []
    rejected = 0
    tr_count = 0
    cl_count = 0

    for it in items:
        en, vi, lv = it["en"], it["vi"], it["level"]
        if tr_count < max_translate:
            doc_id = level_doc.get(lv, "gram-en-a2-past-simple-006")
            draft = Draft(
                exercise_type="translate_vi_en",
                level_code=lv,
                error_type="other",
                document_id=doc_id,
                payload={"source_vi": vi},
                answer_key={"reference": en, "rubric": ["Đúng nghĩa câu tiếng Việt", "Đúng ngữ pháp và trật tự từ tiếng Anh"]},
                explanation=f"Gợi ý dịch tự nhiên (nguồn Tatoeba, chưa duyệt): {en}",
            )
            reasons = validate_draft(draft, config, lesson_ids, existing_hashes)
            if not reasons:
                h = content_hash("en", draft.exercise_type, draft.payload, config)
                existing_hashes.add(h)
                accepted.append({
                    "source": "tatoeba_extended",
                    "source_pair_id": it["id"],
                    "review_status": "unreviewed",
                    "validation_status": "validated",
                    "content_hash": h,
                    "exercise_type": draft.exercise_type,
                    "level_code": draft.level_code,
                    "error_type": draft.error_type,
                    "document_id": draft.document_id,
                    "prompt_payload": draft.payload,
                    "answer_key": draft.answer_key,
                    "explanation": draft.explanation,
                })
                tr_count += 1
            else:
                rejected += 1

        if cl_count < max_cloze:
            for word, err_type, doc_id, expl in _CLOZE_RULES:
                m = re.search(rf"\b{word}\b", en)
                if not m:
                    continue
                blanked = en[: m.start()] + "___" + en[m.end() :]
                draft = Draft(
                    exercise_type="cloze",
                    level_code=lv,
                    error_type=err_type,
                    document_id=doc_id,
                    payload={"sentence": blanked},
                    answer_key={"accepted": [word]},
                    explanation=f"{expl} (Nguồn Tatoeba, chưa duyệt.)",
                )
                reasons = validate_draft(draft, config, lesson_ids, existing_hashes)
                if not reasons:
                    h = content_hash("en", draft.exercise_type, draft.payload, config)
                    existing_hashes.add(h)
                    accepted.append({
                        "source": "tatoeba_extended",
                        "source_pair_id": it["id"],
                        "review_status": "unreviewed",
                        "validation_status": "validated",
                        "content_hash": h,
                        "exercise_type": draft.exercise_type,
                        "level_code": draft.level_code,
                        "error_type": draft.error_type,
                        "document_id": draft.document_id,
                        "prompt_payload": draft.payload,
                        "answer_key": draft.answer_key,
                        "explanation": draft.explanation,
                    })
                    cl_count += 1
                    break
                else:
                    rejected += 1

        if tr_count >= max_translate and cl_count >= max_cloze:
            break

    return accepted, rejected


def main() -> int:
    raw = json.loads(TATOEBA_PATH.read_text(encoding="utf-8"))
    accepted, rejected = generate_drafts(raw["items"])
    out = {
        "source": "tatoeba_extended",
        "review_status": "unreviewed",
        "validated_count": len(accepted),
        "rejected_count": rejected,
        "items": accepted,
    }
    OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Đã sinh {len(accepted)} bài tập nháp hợp lệ (loại {rejected}) -> {OUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
