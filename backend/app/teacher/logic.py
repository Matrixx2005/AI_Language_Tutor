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
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.llm.tutor_v2 import looks_like_raw_json
from app.teacher.scenarios import Goal, Scenario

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
    """Các câu hỏi giáo viên đã hỏi (tách theo dấu '?'), giữ thứ tự, bỏ trùng — đưa vào prompt để KHÔNG hỏi lặp."""
    found: list[str] = []
    for text in teacher_texts:
        for q in re.findall(r"[^.!?]*\?", text or ""):
            q = " ".join(q.split())
            if len(q) > 3 and q.casefold() not in {x.casefold() for x in found}:
                found.append(q[:120])
    return found[-keep:]


def recent_history(turns: list[tuple[str, str]], keep_turns: int = HISTORY_TURNS) -> list[tuple[str, str]]:
    """Giữ đúng `keep_turns` lượt gần nhất (mỗi lượt = 1 tin người học + 1 tin giáo viên), nguyên văn."""
    return turns[-2 * keep_turns:] if keep_turns > 0 else []
