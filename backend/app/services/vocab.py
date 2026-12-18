"""Trang Từ vựng: bộ theo chủ đề, từ của tôi, từ tự lưu, lượt ôn/kiểm tra (chấm tất định, 0 LLM).

Danh mục, thẻ và lịch ôn dùng chung với app/services/week10.py (VocabBook, apply_vocab_result).
"""
from __future__ import annotations

import logging
import random
import re
import uuid
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core import limits as limits_module
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.limits import local_day_bounds
from app.learning import vocab_catalog
from app.learning import vocab_quiz as quiz_fn
from app.learning.dictation import CHILD_UNSAFE_WORDS
from app.llm.safety import redact_pii_checked
from app.models import User, VocabProgress, VocabQuiz, VocabUserWord
from app.services import week10
from app.services.week10 import VocabBook, is_child, vocab_mastered, vocab_progress_map

logger = logging.getLogger(__name__)

SESSION_SIZE = 10        # số từ mỗi lượt ôn; từ hộp 1 (mới học hôm qua) luôn được đưa vào đủ
MAX_SESSION_SIZE = 20
MATCH_SIZE = 5
OLD_WORDS_IN_CHECK = 3
HARD_LAPSES = 2
MAX_OWN_WORDS = 300
QUIZ_KEEP_DAYS = 7

_WORD_OK = re.compile(r"[a-z][a-z'-]*(?: [a-z][a-z'-]*){0,3}")
_LINK = re.compile(r"https?:|www\.|@", re.IGNORECASE)
_RUDE = re.compile(r"\b(fuck\w*|shit\w*|bitch\w*|bastard|cunt|dick|porn\w*|địt|đụ|đéo|lồn|cặc|buồi|đĩ|chó đẻ|đồ ngu)\b", re.IGNORECASE)


def _is_hard(row: VocabProgress) -> bool:
    return row.lapses >= HARD_LAPSES and not vocab_mastered(row)


def _word_row(card: dict, row: VocabProgress | None) -> dict:
    example = card["examples"][0] if card["examples"] else None
    return {
        **{k: card[k] for k in ("word", "pos", "level", "meaning_vi", "common_mistake_vi", "own", "box", "due_at", "lapses")},
        "example": {"en": example["en"], "vi": example["vi"], "source": example["source"]} if example else None,
        "status": "new" if row is None else "mastered" if vocab_mastered(row) else "learning",
        "hard": row is not None and _is_hard(row),
        "due_today": False,
    }


def _rows_for(words: list[str], book: VocabBook, progress: dict[str, VocabProgress]) -> list[dict]:
    due = {r.word for r in week10.due_vocab_rows(progress, book)}
    out = []
    for word in words:
        row = progress.get(word)
        card = book.card(word, row)
        if card:
            out.append({**_word_row(card, row), "due_today": word in due})
    return out


def _set_summary(s: dict, book: VocabBook, progress: dict[str, VocabProgress]) -> dict | None:
    entries = [e for w in s["words"] if (e := book.entry(w))]
    if not entries:
        return None
    rows = [progress[e["word"]] for e in entries if e["word"] in progress]
    levels = sorted({e["level"] for e in entries})
    # Mỗi hộp được 20%, thuộc hẳn (xong hộp 5) là 100%: thanh tiến độ nhích lên ngay từ ngày đầu.
    points = sum(5 if r.due_at is None else min(r.box, 5) for r in rows)
    return {
        "id": s["id"], "title_vi": s["title_vi"], "kind": s["kind"], "icon": s["icon"],
        "level": levels[0] if len(levels) == 1 else f"{levels[0]}–{levels[-1]}",
        "total": len(entries), "started": len(rows), "mastered": sum(1 for r in rows if vocab_mastered(r)),
        "percent": round(100 * points / (5 * len(entries))),
    }


def vocab_home(db: Session, user: User) -> dict:
    book = VocabBook.for_user(db, user)
    progress = vocab_progress_map(db, user)
    sets = [s for raw in book.sets(child=is_child(user)) if (s := _set_summary(raw, book, progress))] if week10._lang(user) == "en" else []
    return {
        "summary": week10.vocab_summary(db, user),
        "recent_due": sum(1 for r in week10.due_vocab_rows(progress, book) if r.box == 1),
        "hard": sum(1 for r in progress.values() if _is_hard(r) and book.entry(r.word)),
        "sets": sets,
    }


def vocab_set(db: Session, user: User, set_id: str) -> dict:
    book = VocabBook.for_user(db, user)
    progress = vocab_progress_map(db, user)
    raw = book.find_set(set_id)
    summary = _set_summary(raw, book, progress)
    if summary is None:
        raise AppError(404, "vocab_set_not_found", "Không tìm thấy bộ từ này.")
    return {**summary, "words": _rows_for(raw["words"], book, progress)}


def my_words(db: Session, user: User) -> list[dict]:
    """Từ đã học (mới nhất trước) và từ tự lưu chưa học."""
    book = VocabBook.for_user(db, user)
    progress = vocab_progress_map(db, user)
    waiting = [w for w in reversed(list(book.own)) if w not in progress]
    started = [r.word for r in sorted(progress.values(), key=lambda r: (r.created_at, r.word), reverse=True)]
    return _rows_for([*waiting, *started], book, progress)


# ---------- từ tự lưu ----------


def add_word(db: Session, user: User, *, word: str, meaning_vi: str = "", example_en: str = "") -> dict:
    word = quiz_fn.normalize(word)
    meaning, example = " ".join(meaning_vi.split()), " ".join(example_en.split())
    if not _WORD_OK.fullmatch(word):
        raise AppError(422, "vocab_word_invalid", "Hãy nhập một từ hoặc cụm từ tiếng Anh ngắn (tối đa 4 chữ).")
    free_text = f"{word} {meaning} {example}"
    if redact_pii_checked(free_text)[1] or _LINK.search(free_text):
        raise AppError(422, "vocab_word_private", "Đừng lưu email, số điện thoại hay đường dẫn vào từ vựng nhé.")

    book = VocabBook.for_user(db, user)
    # Trẻ em chỉ lưu từ có trong danh mục học, không có từ người lớn; chữ tự nhập cũng được lọc.
    unsafe = set(re.findall(r"[a-z]+", f"{word} {example}".lower())) & CHILD_UNSAFE_WORDS
    if _RUDE.search(free_text) or (is_child(user) and (unsafe or (word not in book.ngsl and word not in book.topics))):
        raise AppError(422, "vocab_word_not_allowed", "Từ này chưa lưu được. Bạn thử một từ khác nhé.")
    if word in book.own:
        raise AppError(409, "vocab_word_exists", "Từ này đã có trong danh sách của bạn rồi.")
    if len(book.own) >= MAX_OWN_WORDS:
        raise AppError(409, "vocab_words_full", f"Bạn đã lưu đủ {MAX_OWN_WORDS} từ. Hãy xóa bớt từ cũ trước nhé.")
    if not meaning and book.entry(word) is None:
        raise AppError(422, "vocab_meaning_required", "Từ này chưa có nghĩa trong danh mục. Bạn nhập thêm nghĩa tiếng Việt nhé.")
    db.add(VocabUserWord(user_id=user.user_id, language_code=week10._lang(user), word=word, meaning_vi=meaning, example_en=example))
    db.commit()
    return _rows_for([word], VocabBook.for_user(db, user), vocab_progress_map(db, user))[0]


def remove_word(db: Session, user: User, word: str) -> None:
    """Bỏ một từ tự lưu. Từ có trong danh mục thì giữ tiến độ; từ chỉ mình người học có thì xóa luôn tiến độ."""
    word = quiz_fn.normalize(word)
    row = week10.user_vocab_words(db, user).get(word)
    if row is None:
        raise AppError(404, "vocab_word_not_found", "Không tìm thấy từ vựng này trong danh mục học.")
    db.delete(row)
    db.flush()
    if VocabBook.for_user(db, user).entry(word) is None:
        db.execute(delete(VocabProgress).where(VocabProgress.user_id == user.user_id, VocabProgress.language_code == week10._lang(user), VocabProgress.word == word))
    db.commit()


# ---------- ôn và kiểm tra ----------


def _distractor_pool(book: VocabBook, *, child: bool) -> list[dict]:
    words: dict[str, None] = {}
    for s in book.sets(child=child):
        if s["kind"] != "mine" and (not child or s["kind"] == "kids"):
            words.update(dict.fromkeys(s["words"]))
    pool = [e for w in words if (e := book.entry(w))]
    return pool or [e for w in book.glosses if (e := book.entry(w))]


def _weakest_first(rows: list[VocabProgress]) -> list[VocabProgress]:
    return sorted(rows, key=lambda r: (-r.lapses if not vocab_mastered(r) else 1, r.box, r.updated_at, r.word))


def start_quiz(db: Session, user: User, *, kind: str, set_id: str | None = None, words: list[str] | None = None) -> dict:
    """Tạo một lượt ôn. `due`: từ đến hạn; `check`: cuối buổi học từ mới; `set`: kiểm tra một bộ; `hard`: từ hay quên."""
    book = VocabBook.for_user(db, user)
    progress = {w: r for w, r in vocab_progress_map(db, user).items() if book.entry(w)}
    child = is_child(user)
    match_words: list[str] = []
    if kind == "due":
        due = week10.due_vocab_rows(progress, book)
        size = min(MAX_SESSION_SIZE, max(SESSION_SIZE, sum(1 for r in due if r.box == 1)))
        rows = due[:size]
    elif kind == "check":
        start, _ = local_day_bounds(limits_module.utcnow(), get_settings().user_timezone)
        today = [r.word for r in sorted(progress.values(), key=lambda r: r.created_at, reverse=True) if r.created_at >= start]
        asked = [w for w in dict.fromkeys(map(quiz_fn.normalize, words or [])) if w in progress]
        match_words = (asked or today)[:MATCH_SIZE]
        rows = _weakest_first([r for r in progress.values() if r.created_at < start and r.word not in match_words])[:OLD_WORDS_IN_CHECK]
    elif kind == "set":
        in_set = book.find_set(set_id or "")["words"]
        rows = _weakest_first([progress[w] for w in in_set if w in progress])[:SESSION_SIZE]
        if not rows:
            raise AppError(409, "vocab_set_not_started", "Bạn chưa học từ nào trong bộ này. Hãy học vài từ trước nhé.")
    else:
        rows = _weakest_first([r for r in progress.values() if _is_hard(r)])[:SESSION_SIZE]

    quiz_id = uuid.uuid4()
    rng = random.Random(quiz_id.int)
    pool = _distractor_pool(book, child=child)
    questions: list[dict] = []
    # Nối từ cần ít nhất 2 cặp khác nghĩa; chỉ có 1 từ mới thì hỏi bằng câu chọn nghĩa.
    pairs: list[dict] = []
    for e in (book.entry(w) for w in match_words):
        if e and not any(quiz_fn.same_meaning(e["meaning_vi"], p["meaning_vi"]) for p in pairs):
            pairs.append(e)
    if len(pairs) >= 2:
        questions.append(quiz_fn.match_question("q0", pairs))
        matched = {p["word"] for p in pairs}
        match_words = [w for w in match_words if w not in matched]
    asked_rows = [*(progress[w] for w in match_words), *rows]
    for row in asked_rows:
        box = 5 if row.due_at is None else row.box
        questions.append(quiz_fn.build_question(f"q{len(questions)}", book.entry(row.word), box, child=child, pool=pool, rng=rng))

    now = limits_module.utcnow()
    db.execute(delete(VocabQuiz).where(VocabQuiz.user_id == user.user_id, VocabQuiz.created_at < now - timedelta(days=QUIZ_KEEP_DAYS)))
    if questions:
        db.add(VocabQuiz(quiz_id=quiz_id, user_id=user.user_id, language_code=week10._lang(user), kind=kind, questions=questions, results={}, created_at=now))
    db.commit()
    return {"quiz_id": str(quiz_id), "kind": kind, "questions": [quiz_fn.public_question(q) for q in questions]}


def answer_quiz(db: Session, user: User, quiz_id: uuid.UUID, *, question_id: str, answer: str) -> dict:
    """Chấm một câu. Chỉ lần trả lời ĐẦU TIÊN đổi lịch ôn; làm lại trong cùng lượt là luyện tập.

    Gõ sai đúng một lỗi nhỏ → `near`, cho gõ lại một lần (chưa lộ đáp án, chưa tính là quên).
    """
    quiz = db.scalar(select(VocabQuiz).where(VocabQuiz.quiz_id == quiz_id, VocabQuiz.user_id == user.user_id).with_for_update())
    q = next((q for q in quiz.questions if q["id"] == question_id and q["type"] != "match"), None) if quiz else None
    if quiz is None or q is None:
        raise AppError(404, "vocab_quiz_not_found", "Không tìm thấy câu hỏi này. Bạn mở lại trang Từ vựng nhé.")

    book = VocabBook.for_user(db, user)
    real_words = book.ngsl.keys() | book.topics.keys()
    status = quiz_fn.grade_question(q, answer, real_words)
    done = dict(quiz.results or {})
    previous = done.get(question_id, {})
    counted = False
    if not previous.get("final"):
        final = status != "near" or previous.get("near", False)
        done[question_id] = {"status": status, "near": status == "near" or previous.get("near", False), "final": final}
        quiz.results = done
        if not final:
            db.commit()
            return {"status": "near", "final": False, "counted": False}
        # Khóa dòng tiến độ: hai lượt ôn mở cùng lúc không được cùng nâng một hộp.
        row = db.scalar(
            select(VocabProgress)
            .where(VocabProgress.user_id == user.user_id, VocabProgress.language_code == quiz.language_code, VocabProgress.word == q["word"])
            .with_for_update().execution_options(populate_existing=True)
        )
        if row is not None:
            week10.apply_vocab_result(db, user, row, q["word"], status)
            counted = True
    db.commit()
    row = vocab_progress_map(db, user).get(q["word"])
    card = book.card(q["word"], row)
    return {
        "status": status,
        "final": True,
        "counted": counted,
        "answer": q["answer"],
        "answer_id": q.get("answer_id"),
        "word": _word_row(card, row) if card else None,
    }
