"""Tuần 13 – Lượt 6 (D3): từ ứng viên vàng sinh bài NHÁP (dịch, sắp xếp, điền từ) bằng quy tắc → data/review/gold_exercises_draft_v1.json.

  python scripts/build_gold_exercises.py [--no-write]

Sau đăng ký – sản phẩm, không thuộc thí nghiệm. 0 LLM, tất định theo seed. Mọi bài review_status = "unreviewed" và đã qua
`app.exercises.validators.validate_draft` (không sửa validator, không đổi cách chấm).
Lưu ý: bài dịch hiện luôn do LLM chấm theo rubric; `answer_key.accepted` của bài dịch được lưu để người duyệt xem, bộ chấm CHƯA dùng.
"""
from __future__ import annotations

import argparse
import re
from collections import Counter
from pathlib import Path

import review_common as rc
from build_gold_candidates import PP

from app.core.languages import get_language_config
from app.exercises import validators

DEFAULT_IN = rc.REVIEW_DIR / "gold_candidates_v1.json"
DEFAULT_OUT = rc.REVIEW_DIR / "gold_exercises_draft_v1.json"
MAX_TOTAL = 150
TYPES = ("cloze", "reorder", "translate_vi_en")  # thứ tự ưu tiên khi hòa: dạng khó ghép nhất trước
RUBRIC = ["Đúng nghĩa câu tiếng Việt", "Đúng ngữ pháp và trật tự từ tiếng Anh"]
CLOZE_GROUPS = {"be": ("am", "is", "are", "was", "were"), "article": ("a", "an"), "do": ("do", "does", "did"), "have": ("has", "have")}
# Hai nhóm này có thể có nhiều đáp án đúng (is/was, do/did) → người duyệt phải kiểm.
CHECK_SINGLE = frozenset({"be", "do"})
KEEP_CAPS = rc.ALLOWED_CAPS

# ---------- biến thể câu Anh ----------

_PRON_BE = {"i am": "i'm", "you are": "you're", "we are": "we're", "they are": "they're", "he is": "he's", "she is": "she's",
            "it is": "it's", "that is": "that's", "there is": "there's"}
_PRON_WILL = {f"{p} will": f"{p}'ll" for p in ("i", "you", "he", "she", "it", "we", "they")}
_NOT = {f"{v} not": f"{v}n't" for v in ("do", "does", "did", "is", "are", "was", "were", "have", "has", "had", "should", "must")}
_NOT |= {"cannot": "can't", "can not": "can't", "will not": "won't"}
_HAVE = {f"{p}'ve": f"{p} have" for p in ("i", "you", "we", "they")}  # chỉ mở rộng; rút gọn "I have a car" → "I've a car" không tự nhiên
_PRON = r"(?:i|you|he|she|it|we|they)"


def _sub(text: str, src: str, dst: str, tail: str = "") -> str:
    def repl(m: re.Match) -> str:
        return dst[0].upper() + dst[1:] if m.group(0)[0].isupper() else dst
    out = re.sub(rf"(?<![\w']){re.escape(src)}(?![\w']){tail}", repl, text, flags=re.IGNORECASE)
    return re.sub(r"(?<![\w'])i(?=$|[\s'])", "I", out)


def expand(text: str) -> str:
    """Dạng đầy đủ: I'm → I am, don't → do not. Bỏ qua câu hỏi đuôi (aren't you) và 's = has."""
    t = text.replace("’", "'")
    for full, short in _NOT.items():
        if full != "can not":
            t = _sub(t, short, full, rf"(?!\s+{_PRON}\b)")
    for full, short in _PRON_BE.items():
        t = _sub(t, short, full, rf"(?!\s+(?:just |already |never |always )?(?:been|got|{PP})\b)")
    for full, short in _PRON_WILL.items():
        t = _sub(t, short, full)
    for short, full in _HAVE.items():
        t = _sub(t, short, full)
    return t


def contract(text: str) -> str:
    """Dạng rút gọn: I am → I'm, do not → don't (không rút gọn ở cuối câu: "Yes, I am.")."""
    t = text.replace("’", "'")
    for full, short in {**_PRON_BE, **_PRON_WILL}.items():
        t = _sub(t, full, short, r"(?=\s+\w)")
    for full, short in _NOT.items():
        t = _sub(t, full, short)
    return t


def variants(sentences: list[str]) -> list[str]:
    """Câu gốc trước, rồi dạng rút gọn/đầy đủ; bỏ câu trùng sau khi chuẩn hóa hoa/thường và dấu câu cuối."""
    out: list[str] = []
    seen: set[str] = set()
    for s in sentences:
        for v in (s, expand(s), contract(s), contract(expand(s))):
            v = v.strip()
            v = v[0].upper() + v[1:]
            key = re.sub(r"[.!?]+$", "", v).casefold()
            if key not in seen:
                seen.add(key)
                out.append(v)
    return out


# ---------- ba dạng bài ----------

_TIME_PLACE = re.compile(r"\b(?:now|today|tomorrow|yesterday|tonight|here|there|early|late|soon|again|sometimes|usually|often|always|ago"
                         r"|every \w+|last \w+|next \w+|this (?:week|morning|year)|(?:at|on|in|by|until|after|before) (?:\w+ ){0,3}\w+)$"
                         r"|^(?:now|today|tomorrow|yesterday|tonight|here|there|sometimes|usually|in|on|at|until|after|before|if|when)\b", re.IGNORECASE)


def tokens_of(en: str) -> list[str]:
    toks = re.sub(r"[.!?]+$", "", en.replace("’", "'").strip()).split()
    first = re.sub(r"[^\w']", "", toks[0])
    if first not in KEEP_CAPS:
        toks[0] = toks[0][0].lower() + toks[0][1:]
    return toks


def make_reorder(c: dict) -> tuple[dict, dict, dict] | None:
    original = tokens_of(c["en"])
    if len(original) < 3:
        return None
    for attempt in range(20):
        order = sorted(range(len(original)), key=lambda i: rc.rank_key(rc.SEED, c["source_pair_id"], str(i), str(attempt)))
        toks = [original[i] for i in order]
        if [t.lower() for t in toks] != [t.lower() for t in original]:
            body = re.sub(r"[.!?]+$", "", c["en"])
            multi = bool(_TIME_PLACE.search(body)) or "," in body
            return {"tokens": toks}, {"accepted": [c["en"]]}, {"maybe_multiple_orders": multi}
    return None


def make_cloze(c: dict) -> tuple[dict, dict, dict] | None:
    """Khoét đúng một từ đóng; từ đó chỉ xuất hiện một lần. Ưu tiên theo khóa băm để không luôn khoét từ đầu tiên."""
    words = [(m.group(0), m.start(), m.end()) for m in re.finditer(r"(?<![\w'])[A-Za-z]+(?![\w'])", c["en"].replace("’", "'"))]
    lowered = Counter(w.lower() for w, _, _ in words)
    choices = [(g, w, a, b) for w, a, b in words for g, members in CLOZE_GROUPS.items() if w.lower() in members and lowered[w.lower()] == 1]
    # do/does/did chỉ khoét khi là TRỢ ĐỘNG TỪ trong câu hỏi (đứng ngay trước chủ ngữ).
    choices = [x for x in choices if x[0] != "do" or re.match(rf"\s+(?:{_PRON}|the|my|your|his|her|our|their)\b", c["en"][x[3]:], re.IGNORECASE)]
    if not choices:
        return None
    group, word, a, b = min(choices, key=lambda x: rc.rank_key(rc.SEED, c["source_pair_id"], x[1]))
    sentence = c["en"].replace("’", "'")
    return ({"sentence": sentence[:a] + "___" + sentence[b:], "options": list(CLOZE_GROUPS[group])}, {"accepted": [word.lower()]},
            {"check_single_answer": group in CHECK_SINGLE})


def make_translate(c: dict) -> tuple[dict, dict, dict] | None:
    return {"source_vi": c["vi"]}, {"reference": c["en"], "accepted": variants([c["en"], *c["other_translations"]]), "rubric": list(RUBRIC)}, {}


MAKERS = {"cloze": make_cloze, "reorder": make_reorder, "translate_vi_en": make_translate}


def error_type_for(document_id: str, config) -> str:
    return next((t.id for t in config.error_taxonomy if document_id in t.topics), "other")


def build(candidates: list[dict], lessons_list: list[dict]) -> dict:
    """Mỗi câu nguồn một bài; chọn dạng đang ÍT NHẤT trong cấp đó (trong các dạng làm được và qua validator)."""
    config = get_language_config("en")
    lessons = {x["document_id"]: x for x in lessons_list}
    hashes: set[str] = set()
    used: Counter = Counter()
    rejected: Counter = Counter()
    items: list[dict] = []
    for c in candidates:
        if len(items) >= MAX_TOTAL:
            break
        level, doc = c["proposed_level"], c["proposed_document_id"]
        for ex_type in sorted(TYPES, key=lambda t: (used[level, t], TYPES.index(t))):
            made = MAKERS[ex_type](c)
            if made is None:
                continue
            payload, key, flags = made
            draft = validators.Draft(ex_type, level, error_type_for(doc, config), doc, payload, key,
                                     f"Câu mẫu: {c['en']} Bài ngữ pháp liên quan: {lessons[doc]['title']}.")
            reasons = validators.validate_draft(draft, config, set(lessons), hashes)
            if reasons:
                rejected.update(f"{ex_type}:{r}" for r in reasons)
                continue
            hashes.add(validators.content_hash("en", ex_type, payload, config))
            used[level, ex_type] += 1
            items.append({"exercise_key": f"{c['candidate_id']}-{ex_type}", "exercise_type": ex_type, "level_code": level,
                          "document_id": doc, "proposed_document_id": doc, "topic": lessons[doc]["topic"], "error_type": draft.error_type,
                          "prompt_payload": payload, "answer_key": key, "explanation": draft.explanation,
                          "source_pair_id": c["source_pair_id"], "source_en": c["en"], "source_vi": c["vi"], "rule_ids": c["rule_ids"],
                          "ngsl_coverage": c["ngsl_coverage"],
                          "flags": {"maybe_multiple_orders": False, "check_single_answer": False, **flags},
                          "review_status": "unreviewed"})
            break
    return {
        "name": "gold_exercises_draft_v1", "label": rc.LABEL, "review_status": "unreviewed", "license": "CC BY 2.0 FR (Tatoeba)",
        "note": "Bài NHÁP sinh bằng quy tắc, CHƯA DUYỆT. Chỉ vào ứng dụng sau khi người duyệt giữ (import_review → load_gold_exercises).",
        "config": {"seed": rc.SEED, "max_total": MAX_TOTAL, "types": list(TYPES)},
        "source_sha256": {"corpus": rc.sha256_text(rc.CORPUS)},
        "counts": {"total": len(items), "by_level": dict(Counter(x["level_code"] for x in items)),
                   "by_type": dict(Counter(x["exercise_type"] for x in items)),
                   "by_level_type": {f"{lv}/{t}": used[lv, t] for lv in rc.LEVELS for t in TYPES},
                   "validator_rejections": dict(sorted(rejected.items()))},
        "items": items,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--candidates", type=Path, default=DEFAULT_IN)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--no-write", action="store_true")
    args = parser.parse_args(argv)
    result = build(rc.read_json(args.candidates)["items"], rc.load_corpus())
    result["source_sha256"]["gold_candidates"] = rc.sha256_text(args.candidates)
    print(result["counts"])
    print("Cờ:", dict(Counter(f for x in result["items"] for f, on in x["flags"].items() if on)))
    if not args.no_write:
        print(f"Đã ghi {args.out}  sha256={rc.write_json(args.out, result)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
