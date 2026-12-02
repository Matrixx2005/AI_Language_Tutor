"""Tuần 12 (Mục 3 & 5 — sau đăng ký): 5 dạng bài mới chấm bằng quy tắc (0 LLM) + sắp xếp phiên đa dạng.

Các dạng mới (đều chấm tất định bằng quy tắc, không gọi LLM):
- match_pairs: nối 4–5 cặp từ–nghĩa (hoặc từ–cặp từ đồng nghĩa/ví dụ).
- true_false: chọn Đúng / Sai cho một câu ngắn.
- listen_choose: nghe Web Speech TTS (hoặc đọc chữ dự phòng) và chọn đáp án đúng.
- word_order_kids: bấm khối từ để xếp câu (hỗ trợ bàn phím).
- fix_the_sentence: bấm từ sai trong câu rồi chọn/gõ từ đúng (nhiều đáp án chấp nhận, hỗ trợ điểm một phần).
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from app.exercises.normalize import normalize_answer

KIDS_RULE_GRADED_TYPES: frozenset[str] = frozenset({
    "match_pairs",
    "true_false",
    "listen_choose",
    "word_order_kids",
    "fix_the_sentence",
})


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
        if not str(payload.get("speak_text", "")).strip():
            errors.append("listen_choose_missing_speak_text")
        opts = payload.get("options")
        ans = str(key.get("answer", "")).strip().lower()
        if not isinstance(opts, list) or not (3 <= len(opts) <= 4):
            errors.append("listen_choose_requires_3_to_4_options")
        else:
            norm_opts = [str(o).strip().lower() for o in opts if str(o).strip()]
            if len(set(norm_opts)) != len(opts):
                errors.append("listen_choose_duplicate_options")
            if ans not in norm_opts:
                errors.append("listen_choose_answer_not_in_options")

    elif exercise_type == "word_order_kids":
        tokens = payload.get("tokens")
        accepted = key.get("accepted")
        if not isinstance(tokens, list) or len(tokens) < 3:
            errors.append("word_order_kids_requires_min_3_tokens")
        if not isinstance(accepted, list) or not accepted or not all(str(a).strip() for a in accepted):
            errors.append("word_order_kids_missing_accepted")

    elif exercise_type == "fix_the_sentence":
        tokens = payload.get("tokens")
        wrong_idx = payload.get("wrong_index")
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
        wrong_idx = payload.get("wrong_index")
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
            # Nếu chỉ gõ 1 từ thay thế vào ô text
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
) -> list[dict]:
    """Sắp xếp một phiên 5–8 bài có >= 3 dạng khi kho đủ, KHÔNG đặt 2 bài cùng dạng liên tiếp."""
    rng = random.Random(seed)
    by_type: dict[str, list[dict]] = {}
    for c in candidates:
        t = str(c.get("exercise_type", "unknown"))
        by_type.setdefault(t, []).append(c)
    for bucket in by_type.values():
        rng.shuffle(bucket)

    selected: list[dict] = []
    last_type: str | None = None

    while len(selected) < size:
        # Ưu tiên dạng khác last_type, và ưu tiên dạng chưa xuất hiện nhiều để đạt >= 3 dạng
        available_types = [t for t, items in by_type.items() if items and t != last_type]
        if not available_types:
            # Hết dạng khác → dừng thay vì đặt 2 bài cùng dạng liên tiếp nếu đã có ít nhất 1 bài
            break
        type_counts = {t: sum(1 for s in selected if s.get("exercise_type") == t) for t in available_types}
        available_types.sort(key=lambda t: (type_counts[t], -len(by_type[t]), t))
        chosen_type = available_types[0]
        selected.append(by_type[chosen_type].pop(0))
        last_type = chosen_type

    return selected
