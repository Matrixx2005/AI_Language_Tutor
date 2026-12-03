"""Tuần 12B & 12C (sau đăng ký): Sinh bài tập 5 dạng trẻ em TẤT ĐỊNH (0 LLM, template_v1).

Cập nhật Tuần 12C:
- listen_choose CHỈ dùng CÂU HOÀN CHỈNH (is_complete_sentence), đáp án gây nhiễu cùng độ dài ±2 từ và cùng loại câu.
- fix_the_sentence đặt wrong_index trong answer_key (KHÔNG đưa vào prompt_payload gửi xuống client).
- Mọi bài gắn `source_key` trong `generation_meta` để chống cặp Đúng/Sai hoặc bài cùng câu gốc trong phiên/24h.
- Thêm `--rebuild`: chỉ đánh dấu `rejected_by_human` các bài `generator=template_v1` đang `review_status=unreviewed`
  và CHƯA có lượt làm bài (`exercise_attempts`), tuyệt đối KHÔNG đụng bài Gemini, bài `approved` hay bài đã có attempt.

Cách dùng:
  python scripts/build_kids_exercises.py --rebuild --dry-run
  python scripts/build_kids_exercises.py --rebuild --export-csv docs/tuan-11/EXERCISES_REVIEW.csv
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import func, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db.session import get_sessionmaker  # noqa: E402
from app.exercises.kids_types import (  # noqa: E402
    is_complete_sentence,
    sentence_kind,
    sentence_word_tokens,
    validate_kids_exercise,
)
from app.models.exercise import Exercise, ExerciseAttempt  # noqa: E402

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


def _source_key(document_id: str, canonical_sentence: str) -> str:
    norm = re.sub(r"\s+", " ", (canonical_sentence or "").strip().lower()).rstrip(".?!")
    return hashlib.sha256(f"{document_id}:{norm}".encode("utf-8")).hexdigest()[:16]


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


def _extract_example_sentences(content: str) -> list[str]:
    """Tách các câu ví dụ tiếng Anh hoàn chỉnh xuất hiện sau dấu ':' trong bài ngữ pháp."""
    out: list[str] = []
    # Cắt bỏ đoạn Common mistake để tránh lấy câu sai làm ví dụ nghe
    clean_content = re.split(r"Common mistake:", content, maxsplit=1)[0]
    for seg in re.findall(r":\s*([^.?!]+[.?!])", clean_content):
        for piece in seg.split(";"):
            cand = piece.strip()
            if not cand.endswith((".", "?", "!")):
                cand = f"{cand}."
            if is_complete_sentence(cand) and len(sentence_word_tokens(cand)) <= 12:
                out.append(cand)
    return out


def _tokenize_simple(sentence: str) -> list[str]:
    return [w for w in re.split(r"\s+", sentence.strip()) if w]


def build_candidate_specs_with_stats(
    *,
    include_kids_topics: bool,
    grammar_path: Path = GRAMMAR_PATH,
    kids_topics_path: Path = KIDS_TOPICS_PATH,
) -> tuple[list[dict], dict]:
    """Sinh bài tập 5 dạng trẻ em tất định (chưa ghi DB), trả (valid_specs, stats)."""
    lessons = json.loads(grammar_path.read_text(encoding="utf-8"))
    if isinstance(lessons, dict):
        lessons = lessons.get("lessons", lessons.get("items", []))

    specs: list[dict] = []
    rejected_by_rule: Counter[str] = Counter()
    # Tập câu hoàn chỉnh cho listen_choose: (doc_id, level, topic, sentence_with_punct)
    listen_pool: list[tuple[str, str, str, str]] = []
    seen_listen_sentences: set[str] = set()

    for doc in lessons:
        doc_id = str(doc["document_id"])
        level = str(doc.get("level", "A1"))
        topic = str(doc.get("topic") or doc.get("title") or doc_id)
        err_type = _guess_error_type(topic)
        content = str(doc.get("content", ""))
        wrong, right = _extract_mistake_pair(content)

        # Thu thập câu hoàn chỉnh từ Correct: và ví dụ sau dấu ':'
        candidate_listen_sents: list[str] = []
        if right:
            r_sent = right if right.endswith((".", "?", "!")) else f"{right}."
            if is_complete_sentence(r_sent):
                candidate_listen_sents.append(r_sent)
            else:
                rejected_by_rule["listen_choose_phrase_rejected"] += 1
        candidate_listen_sents.extend(_extract_example_sentences(content))
        for s in candidate_listen_sents:
            low_s = s.lower()
            if low_s not in seen_listen_sentences:
                seen_listen_sentences.add(low_s)
                listen_pool.append((doc_id, level, topic, s))

        # 1) true_false từ cặp Common mistake (false) và Correct (true) — chỉ lấy khi là câu hoàn chỉnh >= 3 từ
        if wrong and right:
            r_sent = right if right.endswith((".", "?", "!")) else f"{right}."
            w_sent = wrong if wrong.endswith((".", "?", "!")) else f"{wrong}."
            if is_complete_sentence(r_sent):
                sk = _source_key(doc_id, right)
                specs.append({
                    "language_code": "en",
                    "level_code": level,
                    "exercise_type": "true_false",
                    "document_id": doc_id,
                    "topic": topic,
                    "error_type": err_type,
                    "prompt_payload": {
                        "statement": f'Câu "{w_sent}" viết đúng ngữ pháp tiếng Anh.',
                        "sentence": w_sent,
                        "source_kind": "grammar_lessons",
                        "generator": "template_v1",
                    },
                    "answer_key": {"answer": "false"},
                    "explanation": f'Câu đúng là: "{r_sent}" (chủ điểm {topic}).',
                    "generation_meta": {
                        "generator": "template_v1",
                        "source_kind": "grammar_lessons",
                        "source_key": sk,
                    },
                })
                specs.append({
                    "language_code": "en",
                    "level_code": level,
                    "exercise_type": "true_false",
                    "document_id": doc_id,
                    "topic": topic,
                    "error_type": err_type,
                    "prompt_payload": {
                        "statement": f'Câu "{r_sent}" viết đúng ngữ pháp tiếng Anh.',
                        "sentence": r_sent,
                        "source_kind": "grammar_lessons",
                        "generator": "template_v1",
                    },
                    "answer_key": {"answer": "true"},
                    "explanation": f'Đúng rồi! "{r_sent}" là câu chuẩn cho chủ điểm {topic}.',
                    "generation_meta": {
                        "generator": "template_v1",
                        "source_kind": "grammar_lessons",
                        "source_key": sk,
                    },
                })
            else:
                rejected_by_rule["true_false_phrase_rejected"] += 2

        # 2) word_order_kids từ câu Correct hoàn chỉnh (3–10 từ)
        if right:
            r_sent = right if right.endswith((".", "?", "!")) else f"{right}."
            toks = _tokenize_simple(right)
            if is_complete_sentence(r_sent) and 3 <= len(toks) <= 10:
                sk = _source_key(doc_id, right)
                shuffled = _deterministic_shuffle(toks, doc_id)
                specs.append({
                    "language_code": "en",
                    "level_code": level,
                    "exercise_type": "word_order_kids",
                    "document_id": doc_id,
                    "topic": topic,
                    "error_type": err_type,
                    "prompt_payload": {
                        "tokens": shuffled,
                        "hint_vi": f"Xếp thành câu đúng cho chủ điểm {topic}.",
                        "source_kind": "grammar_lessons",
                        "generator": "template_v1",
                    },
                    "answer_key": {"accepted": [right, f"{right}."]},
                    "explanation": f'Thứ tự đúng: "{r_sent}"',
                    "generation_meta": {
                        "generator": "template_v1",
                        "source_kind": "grammar_lessons",
                        "source_key": sk,
                    },
                })
            else:
                rejected_by_rule["word_order_kids_phrase_rejected"] += 1

        # 3) fix_the_sentence: wrong_index lưu CHỈ trong answer_key (KHÔNG gửi xuống client!)
        if wrong and right:
            r_sent = right if right.endswith((".", "?", "!")) else f"{right}."
            w_toks = _tokenize_simple(wrong)
            r_toks = _tokenize_simple(right)
            if is_complete_sentence(r_sent) and len(w_toks) == len(r_toks) and len(w_toks) >= 3:
                diffs = [i for i, (a, b) in enumerate(zip(w_toks, r_toks)) if a.lower() != b.lower()]
                if len(diffs) == 1:
                    idx = diffs[0]
                    sk = _source_key(doc_id, right)
                    choices = _deterministic_shuffle(list(dict.fromkeys([r_toks[idx], w_toks[idx]])), f"fx:{doc_id}")
                    specs.append({
                        "language_code": "en",
                        "level_code": level,
                        "exercise_type": "fix_the_sentence",
                        "document_id": doc_id,
                        "topic": topic,
                        "error_type": err_type,
                        "prompt_payload": {
                            "tokens": w_toks,
                            "choices": choices,
                            "source_kind": "grammar_lessons",
                            "generator": "template_v1",
                        },
                        "answer_key": {
                            "wrong_index": idx,
                            "accepted_replacements": [r_toks[idx]],
                        },
                        "explanation": f'Đổi "{w_toks[idx]}" thành "{r_toks[idx]}" → "{r_sent}"',
                        "generation_meta": {
                            "generator": "template_v1",
                            "source_kind": "grammar_lessons",
                            "source_key": sk,
                        },
                    })

    # 4) listen_choose: CHỈ câu hoàn chỉnh, distractor cùng độ dài ±2 từ và cùng loại câu
    listen_per_doc: Counter[str] = Counter()
    for doc_id, level, topic, sent in listen_pool:
        if listen_per_doc[doc_id] >= 1:
            continue
        target_len = len(sentence_word_tokens(sent))
        target_kind = sentence_kind(sent)
        same_level_distractors = [
            s for (d, lv, _t, s) in listen_pool
            if s.lower() != sent.lower()
            and lv == level
            and sentence_kind(s) == target_kind
            and abs(len(sentence_word_tokens(s)) - target_len) <= 2
        ]
        if len(same_level_distractors) < 3:
            # Bổ sung từ các cấp gần kề nhưng VẪN giữ nghiêm cùng độ dài ±2 từ và cùng loại câu
            extra_distractors = [
                s for (_d, _lv, _t, s) in listen_pool
                if s.lower() != sent.lower()
                and s not in same_level_distractors
                and sentence_kind(s) == target_kind
                and abs(len(sentence_word_tokens(s)) - target_len) <= 2
            ]
            same_level_distractors.extend(extra_distractors)

        if len(same_level_distractors) < 3:
            rejected_by_rule["listen_choose_insufficient_matched_distractors"] += 1
            continue

        chosen_distractors = _deterministic_shuffle(same_level_distractors, f"lcd:{doc_id}:{sent}")[:3]
        opts = _deterministic_shuffle([sent, *chosen_distractors], f"lco:{doc_id}:{sent}")
        sk = _source_key(doc_id, sent)
        listen_per_doc[doc_id] += 1
        specs.append({
            "language_code": "en",
            "level_code": level,
            "exercise_type": "listen_choose",
            "document_id": doc_id,
            "topic": topic,
            "error_type": _guess_error_type(topic),
            "prompt_payload": {
                "speak_text": sent,
                "options": opts,
                "question": "Nghe câu tiếng Anh và chọn đúng câu bạn nghe được.",
                "source_kind": "grammar_lessons",
                "generator": "template_v1",
            },
            "answer_key": {"answer": sent},
            "explanation": f'Câu vừa nghe là: "{sent}"',
            "generation_meta": {
                "generator": "template_v1",
                "source_kind": "grammar_lessons",
                "source_key": sk,
            },
        })

    # 5) match_pairs & listen_choose (câu ví dụ đầy đủ) từ kids_topics_v1.json (CHỈ khi cờ/duyệt cho phép)
    if include_kids_topics and kids_topics_path.exists():
        kt_data = json.loads(kids_topics_path.read_text(encoding="utf-8"))
        kt_status = str(kt_data.get("review_status", "unreviewed"))
        topics = kt_data.get("topics") or []
        for t in topics:
            words = list(t.get("words") or [])[:4]
            if len(words) < 4:
                continue
            pairs = {str(w["word"]): str(w["meaning_vi"]) for w in words}
            left_items = [str(w["word"]) for w in words]
            right_items = _deterministic_shuffle([str(w["meaning_vi"]) for w in words], f"mp:{t['id']}")
            icons = {str(w["word"]): str(w["svg_icon"]) for w in words if w.get("svg_icon")}
            specs.append({
                "language_code": "en",
                "level_code": "A1",
                "exercise_type": "match_pairs",
                "document_id": "gram-en-a1-articles-003",
                "topic": f"Từ vựng: {t['name_vi']}",
                "error_type": "vocabulary",
                "prompt_payload": {
                    "left": left_items,
                    "right": right_items,
                    "icons": icons,
                    "topic_id": t["id"],
                    "source_kind": "kids_topics",
                    "source_review_status": kt_status,
                    "generator": "template_v1",
                },
                "answer_key": {"pairs": pairs},
                "explanation": "Nối đúng mỗi từ tiếng Anh với nghĩa tiếng Việt tương ứng.",
                "generation_meta": {
                    "generator": "template_v1",
                    "source_kind": "kids_topics",
                    "source_key": _source_key(f"kids:{t['id']}", ",".join(left_items)),
                },
            })

    # Lọc qua validator + bộ lọc an toàn trẻ em + gắn content_hash
    valid_specs: list[dict] = []
    seen_hashes: set[str] = set()
    for spec in specs:
        errs = validate_kids_exercise(spec["exercise_type"], spec["prompt_payload"], spec["answer_key"])
        if errs:
            for e in errs:
                rejected_by_rule[f"validator:{e}"] += 1
            continue
        blob = json.dumps(
            [spec["prompt_payload"], spec["answer_key"], spec["explanation"]],
            ensure_ascii=False,
        )
        if not is_child_safe_text(blob):
            rejected_by_rule["child_safety_rejected"] += 1
            continue
        ch = _content_hash(spec["exercise_type"], spec["document_id"], spec["prompt_payload"], spec["answer_key"])
        if ch in seen_hashes:
            continue
        seen_hashes.add(ch)
        spec["content_hash"] = ch
        valid_specs.append(spec)

    stats = {
        "rejected_by_rule": dict(sorted(rejected_by_rule.items())),
        "total_rejected": sum(rejected_by_rule.values()),
    }
    return valid_specs, stats


def build_candidate_specs(
    *,
    include_kids_topics: bool,
    grammar_path: Path = GRAMMAR_PATH,
    kids_topics_path: Path = KIDS_TOPICS_PATH,
) -> list[dict]:
    specs, _ = build_candidate_specs_with_stats(
        include_kids_topics=include_kids_topics,
        grammar_path=grammar_path,
        kids_topics_path=kids_topics_path,
    )
    return specs


def rebuild_template_exercises(
    session: Session,
    specs: list[dict],
    *,
    dry_run: bool,
) -> dict:
    """Tuần 12C (Mục 4): Sinh lại an toàn các bài `generator=template_v1`.

    Chỉ đánh dấu `rejected_by_human` các bài `template_v1` đang `review_status="unreviewed"`
    và CHƯA có lượt làm bài (`exercise_attempts`). Tuyệt đối KHÔNG đụng bài Gemini, bài `approved`,
    hay bài đã có lượt làm.
    """
    attempted_ids = set(session.scalars(select(ExerciseAttempt.exercise_id).distinct()))
    all_exercises = list(session.scalars(select(Exercise)))
    new_by_hash = {s["content_hash"]: s for s in specs}

    eligible_to_retire: list[Exercise] = []
    kept_valid_old: list[Exercise] = []
    protected_gemini = 0
    protected_approved = 0
    protected_attempted = 0
    already_rejected = 0

    for ex in all_exercises:
        meta = ex.generation_meta if isinstance(ex.generation_meta, dict) else {}
        if meta.get("generator") != "template_v1":
            protected_gemini += 1
            continue
        if ex.review_status == "approved":
            protected_approved += 1
            continue
        if ex.review_status == "rejected_by_human":
            already_rejected += 1
            continue
        if ex.exercise_id in attempted_ids:
            protected_attempted += 1
            continue
        if ex.review_status == "unreviewed":
            if ex.content_hash in new_by_hash:
                kept_valid_old.append(ex)
            else:
                eligible_to_retire.append(ex)

    retire_by_type = Counter(f"{ex.exercise_type}:{ex.level_code}" for ex in eligible_to_retire)

    if not dry_run:
        now = datetime.now(timezone.utc)
        for ex in eligible_to_retire:
            ex.review_status = "rejected_by_human"
            ex.reviewer = "rebuild_template_v1"
            ex.reviewed_at = now
        for ex in kept_valid_old:
            # Bổ sung source_key vào generation_meta cho các bài hợp lệ được giữ lại
            ex.generation_meta = new_by_hash[ex.content_hash]["generation_meta"]
        session.flush()

    insert_res = insert_specs(session, specs, dry_run=dry_run)
    listen_count = sum(1 for s in specs if s["exercise_type"] == "listen_choose")

    return {
        "mode": "rebuild",
        "dry_run": dry_run,
        "eligible_old_template_v1_to_retire": len(eligible_to_retire),
        "kept_valid_template_v1_updated_meta": len(kept_valid_old),
        "retire_by_type_level": dict(sorted(retire_by_type.items())),
        "protected": {
            "non_template_or_gemini": protected_gemini,
            "approved_template_v1": protected_approved,
            "attempted_template_v1": protected_attempted,
            "already_rejected_template_v1": already_rejected,
        },
        "new_specs": insert_res,
        "listen_choose_count": listen_count,
        "listen_choose_below_8_warning": listen_count < 8,
    }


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
        "--rebuild",
        action="store_true",
        help="Đánh dấu rejected_by_human các bài template_v1 unreviewed chưa có attempt rồi sinh lại bộ mới.",
    )
    parser.add_argument(
        "--include-unreviewed-topics",
        action="store_true",
        help="Sinh thêm match_pairs từ kids_topics_v1.json dù đang unreviewed (mặc định theo SHOW_UNREVIEWED_CONTENT).",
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
    specs, stats = build_candidate_specs_with_stats(include_kids_topics=include_topics)

    SessionLocal = get_sessionmaker()
    with SessionLocal() as db:
        if args.rebuild:
            summary = rebuild_template_exercises(db, specs, dry_run=args.dry_run)
        else:
            summary = insert_specs(db, specs, dry_run=args.dry_run)
        summary["filter_stats"] = stats
        if args.export_csv and not args.dry_run:
            from review_exercises_csv import export_unreviewed_csv  # type: ignore

            exported = export_unreviewed_csv(db, args.export_csv)
            summary["exported_csv_rows"] = exported
            summary["exported_csv_path"] = str(args.export_csv)

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
