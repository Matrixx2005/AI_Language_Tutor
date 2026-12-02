"""Tuần 10 (A2): Lọc an toàn trẻ em & chấm chép chính tả TẤT ĐỊNH (không gọi LLM).

Quy tắc chuẩn hóa tường minh:
- Unicode NFC, chuyển chữ thường, đổi dấu nháy cong (’ ‘ `) về '.
- Bỏ dấu câu ở biên từ và dấu câu cuối câu (. , ! ? ; :).
- Mở rộng có kiểm soát các viết tắt tiếng Anh thông dụng (I'm -> i am, don't -> do not, can't -> cannot, ...).
- So khớp theo từ bằng difflib.SequenceMatcher → diff từng từ (ok / wrong / missing / extra), điểm 0..1,
  và chỉ gắn mã lỗi thuộc taxonomy khi ánh xạ rõ ràng (article, preposition, spelling_capitalization).
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from dataclasses import dataclass

_WORD_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
_PUNCT_STRIP_RE = re.compile(r"[^\w'\s]", re.UNICODE)

# Danh sách từ nhạy cảm mở rộng cho trẻ em (bạo lực, người lớn, tôn giáo, chính trị, chất kích thích, chửi thề)
CHILD_UNSAFE_WORDS: frozenset[str] = frozenset({
    "kill", "killed", "killing", "murder", "dead", "die", "died", "death", "suicide",
    "gun", "guns", "rifle", "weapon", "weapons", "bomb", "explosive", "knife", "sword", "attack", "shoot", "shot", "blood", "war", "terrorist", "violence", "violent", "horror", "gore",
    "drug", "drugs", "cocaine", "heroin", "marijuana", "weed", "meth",
    "sex", "sexual", "porn", "naked", "nude", "prostitute", "rape", "pregnant", "abortion",
    "beer", "wine", "alcohol", "drunk", "whiskey", "vodka", "cigarette", "cigarettes", "smoke", "smoking",
    "gamble", "gambling", "casino", "betting", "poker",
    "stupid", "idiot", "damn", "hell", "fuck", "shit", "bitch", "bastard", "hate", "hates", "hated", "hating",
    "prison", "jail", "arrested", "thief", "robbed", "stole", "crime", "criminal",
    "god", "jesus", "christ", "allah", "buddha", "church", "mosque", "bible", "quran", "sin", "devil", "satan", "religion", "religious",
    "president", "election", "politics", "political", "communist", "fascist", "nazi", "vote", "parliament", "senator",
    "divorce", "divorced", "kiss", "kissed", "lover", "boyfriend", "girlfriend",
    "google", "facebook", "instagram", "iphone", "ipad", "nike", "disney", "amazon", "microsoft", "tiktok", "youtube", "coca", "pepsi", "mcdonalds",
})

_ALLOWED_PROPER = frozenset({
    "I", "I'm", "I've", "I'll", "I'd",
    "English", "Vietnamese",
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
    "January", "February", "March", "April", "May", "June", "July", "August",
    "September", "October", "November", "December",
})

_PROPER_FIRST_WORDS = frozenset({
    "tom", "mary", "john", "sami", "layla", "ken", "dan", "bob", "alice", "jane",
    "jack", "bill", "mike", "kate", "ann", "anna", "peter", "paul", "david", "sarah",
    "lisa", "mark", "jim", "joe", "sam", "ben", "tim", "alex", "max", "chris", "nick",
    "boston", "tokyo", "paris", "london", "america", "japan", "france", "australia", "china", "russia",
    "google", "facebook", "instagram", "iphone", "ipad", "nike", "disney", "amazon", "microsoft", "tiktok", "youtube", "coca", "pepsi", "mcdonalds",
})

# Quy tắc viết tắt tường minh (được chấp nhận tương đương trong chấm chính tả)
CONTRACTIONS: dict[str, tuple[str, ...]] = {
    "i'm": ("i", "am"),
    "i've": ("i", "have"),
    "i'll": ("i", "will"),
    "i'd": ("i", "would"),
    "you're": ("you", "are"),
    "you've": ("you", "have"),
    "you'll": ("you", "will"),
    "you'd": ("you", "would"),
    "he's": ("he", "is"),
    "he'll": ("he", "will"),
    "he'd": ("he", "would"),
    "she's": ("she", "is"),
    "she'll": ("she", "will"),
    "she'd": ("she", "would"),
    "it's": ("it", "is"),
    "it'll": ("it", "will"),
    "we're": ("we", "are"),
    "we've": ("we", "have"),
    "we'll": ("we", "will"),
    "we'd": ("we", "would"),
    "they're": ("they", "are"),
    "they've": ("they", "have"),
    "they'll": ("they", "will"),
    "they'd": ("they", "would"),
    "don't": ("do", "not"),
    "doesn't": ("does", "not"),
    "didn't": ("did", "not"),
    "can't": ("cannot",),
    "cannot": ("cannot",),
    "won't": ("will", "not"),
    "isn't": ("is", "not"),
    "aren't": ("are", "not"),
    "wasn't": ("was", "not"),
    "weren't": ("were", "not"),
    "haven't": ("have", "not"),
    "hasn't": ("has", "not"),
    "wouldn't": ("would", "not"),
    "couldn't": ("could", "not"),
    "shouldn't": ("should", "not"),
    "let's": ("let", "us"),
    "that's": ("that", "is"),
    "there's": ("there", "is"),
}

_ARTICLES = frozenset({"a", "an", "the"})
_PREPOSITIONS = frozenset({"in", "on", "at", "to", "for", "from", "with", "of", "by", "about", "under", "over"})


def is_child_safe_dictation(en: str, vi: str = "ok") -> bool:
    """Lọc an toàn trẻ em cho câu chép chính tả: 4–14 từ, không nhạy cảm/tôn giáo/chính trị/bạo lực/tên riêng."""
    en_s = (en or "").strip()
    vi_s = (vi or "").strip()
    if not en_s or not vi_s:
        return False
    words = _WORD_RE.findall(en_s)
    if not (4 <= len(words) <= 14):
        return False
    lowers = [w.lower() for w in words]
    if any(w in CHILD_UNSAFE_WORDS for w in lowers):
        return False
    if lowers[0] in _PROPER_FIRST_WORDS:
        return False
    for w in words[1:]:
        if w[0].isupper() and w not in _ALLOWED_PROPER:
            return False
    return True


def normalize_dictation_tokens(text: str) -> list[str]:
    """Chuẩn hóa câu chép chính tả thành danh sách từ chuẩn (NFC, thường, bỏ dấu câu, mở rộng viết tắt quy định)."""
    s = unicodedata.normalize("NFC", text or "")
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("`", "'").replace("\u00b4", "'")
    s = s.lower()
    s = _PUNCT_STRIP_RE.sub(" ", s)
    raw_tokens = [tok.strip("'") for tok in s.split() if tok.strip("'")]
    out: list[str] = []
    i = 0
    while i < len(raw_tokens):
        tok = raw_tokens[i]
        # Gộp "can not" -> "cannot" để khớp "can't"
        if tok == "can" and i + 1 < len(raw_tokens) and raw_tokens[i + 1] == "not":
            out.append("cannot")
            i += 2
            continue
        if tok in CONTRACTIONS:
            out.extend(CONTRACTIONS[tok])
        else:
            out.append(tok)
        i += 1
    return out


@dataclass(frozen=True)
class DiffToken:
    status: str  # "ok" | "wrong" | "missing" | "extra"
    expected: str | None
    actual: str | None


@dataclass(frozen=True)
class DictationGrade:
    score: float
    is_correct: bool
    diff: tuple[DiffToken, ...]
    error_types: tuple[str, ...]

    def to_dict(self) -> dict:
        return {
            "score": self.score,
            "is_correct": self.is_correct,
            "diff": [{"status": t.status, "expected": t.expected, "actual": t.actual} for t in self.diff],
            "error_types": list(self.error_types),
        }


def _close_spelling(a: str, b: str) -> bool:
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.65


def grade_dictation(expected: str, submitted: str) -> DictationGrade:
    """Chấm chép chính tả tất định theo từ, trả diff + điểm + mã lỗi taxonomy (chỉ khi ánh xạ rõ)."""
    exp_tokens = normalize_dictation_tokens(expected)
    act_tokens = normalize_dictation_tokens(submitted)
    if not exp_tokens:
        return DictationGrade(score=0.0, is_correct=False, diff=(), error_types=())

    matcher = difflib.SequenceMatcher(a=exp_tokens, b=act_tokens)
    diff: list[DiffToken] = []
    ok_count = 0
    extra_count = 0
    detected_errors: set[str] = set()

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for w in exp_tokens[i1:i2]:
                diff.append(DiffToken("ok", w, w))
                ok_count += 1
        elif tag == "replace":
            exp_slice = exp_tokens[i1:i2]
            act_slice = act_tokens[j1:j2]
            pair_len = min(len(exp_slice), len(act_slice))
            for k in range(pair_len):
                ew, aw = exp_slice[k], act_slice[k]
                diff.append(DiffToken("wrong", ew, aw))
                if ew in _ARTICLES or aw in _ARTICLES:
                    detected_errors.add("article")
                elif ew in _PREPOSITIONS or aw in _PREPOSITIONS:
                    detected_errors.add("preposition")
                elif _close_spelling(ew, aw):
                    detected_errors.add("spelling_capitalization")
            for ew in exp_slice[pair_len:]:
                diff.append(DiffToken("missing", ew, None))
                if ew in _ARTICLES:
                    detected_errors.add("article")
                elif ew in _PREPOSITIONS:
                    detected_errors.add("preposition")
            for aw in act_slice[pair_len:]:
                diff.append(DiffToken("extra", None, aw))
                extra_count += 1
        elif tag == "delete":
            for ew in exp_tokens[i1:i2]:
                diff.append(DiffToken("missing", ew, None))
                if ew in _ARTICLES:
                    detected_errors.add("article")
                elif ew in _PREPOSITIONS:
                    detected_errors.add("preposition")
        elif tag == "insert":
            for aw in act_tokens[j1:j2]:
                diff.append(DiffToken("extra", None, aw))
                extra_count += 1
                if aw in _ARTICLES:
                    detected_errors.add("article")

    denom = max(len(exp_tokens), len(exp_tokens) + extra_count)
    score = round(ok_count / denom, 4) if denom > 0 else 0.0
    is_correct = ok_count == len(exp_tokens) and extra_count == 0
    return DictationGrade(
        score=1.0 if is_correct else score,
        is_correct=is_correct,
        diff=tuple(diff),
        error_types=tuple(sorted(detected_errors)),
    )
