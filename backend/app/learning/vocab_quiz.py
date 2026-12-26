"""Câu hỏi ôn từ vựng: chọn dạng theo mức nhớ, tạo phương án nhiễu, chấm điểm TẤT ĐỊNH (hàm thuần, 0 DB, 0 LLM).

Dạng câu khó dần theo hộp Leitner: 1 xem từ chọn nghĩa → 2 xem nghĩa chọn từ → 3 điền từ vào câu → 4 xem nghĩa gõ từ
→ 5 nghe rồi gõ. Trẻ em chỉ chọn đáp án, không phải gõ.
"""
from __future__ import annotations

import random
import re
import unicodedata

ADULT_TYPES = {1: "en_vi", 2: "vi_en", 3: "cloze", 4: "type", 5: "listen_type"}
CHILD_TYPES = {1: "en_vi", 2: "vi_en", 3: "cloze_choice", 4: "listen_choose", 5: "cloze_choice"}
CHOICE_TYPES = frozenset({"en_vi", "vi_en", "cloze_choice", "listen_choose"})
BLANK = "_____"
_LEVEL_RANK = {"A1": 1, "A2": 2, "B1": 3}
# Chính tả Anh – Mỹ đều đúng.
_VARIANTS = {"neighbor": {"neighbour"}, "practice": {"practise"}, "memorize": {"memorise"}, "color": {"colour"}, "behavior": {"behaviour"},
             "realize": {"realise"}, "center": {"centre"}, "favorite": {"favourite"}, "organize": {"organise"}, "gray": {"grey"}, "program": {"programme"},
             "flavor": {"flavour"}, "savory": {"savoury"}, "colorful": {"colourful"}, "enroll": {"enrol"}, "yogurt": {"yoghurt"}, "mom": {"mum"}}


def normalize(text: str) -> str:
    s = unicodedata.normalize("NFC", text or "").replace("’", "'").replace("‘", "'").lower()
    return " ".join(s.split()).strip(" .,!?;:\"'")


def senses(meaning: str) -> set[str]:
    return {normalize(p) for p in re.split(r"[,;/()]", meaning or "") if normalize(p)}


def same_meaning(a: str, b: str) -> bool:
    """Hai nghĩa trùng hoặc lồng nhau ("nhà" / "ngôi nhà") thì không được làm phương án nhiễu cho nhau."""
    return any(f" {x} " in f" {y} " or f" {y} " in f" {x} " for x in senses(a) for y in senses(b))


def blank_sentence(sentence: str, word: str) -> str | None:
    """Thay từ cần điền bằng chỗ trống; None nếu câu không chứa đúng dạng của từ."""
    out, n = re.subn(rf"(?<![\w'-]){re.escape(word)}(?![\w'-])", BLANK, sentence or "", flags=re.IGNORECASE)
    return out if n else None


def letter_hint(word: str) -> str:
    """Gợi ý chữ cái đầu và độ dài: "ticket" → "t _ _ _ _ _"."""
    return " ".join(c if i == 0 or not c.isalpha() else "_" for i, c in enumerate(word))


def is_one_slip(expected: str, actual: str) -> bool:
    """Sai đúng một lỗi gõ: thừa, thiếu, nhầm một chữ hoặc đảo hai chữ liền nhau (từ từ 4 chữ trở lên)."""
    if len(expected) < 4 or expected == actual or abs(len(expected) - len(actual)) > 1:
        return False
    i = 0
    while i < min(len(expected), len(actual)) and expected[i] == actual[i]:
        i += 1
    a, b = expected[i:], actual[i:]
    if len(a) == len(b):
        return a[1:] == b[1:] or (len(a) > 1 and a[0] == b[1] and a[1] == b[0] and a[2:] == b[2:])
    return a[1:] == b if len(a) > len(b) else a == b[1:]


def grade_typed(expected: str, actual: str, real_words: object = frozenset()) -> str:
    """"correct" | "near" | "wrong". Gõ nhầm thành một từ tiếng Anh khác (form/from) là sai, không phải lỗi gõ."""
    got = normalize(actual)
    if got == expected or got in _VARIANTS.get(expected, ()):
        return "correct"
    if got in real_words:  # type: ignore[operator]
        return "wrong"
    return "near" if is_one_slip(expected, got) else "wrong"


def pick_distractors(entry: dict, pool: list[dict], rng: random.Random, count: int = 3) -> list[dict]:
    """Phương án nhiễu cùng từ loại, gần cấp độ, khác nghĩa với đáp án và khác nghĩa nhau."""
    shuffled = list(pool)
    rng.shuffle(shuffled)
    level = _LEVEL_RANK.get(entry["level"], 1)
    shuffled.sort(key=lambda e: (e["pos"] != entry["pos"], abs(_LEVEL_RANK.get(e["level"], 1) - level)))
    chosen: list[dict] = []
    for e in shuffled:
        if e["word"] == entry["word"] or any(same_meaning(e["meaning_vi"], c["meaning_vi"]) for c in [entry, *chosen]):
            continue
        chosen.append(e)
        if len(chosen) == count:
            break
    return chosen


def build_question(qid: str, entry: dict, box: int, *, child: bool, pool: list[dict], rng: random.Random) -> dict:
    """Câu hỏi kèm `answer` và `word` (chỉ máy chủ giữ — xem `public_question`)."""
    qtype = (CHILD_TYPES if child else ADULT_TYPES)[max(1, min(5, box or 1))]
    sentence = sentence_vi = None
    if qtype.startswith("cloze"):
        for ex in entry["examples"]:
            sentence = blank_sentence(ex["en"], entry["word"])
            if sentence:
                sentence_vi = ex["vi"]
                break
        else:
            qtype = "vi_en"
    q: dict = {"id": qid, "type": qtype, "word": entry["word"], "answer": entry["word"]}
    if qtype in CHOICE_TYPES:
        items = [entry, *pick_distractors(entry, pool, rng)]
        rng.shuffle(items)
        field = "meaning_vi" if qtype == "en_vi" else "word"
        q["options"] = [{"id": str(i), "text": e[field]} for i, e in enumerate(items)]
        q["answer_id"] = next(str(i) for i, e in enumerate(items) if e["word"] == entry["word"])
        q["answer"] = entry[field]
    if qtype == "en_vi":
        q["text"] = entry["word"]
    elif qtype in ("vi_en", "type"):
        q["text"] = entry["meaning_vi"]
    elif qtype.startswith("cloze"):
        q["sentence"], q["sentence_vi"] = sentence, sentence_vi
        if not sentence_vi:  # câu người học tự thêm không có bản dịch: cho nghĩa của từ
            q["text"] = entry["meaning_vi"]
    else:  # nghe: kèm nghĩa để máy không có giọng đọc vẫn làm được
        q["speak"], q["text"] = entry["word"], entry["meaning_vi"]
    if qtype in ("cloze", "type"):
        q["hint"] = letter_hint(entry["word"])
    return q


def match_question(qid: str, entries: list[dict]) -> dict:
    """Nối từ – nghĩa với các từ vừa học: chỉ luyện tập, không đổi lịch ôn nên gửi luôn cặp đúng cho giao diện."""
    return {"id": qid, "type": "match", "pairs": [{"word": e["word"], "meaning_vi": e["meaning_vi"]} for e in entries]}


def public_question(q: dict) -> dict:
    return {k: v for k, v in q.items() if k not in ("answer", "answer_id", "word")}


def grade_question(q: dict, answer: str, real_words: object = frozenset()) -> str:
    if q["type"] in CHOICE_TYPES:
        return "correct" if answer == q["answer_id"] else "wrong"
    return grade_typed(q["word"], answer, real_words)
