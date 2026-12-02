"""Tuần 10 (A4 & B2): Kiểm tra tất định, nạp và chấm bài đố cho Gói bài ngắn (StoryPack).

- Dữ liệu nằm ở `data/extended/packs/*.json`, tách khỏi corpus đóng băng Tuần 7.
- Kiểm tất định: 60–100 từ, tỉ lệ phủ NGSL ≥ 90% (từ ngoài danh sách khai báo làm `new_words`),
  đủ bản dịch Việt từng câu, đúng 3 câu đố MCQ hợp lệ, 0 nội dung nhạy cảm/PII/tên thương hiệu.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from app.core.config import PROJECT_ROOT
from app.learning.dictation import CHILD_UNSAFE_WORDS
from app.llm.safety import redact_pii_checked

PACKS_DIR = PROJECT_ROOT / "data" / "extended" / "packs"
_WORD_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
_BRAND_OR_CELEB = frozenset({
    "google", "facebook", "instagram", "tiktok", "youtube", "iphone", "ipad", "macbook", "microsoft",
    "amazon", "nike", "adidas", "coca", "pepsi", "mcdonalds", "starbucks", "disney", "netflix",
    "taylor", "swift", "messi", "ronaldo", "trump", "biden", "elon", "musk",
})

# Mức tối đa của từ trong NGSL theo từng bậc (xấp xỉ)
NGSL_LEVEL_CAP = {"A1": 1000, "A2": 2000, "B1": 2808}


_IRREGULAR_TO_LEMMA: dict[str, str] = {
    "am": "be", "is": "be", "are": "be", "was": "be", "were": "be", "been": "be", "being": "be",
    "has": "have", "had": "have", "having": "have",
    "does": "do", "did": "do", "done": "do", "doing": "do",
    "me": "i", "my": "i", "mine": "i", "myself": "i",
    "your": "you", "yours": "you", "yourself": "you",
    "him": "he", "his": "he", "himself": "he",
    "her": "she", "hers": "she", "herself": "she",
    "its": "it", "itself": "it",
    "us": "we", "our": "we", "ours": "we", "ourselves": "we",
    "them": "they", "their": "they", "theirs": "they", "themselves": "they",
    "went": "go", "gone": "go", "goes": "go",
    "came": "come", "said": "say", "made": "make", "took": "take", "taken": "take",
    "gave": "give", "given": "give", "saw": "see", "seen": "see", "got": "get",
    "ate": "eat", "eaten": "eat", "drank": "drink", "wrote": "write", "written": "write",
    "spoke": "speak", "spoken": "speak", "bought": "buy", "brought": "bring", "thought": "think",
    "felt": "feel", "found": "find", "told": "tell", "left": "leave", "kept": "keep",
    "ran": "run", "sat": "sit", "stood": "stand", "slept": "sleep", "met": "meet",
    "children": "child", "men": "man", "women": "woman", "feet": "foot", "teeth": "tooth",
    "better": "good", "best": "good", "worse": "bad", "worst": "bad", "more": "much", "most": "much",
    "an": "a", "these": "this", "those": "that", "cannot": "can", "english": "english",
}


def _simple_lemma(word: str) -> str:
    w = word.lower()
    if "'" in w:
        w = w.split("'", 1)[0]
    if w in _IRREGULAR_TO_LEMMA:
        return _IRREGULAR_TO_LEMMA[w]
    for suf in ("ies", "ing", "ed", "es", "s"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return (w[:-3] + "y") if suf == "ies" else w[: -len(suf)]
    return w


def ngsl_coverage_ratio(
    sentences_en: list[str],
    level: str,
    new_words: set[str],
    ngsl_ranks: dict[str, int],
) -> float:
    """Tính tỉ lệ từ trong đoạn thuộc NGSL ở mức tương ứng (hoặc được khai báo trong new_words)."""
    words = _WORD_RE.findall(" ".join(sentences_en))
    if not words:
        return 0.0
    cap = NGSL_LEVEL_CAP.get(level, 2808)
    covered = 0
    for w in words:
        lw = w.lower()
        lem = _simple_lemma(lw)
        if lw in new_words or lem in new_words:
            covered += 1
            continue
        rank = ngsl_ranks.get(lw) or ngsl_ranks.get(lem)
        if rank is not None and rank <= cap:
            covered += 1
    return round(covered / len(words), 4)


def validate_story_pack(pack: dict, ngsl_ranks: dict[str, int]) -> list[str]:
    """Kiểm tra tất định một gói bài ngắn; trả danh sách lý do loại (rỗng = hợp lệ)."""
    reasons: list[str] = []
    if not isinstance(pack, dict):
        return ["not_a_dict"]

    level = str(pack.get("level", ""))
    if level not in ("A1", "A2", "B1"):
        reasons.append("invalid_level")
    if not str(pack.get("id", "")).strip() or not str(pack.get("title", "")).strip():
        reasons.append("missing_id_or_title")

    sentences = pack.get("sentences")
    if not isinstance(sentences, list) or not sentences:
        reasons.append("missing_sentences")
        sentences = []

    en_list: list[str] = []
    for s in sentences:
        if not isinstance(s, dict) or not str(s.get("en", "")).strip() or not str(s.get("vi", "")).strip():
            reasons.append("missing_sentence_translation")
            break
        en_list.append(str(s["en"]).strip())

    words = _WORD_RE.findall(" ".join(en_list))
    if not (60 <= len(words) <= 100):
        reasons.append(f"word_count_out_of_range:{len(words)}")

    new_words_raw = pack.get("new_words")
    if not isinstance(new_words_raw, list) or not (3 <= len(new_words_raw) <= 5):
        reasons.append("new_words_must_be_3_to_5")
        new_word_set: set[str] = set()
    else:
        new_word_set = {str(w.get("word", "") if isinstance(w, dict) else w).strip().lower() for w in new_words_raw}
        if any(not w for w in new_word_set):
            reasons.append("empty_new_word")

    if en_list and ngsl_ranks:
        cov = ngsl_coverage_ratio(en_list, level, new_word_set, ngsl_ranks)
        if cov < 0.90:
            reasons.append(f"ngsl_coverage_below_90:{cov}")

    # Kiểm 3 câu đố MCQ hợp lệ
    quizzes = pack.get("quizzes")
    if not isinstance(quizzes, list) or len(quizzes) != 3:
        reasons.append("quizzes_must_be_3")
    else:
        for idx, q in enumerate(quizzes, start=1):
            if not isinstance(q, dict):
                reasons.append(f"quiz_{idx}_invalid")
                continue
            opts = q.get("options")
            ans = str(q.get("answer", "")).strip()
            expl = str(q.get("explanation_vi", "")).strip()
            if not isinstance(opts, list) or len(opts) != 4:
                reasons.append(f"quiz_{idx}_needs_4_options")
                continue
            norm_opts = [str(o).strip().lower() for o in opts if str(o).strip()]
            if len(set(norm_opts)) != 4:
                reasons.append(f"quiz_{idx}_duplicate_options")
            if ans.lower() not in norm_opts:
                reasons.append(f"quiz_{idx}_answer_not_in_options")
            if not expl:
                reasons.append(f"quiz_{idx}_missing_explanation")

    # Kiểm nội dung nhạy cảm, PII, thương hiệu/người thật
    blob = json.dumps(pack, ensure_ascii=False)
    _, has_pii = redact_pii_checked(blob)
    if has_pii:
        reasons.append("contains_pii")
    lower_words = {w.lower() for w in _WORD_RE.findall(blob)}
    if lower_words & CHILD_UNSAFE_WORDS:
        reasons.append("contains_sensitive_word")
    if lower_words & _BRAND_OR_CELEB:
        reasons.append("contains_brand_or_celebrity")

    return sorted(set(reasons))


def load_story_packs(packs_dir: Path = PACKS_DIR) -> list[dict]:
    """Đọc các gói bài ngắn hợp lệ từ `data/extended/packs/*.json` theo yêu cầu."""
    if not packs_dir.is_dir():
        return []
    packs: list[dict] = []
    for path in sorted(packs_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("id"):
                packs.append(data)
        except (OSError, ValueError):
            continue
    return packs


def grade_story_quiz(pack: dict, answers: dict[str, str]) -> dict:
    """Chấm tất định bài đố 3 câu của StoryPack; câu sai trả gợi ý `error_type` để người học tự bấm lưu."""
    quizzes = pack.get("quizzes") or []
    results = []
    correct_count = 0
    for idx, q in enumerate(quizzes, start=1):
        qid = str(q.get("id", f"q{idx}"))
        expected = str(q.get("answer", "")).strip()
        selected = str(answers.get(qid, "")).strip()
        ok = selected.lower() == expected.lower() and bool(expected)
        if ok:
            correct_count += 1
        results.append({
            "question_id": qid,
            "is_correct": ok,
            "selected": selected or None,
            "correct_answer": expected,
            "explanation_vi": str(q.get("explanation_vi", "")),
            "suggested_error_type": None if ok else str(q.get("error_type", "other")),
        })
    total = len(quizzes)
    score = round(correct_count / total, 4) if total else 0.0
    return {
        "pack_id": pack["id"],
        "score": score,
        "correct_count": correct_count,
        "total_questions": total,
        "results": results,
    }
