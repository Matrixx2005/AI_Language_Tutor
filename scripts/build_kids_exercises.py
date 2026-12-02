"""Tuần 12B (Mục 2a — sau đăng ký): Sinh bài tập 5 dạng trẻ em TẤT ĐỊNH (0 LLM).

Nguồn dữ liệu:
1. 33 bài ngữ pháp đã chốt: data/processed/grammar_lessons_v1.json
   → sinh true_false, word_order_kids, fix_the_sentence, listen_choose.
2. 8 chủ đề trẻ em: data/extended/kids_topics_v1.json
   → sinh match_pairs và listen_choose (có icon_key khớp TopicBlockSvg) CHỈ khi
   review_status == "approved" hoặc SHOW_UNREVIEWED_CONTENT=true (hoặc --include-unreviewed-topics).

Mọi bài đều qua:
- validator của app.exercises.kids_types.validate_kids_exercise
- bộ lọc an toàn trẻ em (không từ nặng nề/nhạy cảm/PII)
- lưu vào bảng `exercises` với validation_status="validated", review_status="unreviewed",
  generation_meta={"generator": "template_v1", ...} (idempotent theo content_hash).
- KHÔNG tự động approved. Có --dry-run và --export-csv.

Cách dùng:
  python scripts/build_kids_exercises.py --dry-run
  python scripts/build_kids_exercises.py --export-csv docs/tuan-11/EXERCISES_REVIEW.csv
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db.session import get_sessionmaker  # noqa: E402
from app.exercises.kids_types import validate_kids_exercise  # noqa: E402
from app.models.exercise import Exercise  # noqa: E402

GRAMMAR_PATH = ROOT / "data" / "processed" / "grammar_lessons_v1.json"
KIDS_TOPICS_PATH = ROOT / "data" / "extended" / "kids_topics_v1.json"

_UNSAFE_WORDS = (
    "kill", "murder", "blood", "weapon", "drug", "alcohol", "cigarette",
    "sex", "nude", "suicide", "hate", "stupid", "idiot", "sai rồi", "ngu", "tệ",
)

_TOPIC_ERROR_MAP = {
    "verb be": "verb_tense",
    "present simple": "subject_verb",
    "articles": "article",
    "plural nouns": "plural",
    "there is and there are": "subject_verb",
    "prepositions": "preposition",
    "pronouns": "pronoun",
    "past simple": "verb_tense",
    "modal": "modal",
    "word order": "word_order",
    "comparative": "comparison",
    "question": "question_form",
    "passive": "passive",
    "conditional": "conditional",
    "relative": "relative_clause",
}


def _guess_error_type(topic: str) -> str:
    low = (topic or "").lower()
    for k, v in _TOPIC_ERROR_MAP.items():
        if k in low:
            return v
    return "grammar"


def is_child_safe_text(text: str) -> bool:
    """Bộ lọc an toàn trẻ em tất định: chặn từ nhạy cảm/nặng nề và PII (email/SĐT)."""
    low = (text or "").lower()
    for bad in _UNSAFE_WORDS:
        if re.search(rf"(?<!\w){re.escape(bad)}(?!\w)", low):
            return False
    if re.search(r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}", low):
        return False
    if re.search(r"\b0\d{8,10}\b", low):
        return False
    return True


def _content_hash(exercise_type: str, document_id: str, payload: dict, key: dict) -> str:
    raw = json.dumps(
        {"t": exercise_type, "d": document_id, "p": payload, "k": key, "g": "template_v1"},
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _deterministic_shuffle(tokens: list[str], seed_str: str) -> list[str]:
    indexed = list(enumerate(tokens))
    indexed.sort(key=lambda pair: hashlib.sha256(f"{seed_str}:{pair[0]}:{pair[1]}".encode("utf-8")).hexdigest())
    out = [t for _, t in indexed]
    if out == tokens and len(out) >= 2:
        out[0], out[-1] = out[-1], out[0]
    return out


def _extract_mistake_pair(content: str) -> tuple[str | None, str | None]:
    """Tách cặp `Common mistake: <wrong> Correct: <right>` từ bài ngữ pháp."""
    m = re.search(r"Common mistake:\s*([^.?!]+[.?!]?)\s*Correct:\s*([^.?!]+[.?!]?)", content)
    if not m:
        return None, None
    wrong = m.group(1).strip().rstrip(".")
    right = m.group(2).strip().rstrip(".")
    return wrong or None, right or None


def _tokenize_simple(sentence: str) -> list[str]:
    return [w for w in re.split(r"\s+", sentence.strip()) if w]


def build_candidate_specs(
    *,
    include_kids_topics: bool,
    grammar_path: Path = GRAMMAR_PATH,
    kids_topics_path: Path = KIDS_TOPICS_PATH,
) -> list[dict]:
    """Sinh danh sách bài tập 5 dạng trẻ em tất định (chưa ghi DB), đã qua validator + lọc an toàn."""
    lessons = json.loads(grammar_path.read_text(encoding="utf-8"))
    if isinstance(lessons, dict):
        lessons = lessons.get("lessons", lessons.get("items", []))

    specs: list[dict] = []
    correct_sentences_by_level: dict[str, list[tuple[str, str, str]]] = {"A1": [], "A2": [], "B1": []}

    for doc in lessons:
        doc_id = str(doc["document_id"])
        level = str(doc.get("level", "A1"))
        topic = str(doc.get("topic") or doc.get("title") or doc_id)
        err_type = _guess_error_type(topic)
        content = str(doc.get("content", ""))
        wrong, right = _extract_mistake_pair(content)

        if right:
            correct_sentences_by_level.setdefault(level, []).append((doc_id, topic, right))

        # 1) true_false từ cặp Common mistake (false) và Correct (true)
        if wrong and right:
            tf_false_payload = {
                "statement": f'Câu "{wrong}." viết đúng ngữ pháp tiếng Anh.',
                "sentence": wrong,
                "source_kind": "grammar_lessons",
                "generator": "template_v1",
            }
            tf_false_key = {"answer": "false"}
            specs.append({
                "language_code": "en",
                "level_code": level,
                "exercise_type": "true_false",
                "document_id": doc_id,
                "topic": topic,
                "error_type": err_type,
                "prompt_payload": tf_false_payload,
                "answer_key": tf_false_key,
                "explanation": f'Câu đúng là: "{right}." (chủ điểm {topic}).',
                "generation_meta": {"generator": "template_v1", "source_kind": "grammar_lessons"},
            })

            tf_true_payload = {
                "statement": f'Câu "{right}." viết đúng ngữ pháp tiếng Anh.',
                "sentence": right,
                "source_kind": "grammar_lessons",
                "generator": "template_v1",
            }
            tf_true_key = {"answer": "true"}
            specs.append({
                "language_code": "en",
                "level_code": level,
                "exercise_type": "true_false",
                "document_id": doc_id,
                "topic": topic,
                "error_type": err_type,
                "prompt_payload": tf_true_payload,
                "answer_key": tf_true_key,
                "explanation": f'Đúng rồi! "{right}." là câu chuẩn cho chủ điểm {topic}.',
                "generation_meta": {"generator": "template_v1", "source_kind": "grammar_lessons"},
            })

        # 2) word_order_kids từ câu Correct có >= 3 từ (và <= 10 từ để vừa trẻ em)
        if right:
            toks = _tokenize_simple(right)
            if 3 <= len(toks) <= 10:
                shuffled = _deterministic_shuffle(toks, doc_id)
                wo_payload = {
                    "tokens": shuffled,
                    "hint_vi": f"Xếp thành câu đúng cho chủ điểm {topic}.",
                    "source_kind": "grammar_lessons",
                    "generator": "template_v1",
                }
                wo_key = {"accepted": [right, f"{right}."]}
                specs.append({
                    "language_code": "en",
                    "level_code": level,
                    "exercise_type": "word_order_kids",
                    "document_id": doc_id,
                    "topic": topic,
                    "error_type": err_type,
                    "prompt_payload": wo_payload,
                    "answer_key": wo_key,
                    "explanation": f'Thứ tự đúng: "{right}."',
                    "generation_meta": {"generator": "template_v1", "source_kind": "grammar_lessons"},
                })

        # 3) fix_the_sentence khi câu sai và câu đúng cùng số từ và chỉ khác đúng 1 vị trí
        if wrong and right:
            w_toks = _tokenize_simple(wrong)
            r_toks = _tokenize_simple(right)
            if len(w_toks) == len(r_toks) and len(w_toks) >= 3:
                diffs = [i for i, (a, b) in enumerate(zip(w_toks, r_toks)) if a.lower() != b.lower()]
                if len(diffs) == 1:
                    idx = diffs[0]
                    choices = list(dict.fromkeys([r_toks[idx], w_toks[idx]]))
                    fix_payload = {
                        "tokens": w_toks,
                        "wrong_index": idx,
                        "choices": choices,
                        "source_kind": "grammar_lessons",
                        "generator": "template_v1",
                    }
                    fix_key = {"accepted_replacements": [r_toks[idx]]}
                    specs.append({
                        "language_code": "en",
                        "level_code": level,
                        "exercise_type": "fix_the_sentence",
                        "document_id": doc_id,
                        "topic": topic,
                        "error_type": err_type,
                        "prompt_payload": fix_payload,
                        "answer_key": fix_key,
                        "explanation": f'Đổi "{w_toks[idx]}" thành "{r_toks[idx]}" → "{right}."',
                        "generation_meta": {"generator": "template_v1", "source_kind": "grammar_lessons"},
                    })

    # 4) listen_choose từ câu mẫu của 33 bài ngữ pháp (lấy 4 phương án cùng cấp độ)
    for level, items in correct_sentences_by_level.items():
        if len(items) < 4:
            continue
        for i, (doc_id, topic, right) in enumerate(items[:6]):
            distractors = [items[(i + step) % len(items)][2] for step in (1, 2, 3)]
            opts = list(dict.fromkeys([right, *distractors]))
            if len(opts) < 3:
                continue
            opts = _deterministic_shuffle(opts[:4], f"lc:{doc_id}")
            lc_payload = {
                "speak_text": right,
                "options": opts,
                "question": "Nghe câu tiếng Anh và chọn đúng câu bạn nghe được.",
                "source_kind": "grammar_lessons",
                "generator": "template_v1",
            }
            lc_key = {"answer": right}
            specs.append({
                "language_code": "en",
                "level_code": level,
                "exercise_type": "listen_choose",
                "document_id": doc_id,
                "topic": topic,
                "error_type": _guess_error_type(topic),
                "prompt_payload": lc_payload,
                "answer_key": lc_key,
                "explanation": f'Câu vừa nghe là: "{right}."',
                "generation_meta": {"generator": "template_v1", "source_kind": "grammar_lessons"},
            })

    # 5) match_pairs & listen_choose từ kids_topics_v1.json (CHỈ khi cờ/trạng thái duyệt cho phép)
    if include_kids_topics and kids_topics_path.exists():
        kt_data = json.loads(kids_topics_path.read_text(encoding="utf-8"))
        kt_status = str(kt_data.get("review_status", "unreviewed"))
        topics = kt_data.get("topics") or []
        all_words = [
            (t["id"], t["name_vi"], w)
            for t in topics
            for w in (t.get("words") or [])
        ]
        for t in topics:
            words = list(t.get("words") or [])[:4]
            if len(words) < 4:
                continue
            pairs = {str(w["word"]): str(w["meaning_vi"]) for w in words}
            left_items = [str(w["word"]) for w in words]
            right_items = _deterministic_shuffle([str(w["meaning_vi"]) for w in words], f"mp:{t['id']}")
            icons = {str(w["word"]): str(w["svg_icon"]) for w in words if w.get("svg_icon")}
            mp_payload = {
                "left": left_items,
                "right": right_items,
                "icons": icons,
                "topic_id": t["id"],
                "source_kind": "kids_topics",
                "source_review_status": kt_status,
                "generator": "template_v1",
            }
            mp_key = {"pairs": pairs}
            specs.append({
                "language_code": "en",
                "level_code": "A1",
                "exercise_type": "match_pairs",
                "document_id": "gram-en-a1-articles-003",
                "topic": f"Từ vựng: {t['name_vi']}",
                "error_type": "vocabulary",
                "prompt_payload": mp_payload,
                "answer_key": mp_key,
                "explanation": "Nối đúng mỗi từ tiếng Anh với nghĩa tiếng Việt tương ứng.",
                "generation_meta": {"generator": "template_v1", "source_kind": "kids_topics"},
            })

            # listen_choose cho từ đầu tiên có svg_icon của chủ đề
            w0 = words[0]
            distractor_words = [
                str(other_w["word"])
                for other_tid, _, other_w in all_words
                if str(other_w["word"]).lower() != str(w0["word"]).lower()
            ][:3]
            opts = _deterministic_shuffle([str(w0["word"]), *distractor_words], f"ktlc:{t['id']}")
            ktlc_payload = {
                "speak_text": str(w0["word"]),
                "options": opts,
                "question": f'Nghe từ tiếng Anh (nghĩa: "{w0["meaning_vi"]}") và chọn đáp án đúng.',
                "svg_icon": w0.get("svg_icon"),
                "topic_id": t["id"],
                "source_kind": "kids_topics",
                "source_review_status": kt_status,
                "generator": "template_v1",
            }
            ktlc_key = {"answer": str(w0["word"])}
            specs.append({
                "language_code": "en",
                "level_code": "A1",
                "exercise_type": "listen_choose",
                "document_id": "gram-en-a1-articles-003",
                "topic": f"Từ vựng: {t['name_vi']}",
                "error_type": "vocabulary",
                "prompt_payload": ktlc_payload,
                "answer_key": ktlc_key,
                "explanation": f'{w0["word"]} có nghĩa là "{w0["meaning_vi"]}".',
                "generation_meta": {"generator": "template_v1", "source_kind": "kids_topics"},
            })

    # Lọc qua validator + bộ lọc an toàn trẻ em + gắn content_hash
    valid_specs: list[dict] = []
    seen_hashes: set[str] = set()
    for spec in specs:
        errs = validate_kids_exercise(spec["exercise_type"], spec["prompt_payload"], spec["answer_key"])
        if errs:
            continue
        blob = json.dumps(
            [spec["prompt_payload"], spec["answer_key"], spec["explanation"]],
            ensure_ascii=False,
        )
        if not is_child_safe_text(blob):
            continue
        ch = _content_hash(spec["exercise_type"], spec["document_id"], spec["prompt_payload"], spec["answer_key"])
        if ch in seen_hashes:
            continue
        seen_hashes.add(ch)
        spec["content_hash"] = ch
        valid_specs.append(spec)
    return valid_specs


def insert_specs(session: Session, specs: list[dict], *, dry_run: bool) -> dict:
    """Chèn idempotent theo content_hash; review_status LUÔN là 'unreviewed'."""
    existing_hashes = set(session.scalars(select(Exercise.content_hash)))
    inserted = 0
    skipped = 0
    by_type_level: Counter[tuple[str, str]] = Counter()

    for s in specs:
        by_type_level[(s["exercise_type"], s["level_code"])] += 1
        if s["content_hash"] in existing_hashes:
            skipped += 1
            continue
        inserted += 1
        if not dry_run:
            session.add(
                Exercise(
                    language_code=s["language_code"],
                    level_code=s["level_code"],
                    exercise_type=s["exercise_type"],
                    document_id=s["document_id"],
                    topic=s["topic"],
                    error_type=s["error_type"],
                    prompt_payload=s["prompt_payload"],
                    answer_key=s["answer_key"],
                    explanation=s["explanation"],
                    content_hash=s["content_hash"],
                    validation_status="validated",
                    review_status="unreviewed",
                    generation_meta=s["generation_meta"],
                )
            )
    if not dry_run:
        session.commit()

    return {
        "dry_run": dry_run,
        "total_valid": len(specs),
        "inserted": inserted,
        "skipped_existing": skipped,
        "by_type_level": {f"{t}:{lv}": c for (t, lv), c in sorted(by_type_level.items())},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Sinh 5 dạng bài tập trẻ em tất định (0 LLM, template_v1).")
    parser.add_argument("--dry-run", action="store_true", help="Chỉ kiểm tra và đếm, không ghi DB.")
    parser.add_argument(
        "--include-unreviewed-topics",
        action="store_true",
        help="Sinh thêm match_pairs/listen_choose từ kids_topics_v1.json dù đang unreviewed (mặc định theo SHOW_UNREVIEWED_CONTENT).",
    )
    parser.add_argument(
        "--export-csv",
        type=Path,
        default=None,
        help="Xuất lại toàn bộ bài (unreviewed, validated) ra CSV duyệt sau khi chèn.",
    )
    args = parser.parse_args()

    settings = get_settings()
    kt_approved = False
    if KIDS_TOPICS_PATH.exists():
        kt_data = json.loads(KIDS_TOPICS_PATH.read_text(encoding="utf-8"))
        kt_approved = str(kt_data.get("review_status", "unreviewed")) == "approved"

    include_topics = kt_approved or settings.show_unreviewed_content or args.include_unreviewed_topics
    specs = build_candidate_specs(include_kids_topics=include_topics)

    SessionLocal = get_sessionmaker()
    with SessionLocal() as db:
        summary = insert_specs(db, specs, dry_run=args.dry_run)
        if args.export_csv and not args.dry_run:
            from review_exercises_csv import export_unreviewed_csv  # type: ignore

            exported = export_unreviewed_csv(db, args.export_csv)
            summary["exported_csv_rows"] = exported
            summary["exported_csv_path"] = str(args.export_csv)

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
