"""Tuần 12 & 12C (sau đăng ký): 5 dạng bài mới chấm bằng quy tắc (0 LLM) + sắp xếp phiên đa dạng.

Các dạng mới (đều chấm tất định bằng quy tắc, không gọi LLM):
- match_pairs: nối 4–5 cặp từ–nghĩa.
- true_false: chọn Đúng / Sai cho một câu ngắn.
- listen_choose: nghe Web Speech TTS (hoặc đọc chữ dự phòng) và chọn câu hoàn chỉnh đúng.
- word_order_kids: bấm khối từ để xếp câu (hỗ trợ bàn phím).
- fix_the_sentence: bấm từ sai trong câu rồi chọn/gõ từ đúng (wrong_index chỉ giữ ở answer_key máy chủ).
"""
from __future__ import annotations

import random
import re
from collections.abc import Collection
from dataclasses import dataclass

from app.exercises.normalize import normalize_answer

KIDS_RULE_GRADED_TYPES: frozenset[str] = frozenset({
    "match_pairs",
    "true_false",
    "listen_choose",
    "word_order_kids",
    "fix_the_sentence",
})

# Tập động từ/trợ động từ tiếng Anh cốt lõi (A1–B1) dùng kiểm tra câu hoàn chỉnh (0 LLM).
_FINITE_OR_COMMON_VERBS: frozenset[str] = frozenset({
    "am", "is", "are", "was", "were", "be", "been", "being",
    "do", "does", "did", "don't", "doesn't", "didn't",
    "have", "has", "had", "haven't", "hasn't", "hadn't",
    "can", "can't", "cannot", "could", "couldn't", "will", "won't",
    "would", "wouldn't", "should", "shouldn't", "must", "mustn't", "may", "might",
    "go", "goes", "went", "gone", "come", "comes", "came",
    "get", "gets", "got", "make", "makes", "made", "take", "takes", "took",
    "give", "gives", "gave", "see", "sees", "saw", "seen",
    "know", "knows", "knew", "think", "thinks", "thought",
    "want", "wants", "wanted", "need", "needs", "needed",
    "like", "likes", "liked", "love", "loves", "loved",
    "live", "lives", "lived", "work", "works", "worked",
    "study", "studies", "studied", "learn", "learns", "learned",
    "play", "plays", "played", "eat", "eats", "ate", "drink", "drinks", "drank",
    "read", "reads", "write", "writes", "wrote", "written",
    "speak", "speaks", "spoke", "spoken", "watch", "watches", "watched",
    "use", "uses", "used", "find", "finds", "found", "tell", "tells", "told",
    "say", "says", "said", "ask", "asks", "asked", "help", "helps", "helped",
    "run", "runs", "ran", "walk", "walks", "walked", "swim", "swims", "swam",
    "sleep", "sleeps", "slept", "drive", "drives", "drove", "buy", "buys", "bought",
    "sell", "sells", "sold", "pay", "pays", "paid", "meet", "meets", "met",
    "wait", "waits", "waited", "visit", "visits", "visited", "arrive", "arrives", "arrived",
    "finish", "finishes", "finished", "start", "starts", "started", "open", "opens", "opened",
    "close", "closes", "closed", "rain", "rains", "rained", "snow", "snows", "snowed",
    "enjoy", "enjoys", "enjoyed", "prefer", "prefers", "decide", "decides", "decided",
    "forget", "forgets", "forgot", "promise", "promises", "promised",
    "build", "builds", "built", "send", "sends", "sent", "cook", "cooks", "cooked",
    "draw", "draws", "drew", "sing", "sings", "sang", "stay", "stays", "stayed",
    "leave", "leaves", "left", "keep", "keeps", "kept", "feel", "feels", "felt",
    "bring", "brings", "brought", "put", "puts", "sit", "sits", "sat", "stand", "stands", "stood",
    "hear", "hears", "heard", "call", "calls", "called", "try", "tries", "tried",
    "teach", "teaches", "taught", "clean", "cleans", "cleaned", "wear", "wears", "wore",
    "miss", "misses", "missed", "pass", "passes", "passed", "win", "wins", "won",
})

_CLAUSE_SUBJECT_STARTERS: frozenset[str] = frozenset({
    "i", "you", "we", "they", "he", "she", "it", "there", "here",
    "this", "that", "these", "those", "my", "your", "his", "her", "our", "their",
    "the", "a", "an", "some", "many", "all", "everyone", "everybody", "someone", "nobody",
    "do", "does", "did", "am", "is", "are", "was", "were", "can", "could",
    "will", "would", "should", "have", "has", "had",
    "if", "when", "while", "although", "because", "since", "after", "before",
    "what", "where", "why", "who", "which", "how", "please", "don't", "let's",
    "yesterday", "today", "tomorrow", "last", "next", "every", "in", "on", "at",
})


def sentence_word_tokens(text: str) -> list[str]:
    return [w for w in re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?|\d+", (text or "").strip())]


def sentence_kind(text: str) -> str:
    return "question" if (text or "").strip().endswith("?") else "statement"


def is_complete_sentence(text: str) -> bool:
    """Tuần 12C (Mục 1): Kiểm tra tất định một chuỗi là CÂU HOÀN CHỈNH tiếng Anh (không phải cụm từ rời).

    Điều kiện:
    - Bắt đầu bằng chữ in hoa (A–Z).
    - Có ít nhất 3 từ, không chứa dấu '/' dạng mục từ (ví dụ 'book/books').
    - Có chủ ngữ / từ mở mệnh đề hợp lệ (hoặc tên riêng viết hoa) và ít nhất 1 động từ/trợ động từ.
    """
    cleaned = (text or "").strip()
    if not cleaned or not cleaned[0].isupper():
        return False
    if "/" in cleaned:
        return False
    words = sentence_word_tokens(cleaned)
    if len(words) < 3:
        return False

    lower_words = [w.lower() for w in words]
    # Kiểm tra có ít nhất 1 động từ / trợ động từ / dạng co rút ('m, 's, 're, 've, 'll, 'd, n't)
    has_verb = any(
        w in _FINITE_OR_COMMON_VERBS
        or w.endswith(("'m", "'re", "'ve", "'ll", "'d", "n't"))
        for w in lower_words
    )
    if not has_verb:
        return False

    # Từ đầu phải là từ mở câu/chủ ngữ quen thuộc hoặc tên riêng (viết hoa, không phải cụm so sánh/lượng từ rời)
    first = lower_words[0]
    if first in {"much", "more", "most", "less", "least", "very", "too", "two", "three", "four", "five"}:
        # Cho phép nếu thực sự có động từ sau chủ ngữ danh từ (ví dụ "Two ducks swim in the pond.")
        return len(words) >= 4 and has_verb
    if first in _CLAUSE_SUBJECT_STARTERS:
        return True
    # Tên riêng ở đầu câu (ví dụ "Mai lives here.", "Nam went to school.")
    return words[0][0].isupper() and len(words[0]) >= 2


@dataclass(frozen=True)
class KidsGradeOutcome:
    is_correct: bool
    score: float
    reason: str = ""


def validate_kids_exercise(exercise_type: str, payload: dict, key: dict) -> list[str]:
    """Kiểm tra schema & tính hợp lệ của 5 dạng bài mới. Trả danh sách lỗi (rỗng = hợp lệ)."""
    errors: list[str] = []
    if exercise_type not in KIDS_RULE_GRADED_TYPES:
        return [f"unknown_kids_type:{exercise_type}"]

    if exercise_type == "match_pairs":
        pairs = key.get("pairs")
        if not isinstance(pairs, dict) or not (4 <= len(pairs) <= 5):
            errors.append("match_pairs_requires_4_to_5_pairs")
        else:
            vals = [str(v).strip().lower() for v in pairs.values() if str(v).strip()]
            if len(set(vals)) != len(pairs):
                errors.append("match_pairs_duplicate_or_empty_values")

    elif exercise_type == "true_false":
        if not str(payload.get("statement", "")).strip():
            errors.append("true_false_missing_statement")
        ans = str(key.get("answer", "")).strip().lower()
        if ans not in ("true", "false"):
            errors.append("true_false_invalid_answer")

    elif exercise_type == "listen_choose":
        speak_text = str(payload.get("speak_text", "")).strip()
        if not speak_text:
            errors.append("listen_choose_missing_speak_text")
        elif not is_complete_sentence(speak_text):
            errors.append("listen_choose_not_complete_sentence")

        opts = payload.get("options")
        ans_raw = str(key.get("answer", "")).strip()
        ans = ans_raw.lower()
        if not isinstance(opts, list) or not (3 <= len(opts) <= 4):
            errors.append("listen_choose_requires_3_to_4_options")
        else:
            norm_opts = [str(o).strip().lower() for o in opts if str(o).strip()]
            if len(set(norm_opts)) != len(opts):
                errors.append("listen_choose_duplicate_options")
            if ans not in norm_opts:
                errors.append("listen_choose_answer_not_in_options")
            ans_len = len(sentence_word_tokens(ans_raw))
            ans_kind = sentence_kind(ans_raw)
            for opt in opts:
                opt_str = str(opt).strip()
                if not is_complete_sentence(opt_str):
                    errors.append("listen_choose_option_not_complete_sentence")
                    break
                if abs(len(sentence_word_tokens(opt_str)) - ans_len) > 2:
                    errors.append("listen_choose_option_length_mismatch")
                    break
                if sentence_kind(opt_str) != ans_kind:
                    errors.append("listen_choose_option_kind_mismatch")
                    break

    elif exercise_type == "word_order_kids":
        tokens = payload.get("tokens")
        accepted = key.get("accepted")
        if not isinstance(tokens, list) or len(tokens) < 3:
            errors.append("word_order_kids_requires_min_3_tokens")
        if not isinstance(accepted, list) or not accepted or not all(str(a).strip() for a in accepted):
            errors.append("word_order_kids_missing_accepted")

    elif exercise_type == "fix_the_sentence":
        tokens = payload.get("tokens")
        # Tuần 12C (Mục 2): wrong_index lưu ở answer_key (chỉ đọc từ payload nếu bài cũ chưa migrate)
        wrong_idx = key.get("wrong_index") if "wrong_index" in key else payload.get("wrong_index")
        accepted_rep = key.get("accepted_replacements")
        if not isinstance(tokens, list) or len(tokens) < 3:
            errors.append("fix_sentence_requires_min_3_tokens")
        elif not isinstance(wrong_idx, int) or not (0 <= wrong_idx < len(tokens)):
            errors.append("fix_sentence_invalid_wrong_index")
        if not isinstance(accepted_rep, list) or not accepted_rep or not all(str(r).strip() for r in accepted_rep):
            errors.append("fix_sentence_missing_accepted_replacements")

    return errors


def grade_kids_exercise(
    exercise_type: str,
    payload: dict,
    key: dict,
    answer: dict,
    norm_rules: object,
) -> KidsGradeOutcome:
    """Chấm tất định 5 dạng bài mới (0 LLM)."""
    if exercise_type == "match_pairs":
        expected = key.get("pairs") or {}
        given = answer.get("pairs") if isinstance(answer, dict) else None
        if not isinstance(given, dict) or not expected:
            return KidsGradeOutcome(False, 0.0, "empty_answer")
        exp_norm = {str(k).strip().lower(): normalize_answer(str(v), norm_rules) for k, v in expected.items()}
        given_norm = {str(k).strip().lower(): normalize_answer(str(v), norm_rules) for k, v in given.items()}
        matched = sum(1 for k, v in exp_norm.items() if given_norm.get(k) == v)
        extra = sum(1 for k in given_norm if k not in exp_norm)
        score = round(max(0.0, (matched - 0.25 * extra) / len(exp_norm)), 4)
        ok = matched == len(exp_norm) and extra == 0
        return KidsGradeOutcome(ok, 1.0 if ok else score, "ok" if ok else "partial_or_wrong")

    if exercise_type == "true_false":
        given = str(answer.get("text", "")).strip().lower()
        if given not in ("true", "false"):
            return KidsGradeOutcome(False, 0.0, "invalid_true_false")
        ok = given == str(key.get("answer", "")).strip().lower()
        return KidsGradeOutcome(ok, 1.0 if ok else 0.0)

    if exercise_type == "listen_choose":
        given = normalize_answer(str(answer.get("text", "")), norm_rules)
        if not given:
            return KidsGradeOutcome(False, 0.0, "empty_answer")
        ok = given == normalize_answer(str(key.get("answer", "")), norm_rules)
        return KidsGradeOutcome(ok, 1.0 if ok else 0.0)

    if exercise_type == "word_order_kids":
        given = normalize_answer(str(answer.get("text", "")), norm_rules)
        if not given:
            return KidsGradeOutcome(False, 0.0, "empty_answer")
        accepted = {normalize_answer(str(a), norm_rules) for a in key.get("accepted", [])}
        ok = given in accepted
        return KidsGradeOutcome(ok, 1.0 if ok else 0.0)

    if exercise_type == "fix_the_sentence":
        wrong_idx = key.get("wrong_index") if "wrong_index" in key else payload.get("wrong_index")
        accepted_reps = {normalize_answer(str(r), norm_rules) for r in key.get("accepted_replacements", [])}
        accepted_full = {normalize_answer(str(s), norm_rules) for s in key.get("accepted_sentences", [])}

        # Hỗ trợ cả dạng chọn vị trí + từ thay thế (selected_index + replacement) và dạng gõ cả câu (text)
        sel_idx = answer.get("selected_index")
        rep = normalize_answer(str(answer.get("replacement", "")), norm_rules)
        full_text = normalize_answer(str(answer.get("text", "")), norm_rules)

        if sel_idx is not None:
            idx_ok = sel_idx == wrong_idx
            rep_ok = bool(rep) and rep in accepted_reps
            if idx_ok and rep_ok:
                return KidsGradeOutcome(True, 1.0, "exact_fix")
            if idx_ok and not rep_ok:
                return KidsGradeOutcome(False, 0.5, "right_word_wrong_fix")
            return KidsGradeOutcome(False, 0.0, "wrong_word_index")

        if full_text:
            if full_text in accepted_full:
                return KidsGradeOutcome(True, 1.0, "exact_sentence")
            if full_text in accepted_reps:
                return KidsGradeOutcome(True, 1.0, "exact_replacement")
            return KidsGradeOutcome(False, 0.0, "wrong_fix")

        return KidsGradeOutcome(False, 0.0, "empty_answer")

    return KidsGradeOutcome(False, 0.0, "unsupported_type")


def arrange_diverse_session(
    candidates: list[dict],
    *,
    size: int = 6,
    seed: int = 0,
    recent_source_keys: Collection[str] = (),
) -> list[dict]:
    """Sắp xếp một phiên 5–8 bài có >= 3 dạng khi kho đủ, KHÔNG đặt 2 bài cùng dạng liên tiếp,
    và KHÔNG đưa 2 bài cùng `source_key` (cùng câu gốc) vào chung một phiên hoặc trùng 24h gần nhất.
    """
    rng = random.Random(seed)
    used_sources: set[str] = {str(k) for k in recent_source_keys if k}
    by_type: dict[str, list[dict]] = {}
    for c in candidates:
        t = str(c.get("exercise_type", "unknown"))
        by_type.setdefault(t, []).append(c)
    for bucket in by_type.values():
        rng.shuffle(bucket)

    selected: list[dict] = []
    last_type: str | None = None

    while len(selected) < size:
        # Lọc các dạng khác last_type và còn ít nhất 1 bài có source_key chưa dùng
        available_types: list[str] = []
        for t, items in by_type.items():
            if t == last_type:
                continue
            if any(not c.get("source_key") or str(c.get("source_key")) not in used_sources for c in items):
                available_types.append(t)

        if not available_types:
            break

        type_counts = {t: sum(1 for s in selected if s.get("exercise_type") == t) for t in available_types}
        available_types.sort(key=lambda t: (type_counts[t], -len(by_type[t]), t))
        chosen_type = available_types[0]

        # Lấy bài đầu tiên trong bucket chưa trùng source_key
        bucket = by_type[chosen_type]
        picked_item = None
        for idx, cand in enumerate(bucket):
            sk = cand.get("source_key")
            if not sk or str(sk) not in used_sources:
                picked_item = bucket.pop(idx)
                if sk:
                    used_sources.add(str(sk))
                break
        if picked_item is None:
            break
        selected.append(picked_item)
        last_type = chosen_type

    return selected
