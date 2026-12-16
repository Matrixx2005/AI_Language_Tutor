"""Tuần 13 (B2 — sau đăng ký): logic thuần của giáo viên ảo. 0 DB, 0 HTTP, 0 LLM — test trực tiếp.

- parse_teacher_output: parser NGHIÊM cho {reply, corrections:[{wrong, right, code}]}. JSON hỏng/cắt dở → chỉ lấy văn bản
  thuần; KHÔNG BAO GIỜ trả JSON thô cho giao diện (bài học từ commit 77b86fe).
- choose_goals: tối đa 3 mục tiêu (từ thẻ ngữ cảnh nếu cờ A bật, nếu không lấy mặc định kịch bản).
- build_summary: tóm tắt cuối phiên TẤT ĐỊNH (không LLM).
Taxonomy lỗi CHƯA DUYỆT → mọi nhãn lỗi trong tóm tắt ghi là "gợi ý".
"""
from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.i18n import is_en
from app.llm.tutor_v2 import looks_like_raw_json
from app.teacher.scenarios import CLOSING_QUESTIONS, FREE_TOPIC_ID, PREPARED_ANSWERS, STEP_QUESTIONS, Goal, Scenario, slots_for

MAX_TURNS_ADULT = 12
MAX_TURNS_CHILD = 8
MAX_SESSIONS_PER_DAY_ADULT = 5
MAX_SESSIONS_PER_DAY_CHILD = 3
MAX_MESSAGE_CHARS = 300
HISTORY_TURNS = 6  # chỉ giữ 6 lượt (người học + giáo viên) gần nhất nguyên văn; KHÔNG gọi LLM để tóm tắt
MAX_GOALS = 3
MAX_CORRECTIONS_PER_TURN = 2
MAX_ERROR_EVENTS_PER_SESSION = 3
IDLE_TIMEOUT = timedelta(minutes=30)
REPLY_MAX_CHARS = 400
CORRECTION_FIELD_MAX = 120
EXPLAIN_MAX_CHARS = 220  # giải thích cách dùng (tiếng Việt), không tính vào giới hạn từ của câu trả lời
ASKED_QUESTIONS_KEEP = 6
SILENCE_TOKEN = "(no answer)"  # người học bấm "Mình bí rồi" (gửi rỗng)

FALLBACK_REPLY = "Sorry, can you say that again? (Bạn nói lại giúp mình nhé!)"
FALLBACK_REPLY_CHILD = "Can you say that again? (Bé nói lại giúp Bé Mèo nhé!)"

_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL | re.IGNORECASE)
_MARKDOWN = re.compile(r"(\*\*|__|`+|^#+\s*|^\s*[-*]\s+)", re.MULTILINE)
# Lấy được chuỗi "reply" HOÀN CHỈNH từ JSON hỏng phía sau (ví dụ bị cắt ở corrections).
_REPLY_FIELD = re.compile(r'"reply"\s*:\s*"((?:[^"\\]|\\.)*)"', re.DOTALL)
_JSONISH = re.compile(r'[{}\[\]]|"\s*:\s*|"(?:reply|corrections|wrong|right|code)"')


def max_turns(age_group: str) -> int:
    return MAX_TURNS_CHILD if age_group == "child" else MAX_TURNS_ADULT


def max_sessions_per_day(age_group: str) -> int:
    return MAX_SESSIONS_PER_DAY_CHILD if age_group == "child" else MAX_SESSIONS_PER_DAY_ADULT


def max_reply_words(age_group: str) -> int:
    return 25 if age_group == "child" else 40


def is_idle_expired(last_activity_at: datetime, now: datetime) -> bool:
    return now - last_activity_at > IDLE_TIMEOUT


@dataclass(frozen=True)
class Correction:
    wrong: str
    right: str
    code: str
    explain_vi: str = ""  # giải thích cách dùng; rỗng → service bù bằng gợi ý có sẵn theo mã lỗi

    def to_dict(self) -> dict:
        return {"wrong": self.wrong, "right": self.right, "code": self.code, "explain_vi": self.explain_vi}


@dataclass(frozen=True)
class ParsedTurn:
    reply: str
    corrections: tuple[Correction, ...]
    structured: bool  # True = JSON đúng lược đồ; False = dùng văn bản thuần / câu dự phòng
    dropped: int = 0  # số sửa lỗi bị loại (mã lạ, thiếu trường...)


def _clean_reply(text: str) -> str:
    text = _MARKDOWN.sub("", str(text or ""))
    return " ".join(text.split())[:REPLY_MAX_CHARS].strip()


def _safe_plain(text: str, fallback: str) -> str:
    """Văn bản thuần chỉ được dùng khi KHÔNG còn dấu vết JSON; nếu còn → câu dự phòng."""
    cleaned = _clean_reply(text)
    if not cleaned or looks_like_raw_json(cleaned) or _JSONISH.search(cleaned):
        return fallback
    return cleaned


def _valid_correction(item: object, valid_codes: set[str]) -> Correction | None:
    if not isinstance(item, dict) or set(item) - {"wrong", "right", "code", "explain_vi"}:
        return None
    wrong, right, code = item.get("wrong"), item.get("right"), item.get("code")
    explain = item.get("explain_vi", "")
    if not isinstance(explain, str):
        explain = ""
    if not all(isinstance(v, str) for v in (wrong, right, code)):
        return None
    wrong, right, code = " ".join(wrong.split()), " ".join(right.split()), code.strip()
    if not wrong or not right or code not in valid_codes:
        return None
    if wrong.casefold() == right.casefold() or len(wrong) > CORRECTION_FIELD_MAX or len(right) > CORRECTION_FIELD_MAX:
        return None
    if _JSONISH.search(wrong) or _JSONISH.search(right):
        return None
    explain = _clean_reply(explain)[:EXPLAIN_MAX_CHARS]
    if _JSONISH.search(explain) or looks_like_raw_json(explain):
        explain = ""
    return Correction(_clean_reply(wrong), _clean_reply(right), code, explain)


def parse_teacher_output(text: str, valid_codes: Iterable[str], *, truncated: bool = False, age_group: str = "adult") -> ParsedTurn:
    fallback = FALLBACK_REPLY_CHILD if age_group == "child" else FALLBACK_REPLY
    codes = set(valid_codes)
    raw = str(text or "").strip()
    fence = _FENCE.match(raw)
    body = fence.group(1) if fence else raw
    data = None
    if not truncated:
        try:
            data = json.loads(body)
        except (ValueError, TypeError):
            data = None
    if isinstance(data, dict) and set(data) <= {"reply", "corrections"} and isinstance(data.get("reply"), str):
        items = data.get("corrections", [])
        if not isinstance(items, list):
            items = []
        good = [c for c in (_valid_correction(i, codes) for i in items) if c is not None]
        reply = _safe_plain(data["reply"], fallback)
        return ParsedTurn(reply, tuple(good[:MAX_CORRECTIONS_PER_TURN]), structured=reply != fallback,
                          dropped=len(items) - len(good[:MAX_CORRECTIONS_PER_TURN]))
    # JSON hỏng / bị cắt / không đúng lược đồ: chỉ dùng văn bản thuần, không sửa lỗi nào.
    m = _REPLY_FIELD.search(body)
    if m:
        try:
            return ParsedTurn(_safe_plain(json.loads(f'"{m.group(1)}"'), fallback), (), structured=False)
        except ValueError:
            return ParsedTurn(fallback, (), structured=False)
    return ParsedTurn(_safe_plain(body, fallback), (), structured=False)


def choose_goals(scenario: Scenario, card_top_errors: Iterable[str] = (), error_names_vi: dict | None = None) -> tuple[Goal, ...]:
    """Mục tiêu từ thẻ ngữ cảnh (mã lỗi lặp nhiều nhất → mục tiêu cấu trúc, nhãn "gợi ý") rồi bù bằng mặc định kịch bản."""
    names = error_names_vi or {}
    goals: list[Goal] = []
    for code in list(card_top_errors)[:1]:  # tối đa 1 mục tiêu từ thẻ để kịch bản vẫn là trọng tâm
        if code and code != "other":
            goals.append(Goal("structure", f"Chú ý: {names.get(code, code)} (gợi ý)", (), code))
    for g in scenario.goals:
        if len(goals) >= MAX_GOALS:
            break
        goals.append(g)
    return tuple(goals[:MAX_GOALS])


def _word_used(word: str, texts: list[str]) -> bool:
    pattern = re.compile(r"(?<![a-z'])" + re.escape(word.casefold()) + r"(?![a-z'])")
    return any(pattern.search(t.casefold()) for t in texts)


def build_summary(*, turn_count: int, max_turn: int, user_texts: list[str], corrections: list[dict], goals: list[dict],
                  status: str) -> dict:
    """Tóm tắt TẤT ĐỊNH: số lượt, ≤ 3 lỗi chính (đếm theo mã, hòa → theo tên mã), từ mục tiêu đã dùng, gợi ý luyện."""
    counts = Counter(c.get("code") for c in corrections if c.get("code"))
    top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:3]
    examples = {}
    for c in corrections:
        examples.setdefault(c.get("code"), {"wrong": c.get("wrong", ""), "right": c.get("right", ""),
                                            "explain_vi": c.get("explain_vi", "")})
    goal_rows = []
    for g in goals:
        words = list(g.get("words") or [])
        used = [w for w in words if _word_used(w, user_texts)]
        goal_rows.append({"label_vi": g.get("label_vi", ""), "kind": g.get("kind", ""), "words": words,
                          "used_words": used, "achieved": bool(used) if words else None})
    practice = [{"code": code, "count": n, "label": "gợi ý", "example": examples.get(code),
                 "practice": {"method": "POST", "path": "/api/v1/practice/sets", "body": {"target_error_type": code, "size": 5}}}
                for code, n in top]
    return {"turns": turn_count, "max_turns": max_turn, "status": status, "top_errors": practice, "goals": goal_rows,
            "taxonomy_note": "Nhãn lỗi là gợi ý (danh mục lỗi chưa duyệt)."}


def asked_questions(teacher_texts: list[str], keep: int = ASKED_QUESTIONS_KEEP) -> list[str]:
    """Các câu hỏi CỦA GIÁO VIÊN đã hỏi (không tính câu mẫu, xem `teacher_questions`), giữ thứ tự, bỏ trùng
    — đưa vào prompt và vào kiểm tra lặp để KHÔNG hỏi lặp."""
    found: list[str] = []
    for text in teacher_texts:
        for q in teacher_questions(text or ""):
            if len(q) > 3 and q.casefold() not in {x.casefold() for x in found}:
                found.append(q[:120])
    return found[-keep:]


# ---------- Lượt 3: ép "đúng 1 câu hỏi cuối lượt" và chống lặp câu hỏi bằng code ----------

_ABBREVIATIONS = {"mr", "mrs", "ms", "dr", "st", "e.g", "i.e", "etc", "vs", "p.m", "a.m"}
_OPEN_QUOTES = {'"': '"', "“": "”"}
_MODEL_PREFIXES = ("you can say:", "you can say", "try:", "try saying:", "bạn có thể nói:", "bé có thể nói:")
_STOPWORDS = frozenset({"the", "a", "an", "do", "does", "did", "you", "your", "would", "like", "to"})
_WORD_RE = re.compile(r"[a-z0-9']+")
REPEAT_THRESHOLD = 0.7

ACTION_OK, ACTION_TRIMMED, ACTION_NEEDS_REGEN, ACTION_FALLBACK = "ok", "trimmed", "needs_regen", "fallback"
REGEN_QUESTION_CHECK, REGEN_JSON_BROKEN, REGEN_BOTH = "question_check", "json_broken", "both"


def classify_regen_reason(*, structured: bool, check_action: str) -> str:
    """Lý do cần dùng lần sinh lại duy nhất của lượt: '' | 'question_check' | 'json_broken' | 'both'."""
    bad_json = not structured
    bad_q = check_action == ACTION_NEEDS_REGEN
    if bad_json and bad_q:
        return REGEN_BOTH
    if bad_json:
        return REGEN_JSON_BROKEN
    if bad_q:
        return REGEN_QUESTION_CHECK
    return ""


def split_sentences(reply: str) -> list[str]:
    """Tách câu tại . ! ? (giữ nguyên dấu) khi theo sau là khoảng trắng hoặc hết chuỗi.

    - KHÔNG tách bên trong cặp ngoặc kép ("..." hoặc “...”): câu mẫu trong ngoặc kép luôn nằm gọn trong một câu.
    - Một dấu ngoặc kép/ngoặc đơn đóng ngay sau dấu câu thuộc về câu đó (ví dụ `Say "Hi!" now.` hoặc `(Gợi ý nhé!)`).
    - Không tách sau từ viết tắt thường gặp (Mr. Dr. e.g. i.e.) — không nhận diện đầy đủ, chỉ đủ cho câu ngắn A1–B1.
    """
    text = " ".join(str(reply or "").split())
    out: list[str] = []
    buf: list[str] = []
    closing: str | None = None
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        buf.append(ch)
        if closing is not None:
            if ch == closing:
                closing = None
                # `You can say: "Can I have rice?" What drink…` → câu mẫu kết thúc bằng dấu câu + đóng ngoặc,
                # sau đó là chữ HOA → hết câu (còn `Say "Hi!" to her.` thì chưa).
                nxt = text[i + 2] if i + 2 < n and text[i + 1] == " " else ""
                if len(buf) >= 2 and buf[-2] in ".!?" and (i + 1 >= n or nxt.isupper()):
                    out.append("".join(buf).strip())
                    buf = []
        elif ch in _OPEN_QUOTES:
            closing = _OPEN_QUOTES[ch]
        elif ch in ".!?":
            while i + 1 < n and text[i + 1] in ".!?":  # "?!" hoặc "..." cùng thuộc một câu
                i += 1
                buf.append(text[i])
            while i + 1 < n and text[i + 1] in ")”\"'":
                i += 1
                buf.append(text[i])
            at_end = i + 1 >= n or text[i + 1] == " "
            last_word = "".join(buf).rstrip(".!?)”\"'").split(" ")[-1].casefold()
            if at_end and not (ch == "." and last_word in _ABBREVIATIONS):
                out.append("".join(buf).strip())
                buf = []
        i += 1
    tail = "".join(buf).strip()
    if tail:
        out.append(tail)
    return [s for s in out if s]


def _strip_quoted(sentence: str) -> str:
    return re.sub(r'"[^"]*"|“[^”]*”', "", sentence)


def is_model_sentence(sentence: str) -> bool:
    """Câu mẫu cho người học dùng lại (KHÔNG phải câu hỏi của giáo viên). Quy ước:
    - bắt đầu bằng "You can say:" / "Try:" / "Bạn có thể nói:" / "Bé có thể nói:", hoặc
    - dấu "?" cuối câu nằm BÊN TRONG cặp ngoặc kép (sau khi bỏ các đoạn trong ngoặc kép thì câu không còn kết thúc bằng "?").
    """
    s = sentence.strip()
    if s.casefold().startswith(_MODEL_PREFIXES):
        return True
    if not s.rstrip("”\"").endswith("?"):
        return False
    return not _strip_quoted(s).strip().endswith("?")


def _is_note(sentence: str) -> bool:
    """Ghi chú trong ngoặc đơn (thường là gợi ý tiếng Việt) — được phép đứng sau câu hỏi cuối."""
    s = sentence.strip()
    return s.startswith("(") and s.endswith(")")


def _is_teacher_question(sentence: str) -> bool:
    s = sentence.strip()
    return s.endswith("?") and not is_model_sentence(s) and not _is_note(s)


def teacher_questions(reply: str) -> list[str]:
    return [s for s in split_sentences(reply) if _is_teacher_question(s)]


def question_count(reply: str) -> int:
    """Số câu hỏi CỦA GIÁO VIÊN: câu kết thúc bằng "?" và không phải câu mẫu (xem `is_model_sentence`)."""
    return len(teacher_questions(reply))


def normalize_question(q: str) -> str:
    """Chữ thường, bỏ dấu câu, bỏ từ chức năng rất phổ biến (_STOPWORDS), rút gọn khoảng trắng."""
    words = _WORD_RE.findall(str(q or "").casefold().replace("’", "'"))
    return " ".join(w for w in words if w not in _STOPWORDS)


def is_repeat_question(q: str, asked: Iterable[str], threshold: float = REPEAT_THRESHOLD) -> bool:
    """Lặp nếu Jaccard trên tập từ đã chuẩn hóa ≥ threshold với một câu đã hỏi (6 câu gần nhất).
    Câu rất ngắn (≤ 2 từ sau chuẩn hóa, ở một trong hai phía) chỉ so khớp chính xác.
    Giới hạn: chỉ so từ, không hiểu nghĩa — "What would you like to drink?" ({what, drink}) và
    "Which drink do you want?" ({which, drink, want}) KHÔNG bị coi là lặp."""
    a = normalize_question(q)
    sa = set(a.split())
    for prev in list(asked)[-ASKED_QUESTIONS_KEEP:]:
        b = normalize_question(prev)
        sb = set(b.split())
        if len(sa) <= 2 or len(sb) <= 2:
            if a == b:
                return True
            continue
        if len(sa & sb) / len(sa | sb) >= threshold:
            return True
    return False


# ---------- Lượt 5 (H5): ô thông tin người học đã nói ----------

_REQUEST_STARTS = ("can i", "can we", "could i", "could we", "may i", "may we")


def _singular(word: str) -> str:
    """Số nhiều → số ít, quy tắc đơn giản (noodles → noodle, dishes → dish, hobbies → hobby); đủ cho từ A1–B1."""
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith(("ches", "shes", "xes", "sses")):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def _tokens(text: str) -> list[str]:
    return [_singular(w) for w in _WORD_RE.findall(str(text or "").casefold().replace("’", "'"))]


def _find_phrase(tokens: list[str], phrase: str) -> int:
    """Vị trí của cụm từ trong câu (khớp TRỌN từng từ, không phân biệt số ít/nhiều); không có → -1."""
    want = _tokens(phrase)
    return next((i for i in range(len(tokens) - len(want) + 1) if tokens[i:i + len(want)] == want), -1)


def covered_slots(user_texts: Iterable[str], scenario_id: str) -> dict[str, str]:
    """Ô thông tin người học đã nói: {tên ô: từ khóa đã nhắc}. Thuần, tất định, không LLM, không lưu DB.

    - Khớp trọn từ/cụm từ (không khớp chuỗi con: "price" không phải "rice"); trong một tin lấy cụm xuất hiện sớm nhất, dài nhất.
    - Tin sau ghi đè tin trước (người học đổi ý).
    - Câu người học HỎI ("What desserts do you have?") không tính là đã trả lời, trừ lời xin ("Can I have the bill?")
      và ô khai báo `from_questions`.
    Giới hạn: chỉ so từ, không hiểu phủ định ("I don't like milk" vẫn tính là đã nói về đồ uống)."""
    found: dict[str, str] = {}
    for text in user_texts:
        sentences = [(_tokens(s), s.rstrip("\"”)").endswith("?")) for s in split_sentences(text)]
        for slot in slots_for(scenario_id):
            hits: list[tuple[int, int, int, str]] = []
            for n, (tokens, is_question) in enumerate(sentences):
                asking = is_question and not " ".join(tokens).startswith(_REQUEST_STARTS)
                if asking and not slot.from_questions:
                    continue
                for word in slot.keywords:
                    at = _find_phrase(tokens, word)
                    if at >= 0:
                        hits.append((n, at, -len(_tokens(word)), word))
            if hits:
                found[slot.name] = min(hits)[3]
    return found


def told_block(covered: Mapping[str, str]) -> str:
    """Khối thêm vào prompt; rỗng khi người học chưa nói ô nào. Giá trị chỉ là từ khóa soạn sẵn, không phải lời người học."""
    if not covered:
        return ""
    facts = "; ".join(f"{name}={word}" for name, word in covered.items())
    return f"\nAlready told by the learner (do NOT ask about these again): {facts}"


_DETAIL_STARTS = ("what size", "which size", "what kind", "how ")


def asks_covered_slot(question: str, covered: Mapping[str, str], scenario_id: str, *, model: bool = False) -> str:
    """Tên ô đã trả lời mà câu hỏi này hỏi lại; không có → "". `model`: xét câu mẫu thay vì câu hỏi."""
    tokens = _tokens(question)
    asks_detail = " ".join(tokens).startswith(_DETAIL_STARTS)
    for slot in slots_for(scenario_id):
        told = covered.get(slot.name)
        if not told:
            continue
        if any(_find_phrase(tokens, t) >= 0 for t in slot.topics):
            return slot.name
        # Nêu một lựa chọn của ô này là hỏi lại, trừ khi nhắc ĐỦ món đã chọn ("your apple juice") hoặc hỏi chi tiết của nó
        # ("What size juice?"). Trùng một phần thì không đủ: đã gọi apple juice mà hỏi "a juice or dessert?" vẫn là hỏi lại.
        shared = bool(set(_tokens(told)) & set(tokens))
        same = _find_phrase(tokens, told) >= 0 or (shared and (asks_detail or model))
        if (slot.options_are_topics or (model and slot.options_in_models)) and not same and any(
                _find_phrase(tokens, k) >= 0 for k in slot.keywords):
            return slot.name
    return ""


def suggests_covered_slot(sentence: str, covered: Mapping[str, str], scenario_id: str) -> bool:
    """Câu mẫu (trong ngoặc kép hoặc sau "You can say:") mời người học nói lại ô đã trả lời. Câu hỏi của giáo viên xét riêng."""
    if not covered or _is_teacher_question(sentence):
        return False
    quoted = re.findall(r'"[^"]*"|“[^”]*”', sentence)
    parts = quoted or ([sentence] if is_model_sentence(sentence) else [])
    return any(asks_covered_slot(p, covered, scenario_id, model=True) for p in parts)


# ---------- Lượt 7: trả lời câu hỏi của người học ----------

_NUMBER = (r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|sixty|hundred)")
# (loại, người học đang hỏi, dấu hiệu giáo viên đã trả lời). Thứ tự cụ thể trước, chung sau; chỉ xét loại khớp đầu tiên.
QUESTION_KINDS: tuple[tuple[str, str, str], ...] = (
    ("price", r"\bhow much (?:is|are|does|do|for)\b|\bwhat(?:'s| is) the (?:price|cost|total)\b|^how much$",
     rf"\b{_NUMBER}(?: [a-z]+){{0,2}} (?:dollars?|cents?|pounds?|euros?|dong)\b|[$£€]\s?\d|\d\s?[$£€]|\bfree\b"),
    ("distance", r"\bhow (?:far|long)\b|\bhow many minutes\b", rf"\b{_NUMBER}\b|\b(?:near|far|close)\b"),
    ("way", r"\bwhere(?:'s| is| are) (?!you\b|we\b)|\bhow (?:can|do) (?:i|we) (?:get|go)\b",
     r"\b(?:straight|left|right|next to|near|behind|opposite|between|corner|across|in front of)\b"),
    ("dessert_options", r"\b(?:what|which) (?:[a-z]+ )?(?:dessert|fruit)s?\b", r"\b(?:we have|there (?:is|are)|we've got|you can have)\b"),
    ("drink_options", r"\b(?:what|which) (?:[a-z]+ )?drinks?\b|\bwhat do you have to drink\b", r"\b(?:we have|there (?:is|are)|we've got|you can have)\b"),
    ("food_options", r"\bwhat (?:food |dishes |else )?do you have\b|\bwhat(?:'s| is) on the menu\b|\bwhat do you recommend\b",
     r"\b(?:we have|there (?:is|are)|we've got|you can have|recommend|try our)\b"),
)


def unanswered_question(learner_text: str, reply: str, scenario_id: str) -> str:
    """Loại câu hỏi người học vừa hỏi mà `reply` chưa trả lời; không có → "". Chỉ xét loại có câu trả lời soạn sẵn ở kịch bản.

    Dấu hiệu trả lời chỉ tìm trong câu TRẦN THUẬT của giáo viên (không tính câu hỏi, câu mẫu, phần trong ngoặc kép).
    Giới hạn: so mẫu từ, chỉ câu hỏi tiếng Anh thuộc QUESTION_KINDS; không biết câu trả lời đúng hay sai."""
    learner = " ".join(str(learner_text or "").replace("’", "'").casefold().split()).strip(" ?!.\"“”")
    prepared = PREPARED_ANSWERS.get(scenario_id, {})
    for kind, asking, answered in QUESTION_KINDS:
        if kind in prepared and re.search(asking, learner):
            said = " ".join(_strip_quoted(s) for s in split_sentences(reply) if not s.endswith("?") and not is_model_sentence(s))
            said = re.sub(r"\b(?:that's|that is|all|you're) right\b", "", said.casefold().replace("’", "'"))  # "That's right" không phải chỉ đường
            return "" if re.search(answered, said) else kind
    return ""


def add_prepared_answer(reply: str, kind: str, scenario_id: str, max_words: int) -> str:
    """Chèn câu trả lời soạn sẵn ngay trước câu hỏi cuối; quá dài thì bỏ bớt câu nhận xét ở ĐẦU, giữ câu trả lời và câu hỏi."""
    answer = PREPARED_ANSWERS[scenario_id][kind]
    sents = split_sentences(reply)
    q_at = max((i for i, s in enumerate(sents) if _is_teacher_question(s)), default=len(sents))
    tail = " ".join([answer, *sents[q_at:]])
    body = _fit_words(sents[:q_at], tail, max_words) or []
    return " ".join([*body, tail])


def all_slots_covered(covered: Mapping[str, str], scenario_id: str) -> bool:
    slots = slots_for(scenario_id)
    return bool(slots) and all(s.name in covered for s in slots)


def _words(text: str) -> int:
    return len(text.split())


@dataclass(frozen=True)
class EnforceResult:
    reply: str
    action: str  # ok | trimmed | needs_regen | fallback
    reason: str = ""
    questions_before: int = 0
    questions_after: int = 0


def _fit_words(keep: list[str], question: str, max_words: int) -> list[str] | None:
    """Bỏ bớt câu nhận xét từ ĐẦU (giữ câu hỏi, ghi chú sau câu hỏi) cho tới khi ≤ max_words; không vừa → None."""
    body = list(keep)
    while body and _words(" ".join([*body, question])) > max_words:
        body.pop(0)
    return body if _words(" ".join([*body, question])) <= max_words else None


def enforce_single_final_question(reply: str, asked: Iterable[str], *, max_words: int = 40,
                                  covered: Mapping[str, str] | None = None, scenario_id: str = "") -> EnforceResult:
    """Đúng 1 câu hỏi của giáo viên, ở cuối (sau nó chỉ được có ghi chú trong ngoặc đơn), không lặp.

    - ok: đạt sẵn (không sửa gì, kể cả số từ — số từ vẫn do prompt quy định như trước).
    - trimmed: ≥ 2 câu hỏi → giữ câu hỏi CUỐI, bỏ các câu hỏi khác (giữ nhận xét/câu mẫu); sau đó vượt max_words
      thì bỏ câu nhận xét từ đầu, không bao giờ cắt câu hỏi.
    - needs_regen: không có câu hỏi / câu hỏi cuối bị lặp (giống câu cũ, hoặc hỏi lại ô đã trả lời) / câu hỏi không nằm cuối / cắt rồi vẫn không vừa.
    """
    asked = list(asked)
    sents = split_sentences(reply)
    q_idx = [i for i, s in enumerate(sents) if _is_teacher_question(s)]
    n = len(q_idx)
    if n == 0:
        return EnforceResult(reply, ACTION_NEEDS_REGEN, "no_question", 0)
    last = q_idx[-1]
    if any(not _is_note(s) for s in sents[last + 1:]):
        return EnforceResult(reply, ACTION_NEEDS_REGEN, "question_not_last", n)
    question = sents[last]
    if is_repeat_question(question, asked):
        return EnforceResult(reply, ACTION_NEEDS_REGEN, "repeat", n)
    if asks_covered_slot(question, covered or {}, scenario_id):
        return EnforceResult(reply, ACTION_NEEDS_REGEN, "repeat_slot", n)
    # Câu mẫu gợi lại ô đã nói: bỏ câu đó, không tốn lần sinh lại.
    stale = {i for i, s in enumerate(sents[:last]) if suggests_covered_slot(s, covered or {}, scenario_id)}
    if n == 1:
        if stale:
            return EnforceResult(" ".join(s for i, s in enumerate(sents) if i not in stale), ACTION_TRIMMED, "model_slot", 1, 1)
        return EnforceResult(reply, ACTION_OK, "", 1, 1)
    before = [s for i, s in enumerate(sents[:last]) if i not in q_idx and i not in stale]
    notes = sents[last + 1:]
    body = _fit_words(before, " ".join([question, *notes]), max_words)
    if body is None:
        return EnforceResult(reply, ACTION_NEEDS_REGEN, "too_long", n)
    return EnforceResult(" ".join([*body, question, *notes]), ACTION_TRIMMED, "multiple_questions", n, 1)


def regen_instruction(reason: str, asked: Iterable[str], *, json_broken: bool = False) -> str:
    """Một dòng chỉ dẫn thêm vào cuối system prompt cho lần sinh lại DUY NHẤT (gộp cả lỗi JSON hỏng và lỗi câu hỏi nếu có)."""
    problem = {"no_question": "had no question", "repeat": "repeated a question you already asked",
               "repeat_slot": "asked about something the learner already told you",
               "question_not_last": "did not end with your question", "too_long": "was too long"}.get(reason, "broke the rules")
    asked_text = " | ".join(asked) or "none yet"
    if json_broken and reason:
        return (
            f"\nYour last reply {problem} AND was invalid/incomplete JSON (corrections were lost). "
            f'Return ONLY one valid compact JSON object {{"reply": "...", "corrections": [...]}}, include every real learner '
            f"mistake with Vietnamese explain_vi WITH diacritics, put any model sentence inside double quotes, then ask "
            f"exactly ONE NEW question as the last sentence. Questions already asked (do not repeat): {asked_text}"
        )
    if json_broken:
        return (
            "\nYour last output was invalid or incomplete JSON (corrections were lost). "
            'Return ONLY one valid compact JSON object {"reply": "...", "corrections": [...]}, include every real learner '
            "mistake with Vietnamese explain_vi WITH diacritics, put any model sentence inside double quotes, then ask "
            f"exactly ONE NEW question as the last sentence. Questions already asked (do not repeat): {asked_text}"
        )
    return (f"\nYour last reply {problem}. Rewrite it: react briefly, put any model sentence inside double quotes, then ask "
            f"exactly ONE NEW question as the last sentence. Questions already asked (do not repeat): {asked_text}")


def fallback_reply(reply: str, question: str, max_words: int, covered: Mapping[str, str] | None = None,
                   scenario_id: str = "") -> str:
    """Giữ phần nhận xét ngắn (không phải câu hỏi của giáo viên) rồi ghép câu hỏi soạn sẵn; luôn đúng 1 câu hỏi ở cuối."""
    keep = [s for s in split_sentences(reply) if not _is_teacher_question(s) and not _is_note(s)
            and not suggests_covered_slot(s, covered or {}, scenario_id)]
    body = _fit_words(keep, question, max_words) or []
    return " ".join([*body, question])


def recent_history(turns: list[tuple[str, str]], keep_turns: int = HISTORY_TURNS) -> list[tuple[str, str]]:
    """Giữ đúng `keep_turns` lượt gần nhất (mỗi lượt = 1 tin người học + 1 tin giáo viên), nguyên văn."""
    return turns[-2 * keep_turns:] if keep_turns > 0 else []


def fallback_question(scenario_id: str, step_index: int, asked: Iterable[str], age_group: str = "adult",
                      covered: Mapping[str, str] | None = None) -> str:
    """Câu hỏi soạn sẵn (scenarios.STEP_QUESTIONS): bước hiện tại; nếu đã hỏi (kể cả diễn đạt gần giống) thì bước kế tiếp
    chưa hỏi; hết bước thì câu kết thúc nhẹ (CLOSING_QUESTIONS) chưa hỏi; tất cả đã hỏi → câu kết thúc đầu tiên.
    Bỏ qua bước hỏi lại ô người học đã nói (`covered`); đã đủ mọi ô của kịch bản → câu kết thúc."""
    asked, covered = list(asked), covered or {}
    adult, child = STEP_QUESTIONS.get(scenario_id, STEP_QUESTIONS[FREE_TOPIC_ID])
    steps = child if age_group == "child" else adult
    remaining = () if all_slots_covered(covered, scenario_id) else steps[max(0, step_index):]
    for q in (*remaining, *CLOSING_QUESTIONS):
        if not is_repeat_question(q, asked) and not asks_covered_slot(q, covered, scenario_id):
            return q
    return CLOSING_QUESTIONS[0]


_VI_CHARS = set("ăâđêôơưàáạảãằắặẳẵầấậẩẫèéẹẻẽềếệểễìíịỉĩòóọỏõồốộổỗờớợởỡùúụủũừứựửữỳýỵỷỹ")


def is_stuck_message(text: str) -> bool:
    """Người học bí: bấm "Mình bí rồi" (SILENCE_TOKEN) hoặc viết tiếng Việt — prompt yêu cầu giáo viên hỏi lại câu trước."""
    t = (text or "").strip()
    return not t or t == SILENCE_TOKEN or any(ch in _VI_CHARS for ch in t.casefold())


def asked_for_check(asked: list[str], learner_text: str) -> list[str]:
    """Danh sách dùng để kiểm tra lặp: lượt bí được phép hỏi lại câu hỏi GẦN NHẤT (theo prompt), các câu cũ hơn thì không."""
    return asked[:-1] if is_stuck_message(learner_text) else asked


def usable_explain_vi(text: str) -> str:
    """Giải thích tiếng Việt chỉ dùng được khi CÓ DẤU (có ít nhất một chữ cái tiếng Việt có dấu / đ).
    LLM đôi khi viết không dấu ("Tu near khong di kem voi gioi tu of nhe") → trả "" để service bù bằng gợi ý soạn sẵn
    theo mã lỗi. Câu tiếng Việt thật gần như luôn có dấu, nên quy tắc này hiếm khi loại nhầm."""
    t = (text or "").strip()
    has_vi = any(ch in _VI_CHARS for ch in t.casefold())
    return t if has_vi != is_en() else ""  # giao diện tiếng Anh thì ngược lại: chỉ nhận lời giải thích không có chữ Việt
