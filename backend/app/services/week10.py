"""Tuần 10 (Phần A): Nghiệp vụ Từ vựng (Leitner), Chép chính tả, Bài hôm nay và Gói bài ngắn."""
from __future__ import annotations

import json
import logging
import re
import uuid
from collections import Counter
from datetime import timedelta
from functools import lru_cache
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import limits as limits_module
from app.core.config import PROJECT_ROOT, get_settings
from app.core.errors import AppError
from app.core.languages import get_language_config
from app.core.limits import local_day_bounds
from app.learning import daily_plan as plan_fn
from app.learning import dictation as dict_fn
from app.learning import scheduler
from app.learning import vocab_catalog
from app.learning import story_packs as pack_fn
from app.learning.display_names import topic_name
from app.learning.recommendations import (
    LEVEL_RANK,
    LearnerRecommendationState,
    load_lesson_graph,
    recommend_lessons,
)
from app.models import (
    DailyPlanCompletion,
    DailyPlanSnapshot,
    DictationAttempt,
    DictationFlag,
    ErrorEvent,
    Exercise,
    ExerciseAttempt,
    PlacementResult,
    ReviewItem,
    StoryPackAttempt,
    TopicMastery,
    User,
    VocabProgress,
    VocabUserWord,
)
from app.retrieval.extended import TatoebaPair, load_ngsl, load_tatoeba

logger = logging.getLogger(__name__)

VOCAB_GLOSSES_PATH = PROJECT_ROOT / "data" / "extended" / "vocab_glosses_vi.json"
APPROX_LEVEL_NOTE = "Ánh xạ xấp xỉ theo tần suất NGSL, không phải CEFR chính thức."


def _lang(user: User) -> str:
    return user.profile.language_code if user.profile else "en"


def _level(user: User) -> str:
    return user.profile.current_level_code if user.profile else "A1"


def level_preference(level: str, target: str) -> tuple[int, int]:
    """Thứ tự cấp độ khi chọn từ mới: đúng trình độ trước, rồi các cấp thấp hơn (gần trước), cuối cùng mới tới cấp cao hơn."""
    order = {lv: i for i, lv in enumerate(("A1", "A2", "B1"))}
    have, want = order.get(level, 0), order.get(target, 0)
    if have == want:
        return (0, 0)
    return (1, want - have) if have < want else (2, have - want)


def ngsl_approx_level(rank: int) -> str:
    if rank <= 800:
        return "A1"
    if rank <= 1800:
        return "A2"
    return "B1"


@lru_cache(maxsize=2)
def load_vocab_glosses(path: Path = VOCAB_GLOSSES_PATH) -> dict[str, dict]:
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        items = raw.get("items", raw) if isinstance(raw, dict) else raw
        if isinstance(items, list):
            return {str(it["word"]).lower(): it for it in items if isinstance(it, dict) and it.get("word")}
    except (OSError, ValueError, TypeError):
        return {}
    return {}


@lru_cache(maxsize=2)
def _vocab_example_index() -> dict[str, list[TatoebaPair]]:
    """Ánh xạ từ tiếng Anh (lowercase) → tối đa 2 câu Tatoeba đã lọc an toàn trẻ em."""
    idx: dict[str, list[TatoebaPair]] = {}
    # Câu dịch thô ("Im mồm vào…") không hợp làm ví dụ cho trẻ.
    rude_vi = re.compile(r"\b(mồm|câm|ngu|chết|giết|đồ khốn)\b", re.IGNORECASE)
    word_re = re.compile(r"[a-zA-Z]+")
    for pair in load_tatoeba():
        if not dict_fn.is_child_safe_dictation(pair.en, pair.vi) or rude_vi.search(pair.vi):
            continue
        seen_in_pair: set[str] = set()
        for w in word_re.findall(pair.en):
            lw = w.lower()
            if lw in seen_in_pair or len(lw) < 2:
                continue
            seen_in_pair.add(lw)
            bucket = idx.setdefault(lw, [])
            if len(bucket) < 2:
                bucket.append(pair)
    return idx


def _is_content_approved(status: str | None, show_unreviewed: bool) -> bool:
    """Tuần 11B: khi show_unreviewed=False, CHỈ phục vụ nội dung review_status == 'approved'."""
    return show_unreviewed or status == "approved"


def show_unreviewed_for(user: User | None) -> bool:
    """Nội dung Tuần 10 chưa duyệt có được hiện cho người này không.

    SHOW_UNREVIEWED_CONTENT=true: hiện cho mọi người. Ngoài ra SHOW_UNREVIEWED_CONTENT_ADULTS=true (mặc định false) cho phép
    nhóm adult/teen; nhóm child (và khi không rõ người dùng) chỉ thấy nội dung đã duyệt.
    """
    settings = get_settings()
    if settings.show_unreviewed_content:
        return True
    if user is None or not settings.show_unreviewed_content_adults:
        return False
    age = getattr(getattr(user, "profile", None), "age_group", None) or "child"
    return age in ("adult", "teen")


# ---------- A1: Từ vựng ----------


def _vocab_word_visible(gloss: dict | None, show_unreviewed: bool) -> bool:
    """Thẻ từ chỉ hiện khi nghĩa đã duyệt (hoặc bật SHOW_UNREVIEWED_CONTENT). Dùng chung cho danh sách và bộ đếm."""
    return show_unreviewed or (gloss is not None and _is_content_approved(gloss.get("review_status"), False))


def user_vocab_words(db: Session, user: User) -> dict[str, VocabUserWord]:
    """Từ người học tự lưu (từ → dòng), cũ trước. Chưa chạy migration thì coi như chưa lưu từ nào."""
    if not _table_ready(db, "vocab_user_words"):
        return {}
    rows = db.scalars(
        select(VocabUserWord)
        .where(VocabUserWord.user_id == user.user_id, VocabUserWord.language_code == _lang(user))
        .order_by(VocabUserWord.created_at, VocabUserWord.word)
    )
    return {r.word: r for r in rows}


class VocabBook:
    """Danh mục từ một người học được thấy: bộ chủ đề + NGSL + từ tự lưu, đã lọc theo trạng thái duyệt.

    Mọi danh sách, bộ đếm và câu hỏi đều hỏi qua đây nên luôn khớp nhau.
    """

    def __init__(self, show_unreviewed: bool, own: dict[str, VocabUserWord] | None = None, *, child: bool = False) -> None:
        self.show_unreviewed = show_unreviewed
        self.own = own or {}
        self.topics, self.topic_sets = vocab_catalog.for_audience(*vocab_catalog.load_topic_data(), child=child)
        self.glosses = load_vocab_glosses()
        self.ngsl = load_ngsl()
        self._examples = _vocab_example_index()

    @classmethod
    def for_user(cls, db: Session, user: User) -> "VocabBook":
        return cls(show_unreviewed_for(user), user_vocab_words(db, user), child=is_child(user))

    def entry(self, word: str) -> dict | None:
        """Nghĩa, cấp độ, từ loại, ví dụ của một từ; None nếu không có nghĩa, chưa được xem, hoặc là từ chức năng."""
        gloss = vocab_catalog.resolve_entry(word, self.topics, self.glosses)
        if gloss is not None and not _vocab_word_visible(gloss, self.show_unreviewed):
            gloss = None
        own = self.own.get(word)
        meaning = (own.meaning_vi if own else "") or (gloss or {}).get("meaning_vi", "")
        if not meaning or (own is None and vocab_catalog.is_function_word(word, (gloss or {}).get("pos"))):
            return None
        examples: list[dict] = []
        if own and own.example_en:
            examples.append({"id": f"own-{word}", "en": own.example_en, "vi": "", "source": "own", "review_status": "own"})
        if gloss and gloss.get("example_en"):
            examples.append({"id": f"topic-{word}", "en": gloss["example_en"], "vi": gloss.get("example_vi", ""),
                             "source": "topic", "review_status": gloss.get("review_status", "unreviewed")})
        examples += [
            {"id": ex.pair_id, "en": ex.en, "vi": ex.vi, "source": "Tatoeba", "review_status": ex.review_status}
            for ex in self._examples.get(word, []) if _is_content_approved(ex.review_status, self.show_unreviewed)
        ]
        rank = self.ngsl.get(word)
        return {
            "word": word,
            "ngsl_rank": rank or 0,
            "level": (gloss or {}).get("level") or ngsl_approx_level(rank or 1500),
            "pos": (gloss or {}).get("pos", ""),
            "meaning_vi": meaning,
            "common_mistake_vi": (gloss or {}).get("common_mistake_vi", ""),
            "examples": examples[:2],
            "review_status": "own" if own and own.meaning_vi else (gloss or {}).get("review_status", "unreviewed"),
            "own": own is not None,
        }

    def level(self, word: str) -> str:
        """Cấp độ hiển thị của một từ (cùng cách tính với `entry`), dùng để xếp thứ tự mà không dựng cả thẻ."""
        gloss = vocab_catalog.resolve_entry(word, self.topics, self.glosses)
        return (gloss or {}).get("level") or ngsl_approx_level(self.ngsl.get(word) or 1500)

    def card(self, word: str, progress: VocabProgress | None = None) -> dict | None:
        entry = self.entry(word)
        if entry is None:
            return None
        return {
            **entry,
            "level_note": APPROX_LEVEL_NOTE,
            "box": progress.box if progress else 0,
            "due_at": progress.due_at.isoformat() if (progress and progress.due_at) else None,
            "lapses": progress.lapses if progress else 0,
        }

    def sets(self, *, child: bool) -> list[dict]:
        """Các bộ theo thứ tự nên thấy trước: trẻ em thấy bộ thiếu nhi trước; bộ tự lưu luôn đứng đầu khi có từ."""
        rank = {"kids": 0, "topic": 1, "common": 2} if child else {"topic": 0, "common": 1, "kids": 2}
        built = [*self.topic_sets, *vocab_catalog.common_sets(self.glosses)]
        built.sort(key=lambda s: rank.get(s["kind"], 9))
        if self.own:
            built.insert(0, {"id": vocab_catalog.MINE_SET_ID, "title_vi": "Từ tôi đã lưu", "icon": "mine", "kind": "mine", "words": list(self.own)})
        return built

    def find_set(self, set_id: str) -> dict:
        found = next((s for s in self.sets(child=False) if s["id"] == set_id), None)
        if found is None:
            raise AppError(404, "vocab_set_not_found", "Không tìm thấy bộ từ này.")
        return found


def is_child(user: User) -> bool:
    return (getattr(getattr(user, "profile", None), "age_group", None) or "child") == "child"


def vocab_progress_map(db: Session, user: User) -> dict[str, VocabProgress]:
    rows = db.scalars(select(VocabProgress).where(VocabProgress.user_id == user.user_id, VocabProgress.language_code == _lang(user)))
    return {r.word: r for r in rows}


def default_new_word_order(book: VocabBook, target_level: str, *, child: bool) -> list[str]:
    """Thứ tự từ mới khi người học không chọn bộ (hàm thuần): trẻ em học bộ thiếu nhi trước; còn lại theo trình độ
    hiện tại (đúng trình độ → cấp thấp hơn chưa học → cấp cao hơn), trong cùng cấp thì từ của bộ chủ đề (đã soạn,
    có ví dụ) trước, rồi từ thông dụng hơn trước. Từ nào chưa xem được thì người gọi bỏ qua khi dựng thẻ."""
    ordered = [w for s in book.topic_sets if s["kind"] == "kids" for w in s["words"]] if child else []
    topic_order = {w: i for i, w in enumerate(w for s in book.topic_sets if s["kind"] == "topic" for w in s["words"])}
    ordered += sorted(dict.fromkeys([*topic_order, *book.ngsl]), key=lambda w: (
        level_preference(book.level(w), target_level),
        0 if w in topic_order else 1,
        book.ngsl.get(w) or 99_999,
        topic_order.get(w, 0),
    ))
    return list(dict.fromkeys(ordered))


def get_new_vocab_cards(db: Session, user: User, limit: int | None = None, set_id: str | None = None) -> list[dict]:
    """Tối đa N từ chưa học (không vượt hạn mức từ mới mỗi ngày), mỗi từ có nghĩa và ≥ 1 câu ví dụ.

    Có `set_id`: lấy đúng thứ tự của bộ. Không có: theo trình độ hiện tại (xem `default_new_word_order`).
    """
    if _lang(user) != "en":
        return []
    settings = get_settings()
    daily_cap = getattr(user.profile, "vocab_daily_new_limit", None) or settings.vocab_default_daily_new
    start, _ = local_day_bounds(limits_module.utcnow(), settings.user_timezone)
    known = vocab_progress_map(db, user)
    learned_today = sum(1 for r in known.values() if r.created_at is not None and r.created_at >= start)
    wanted = min(limit or daily_cap, daily_cap - learned_today)
    if wanted <= 0:
        return []

    book = VocabBook.for_user(db, user)
    if set_id:
        ordered = list(book.find_set(set_id)["words"])
    else:
        ordered = default_new_word_order(book, _level(user), child=is_child(user))
    cards: list[dict] = []
    for word in dict.fromkeys(ordered):
        card = book.card(word) if word not in known else None
        # Từ tự lưu không bắt buộc có ví dụ; từ của danh mục thì phải có.
        if card is None or not (card["examples"] or card["own"]):
            continue
        cards.append(card)
        if len(cards) >= wanted:
            break
    return cards


def due_vocab_rows(progress: dict[str, VocabProgress], book: VocabBook) -> list[VocabProgress]:
    """Từ đến hạn hôm nay mà người học ôn được; từ ở hộp 1 (mới học hôm qua hoặc vừa quên) đứng trước."""
    now, tz = limits_module.utcnow(), get_settings().user_timezone
    rows = [r for r in progress.values() if scheduler.is_due_today(r.due_at, now, tz) and book.entry(r.word)]
    return sorted(rows, key=lambda r: (r.box != 1, r.due_at, r.word))


def get_due_vocab_cards(db: Session, user: User, limit: int = 20) -> list[dict]:
    book = VocabBook.for_user(db, user)
    return [c for r in due_vocab_rows(vocab_progress_map(db, user), book)[:limit] if (c := book.card(r.word, r))]


def apply_vocab_result(db: Session, user: User, row: VocabProgress | None, word: str, result: str) -> VocabProgress:
    """Cập nhật lịch ôn của một từ. `result`: correct | near (lỗi gõ nhỏ) | wrong.

    - Từ mới (nhớ hay chưa) luôn gặp lại vào NGÀY MAI.
    - Đúng lúc chưa đến hạn (tự kiểm tra sớm, bấm lại) → giữ nguyên lịch, không đẩy xa hơn.
    - Lỗi gõ nhỏ → giữ hộp, mai ôn lại, không tính là quên.
    - Sai → về hộp 1, mai ôn lại; sai nhiều lần trong ngày chỉ tính quên một lần.
    """
    lang = _lang(user)
    cfg = get_language_config(lang).learning
    intervals = cfg.review_intervals_days if cfg else (1, 2, 4, 8, 16)
    tz = get_settings().user_timezone
    now = limits_module.utcnow()
    last = "correct" if result == "correct" else "incorrect"
    if row is None:
        first = scheduler.start_review(now, tz, intervals)
        row = VocabProgress(user_id=user.user_id, language_code=lang, word=word, box=first.box, due_at=first.due_at, lapses=0, last_result=last)
        db.add(row)
        return row
    if result == "correct":
        if scheduler.is_due_today(row.due_at, now, tz):
            sched = scheduler.after_review(row.box, row.lapses, True, now, tz, intervals)
            row.box, row.due_at = sched.box, sched.due_at
    elif result == "near":
        row.due_at = scheduler.local_midnight_after(now, 1, tz)
    elif row.box != 1 or scheduler.is_due_today(row.due_at, now, tz):
        sched = scheduler.after_review(row.box, row.lapses, False, now, tz, intervals)
        row.box, row.due_at, row.lapses = sched.box, sched.due_at, sched.lapses
    row.last_result = last
    return row


def submit_vocab_review(db: Session, user: User, *, word: str, remembered: bool, near: bool = False,
                        submission_key: str | None = None) -> dict:
    """Nộp 'nhớ / gần nhớ / chưa nhớ' cho thẻ từ vựng của chính mình; trùng lặp `submission_key` là idempotent."""
    norm_word = word.strip().lower()
    book = VocabBook.for_user(db, user)
    if norm_word not in book.ngsl and norm_word not in book.topics and norm_word not in book.own:
        raise AppError(404, "vocab_word_not_found", "Không tìm thấy từ vựng này trong danh mục học.")

    row = vocab_progress_map(db, user).get(norm_word)
    # Idempotent: không tăng hộp hai lần nếu mạng gửi lặp cùng submission_key
    replay = row is not None and bool(submission_key) and row.last_submission_key == submission_key
    if not replay:
        row = apply_vocab_result(db, user, row, norm_word, "near" if near else "correct" if remembered else "wrong")
        row.last_submission_key = submission_key
        db.commit()
        db.refresh(row)
    return {
        "word": row.word,
        "box": row.box,
        "due_at": row.due_at.isoformat() if row.due_at else None,
        "lapses": row.lapses,
        "last_result": row.last_result,
        "idempotent_replay": replay,
    }


def vocab_mastered(row: VocabProgress) -> bool:
    return row.due_at is None or row.box >= 4


def vocab_summary(db: Session, user: User) -> dict:
    settings = get_settings()
    progress = vocab_progress_map(db, user)
    start, _ = local_day_bounds(limits_module.utcnow(), settings.user_timezone)
    return {
        "total_started": len(progress),
        "mastered": sum(1 for r in progress.values() if vocab_mastered(r)),
        # Chỉ đếm thẻ người học thật sự ôn được (cùng điều kiện với get_due_vocab_cards).
        "due_today": len(due_vocab_rows(progress, VocabBook.for_user(db, user))),
        "daily_new_limit": getattr(user.profile, "vocab_daily_new_limit", None) or settings.vocab_default_daily_new,
        # Cùng cách đếm với get_new_vocab_cards: đủ hạn mức thì hôm nay không còn thẻ mới.
        "new_today": sum(1 for r in progress.values() if r.created_at is not None and r.created_at >= start),
    }


# ---------- A2: Chép chính tả ----------


def _hidden_dictation_ids(db: Session, user: User) -> set[str]:
    """Ẩn ngay với người báo, và ẩn với mọi người khi số lượt báo >= ngưỡng cấu hình."""
    threshold = get_settings().dictation_flag_hide_threshold
    own_flags = set(db.scalars(select(DictationFlag.pair_id).where(DictationFlag.user_id == user.user_id)))
    global_hidden = set(
        db.scalars(
            select(DictationFlag.pair_id)
            .group_by(DictationFlag.pair_id)
            .having(func.count(DictationFlag.flag_id) >= threshold)
        )
    )
    return own_flags | global_hidden


def safe_dictation_pool(db: Session, user: User, level: str | None = None) -> list[TatoebaPair]:
    hidden = _hidden_dictation_ids(db, user)
    target = level or _level(user)
    show_unreviewed = show_unreviewed_for(user)
    out: list[TatoebaPair] = []
    for pair in load_tatoeba():
        if pair.pair_id in hidden:
            continue
        if not _is_content_approved(pair.review_status, show_unreviewed):
            continue
        if not dict_fn.is_child_safe_dictation(pair.en, pair.vi):
            continue
        if target and pair.level != target:
            continue
        out.append(pair)
    if not out:
        target_rank = LEVEL_RANK.get(target, 1) if target else 3
        out = [
            p for p in load_tatoeba()
            if p.pair_id not in hidden
            and _is_content_approved(p.review_status, show_unreviewed)
            and dict_fn.is_child_safe_dictation(p.en, p.vi)
            and LEVEL_RANK.get(p.level, 1) <= target_rank
        ]
    return out


def next_dictation_item(db: Session, user: User, level: str | None = None) -> dict:
    pool = safe_dictation_pool(db, user, level)
    if not pool:
        raise AppError(404, "dictation_not_available", "Chưa có câu chép chính tả phù hợp.")
    recent_ids = set(
        db.scalars(
            select(DictationAttempt.pair_id)
            .where(DictationAttempt.user_id == user.user_id)
            .order_by(DictationAttempt.created_at.desc())
            .limit(20)
        )
    )
    picked = next((p for p in pool if p.pair_id not in recent_ids), pool[0])
    return {
        "pair_id": picked.pair_id,
        "level": picked.level,
        "vi_hint": picked.vi,
        "speak_text": picked.en,  # chỉ dùng cho trình duyệt phát âm Web Speech API (bài tự học)
        "word_count": len(picked.en.split()),
        "source": "Tatoeba",
        "review_status": picked.review_status,
        "client_note": "Văn bản được gửi để trình duyệt tự đọc bằng Web Speech API (bài tự học, không lưu âm thanh).",
    }


def submit_dictation(db: Session, user: User, *, pair_id: str, user_text: str, listen_count: int = 1) -> dict:
    pair = next((p for p in load_tatoeba() if p.pair_id == pair_id), None)
    if pair is None or not dict_fn.is_child_safe_dictation(pair.en, pair.vi):
        raise AppError(404, "dictation_not_found", "Không tìm thấy câu chép chính tả này.")

    grade = dict_fn.grade_dictation(pair.en, user_text)
    row = DictationAttempt(
        user_id=user.user_id,
        language_code=_lang(user),
        pair_id=pair.pair_id,
        user_text=user_text,
        score=grade.score,
        is_correct=grade.is_correct,
        diff_json=grade.to_dict()["diff"],
        error_types=list(grade.error_types),
        listen_count=listen_count,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {
        "attempt_id": str(row.attempt_id),
        "pair_id": pair.pair_id,
        "expected_text": pair.en,
        "vi_translation": pair.vi,
        "source": "Tatoeba",
        **grade.to_dict(),
    }


def flag_dictation(db: Session, user: User, *, pair_id: str, reason: str | None = None) -> dict:
    pair = next((p for p in load_tatoeba() if p.pair_id == pair_id), None)
    if pair is None:
        raise AppError(404, "dictation_not_found", "Không tìm thấy câu chép chính tả này.")

    existing = db.scalar(
        select(DictationFlag).where(DictationFlag.user_id == user.user_id, DictationFlag.pair_id == pair_id)
    )
    if existing is None:
        db.add(DictationFlag(user_id=user.user_id, pair_id=pair_id, reason=reason))
        db.commit()

    total_flags = db.scalar(
        select(func.count()).select_from(DictationFlag).where(DictationFlag.pair_id == pair_id)
    ) or 0
    return {
        "pair_id": pair_id,
        "hidden_for_you": True,
        "hidden_globally": total_flags >= get_settings().dictation_flag_hide_threshold,
    }


# ---------- A3: Bài hôm nay (DailyPlan) ----------


def get_today_plan(db: Session, user: User) -> dict:
    lang = _lang(user)
    user_level = _level(user)
    user_rank = LEVEL_RANK.get(user_level, 1)
    settings = get_settings()
    now = limits_module.utcnow()
    start, _ = local_day_bounds(now, settings.user_timezone)
    plan_date = now.astimezone(limits_module.ZoneInfo(settings.user_timezone)).date().isoformat()
    seed = int(uuid.UUID(str(user.user_id)).int % 1_000_003) + int(plan_date.replace("-", ""))

    mastery_rows = list(
        db.scalars(
            select(TopicMastery).where(TopicMastery.user_id == user.user_id, TopicMastery.language_code == lang)
        )
    )
    mastery_map = {m.document_id: float(m.mastery) for m in mastery_rows}
    has_placement = (
        db.scalar(
            select(PlacementResult.result_id)
            .where(
                PlacementResult.user_id == user.user_id,
                PlacementResult.language_code == lang,
                PlacementResult.status == "completed",
            )
            .limit(1)
        )
        is not None
    )

    # 1) Thẻ ôn đến hạn (bài tập + từ vựng) — sắp xếp tất định
    due_ex_rows = list(
        db.scalars(
            select(ReviewItem)
            .where(
                ReviewItem.user_id == user.user_id,
                ReviewItem.language_code == lang,
                ReviewItem.due_at.is_not(None),
                ReviewItem.due_at < start + timedelta(days=1),
            )
            .order_by(ReviewItem.due_at, ReviewItem.exercise_id)
            .limit(5)
        )
    )
    due_ex_map = (
        {
            e.exercise_id: e
            for e in db.scalars(select(Exercise).where(Exercise.exercise_id.in_([r.exercise_id for r in due_ex_rows])))
        }
        if due_ex_rows
        else {}
    )
    due_reviews = [
        {
            "id": str(r.exercise_id),
            "title": f"Ôn lại: {r.error_type}",
            "target_key": (due_ex_map[r.exercise_id].document_id if r.exercise_id in due_ex_map else None) or r.error_type,
        }
        for r in due_ex_rows
    ]
    due_vocab = get_due_vocab_cards(db, user, limit=5)
    due_reviews.extend(
        {"id": f"v-{c['word']}", "title": f"Ôn từ: {c['word']}", "target_key": f"vocab:{c['word']}"}
        for c in due_vocab
    )

    # 2) Câu chép chính tả an toàn (không vượt trình độ hiện tại)
    dict_pool = [
        {"id": p.pair_id, "title": f"Nghe chép ({p.level})", "level": p.level, "target_key": p.pair_id}
        for p in safe_dictation_pool(db, user)
        if LEVEL_RANK.get(p.level, 1) <= user_rank
    ][:15]

    # 3) Từ mới (không vượt trình độ hiện tại)
    vocab_pool = [
        {"id": c["word"], "title": f"Từ mới: {c['word']}", "level": c["level"], "target_key": c["word"]}
        for c in get_new_vocab_cards(db, user, limit=6)
        if LEVEL_RANK.get(c.get("level", "A1"), 1) <= user_rank
    ]

    # 4) Bài luyện đúng lỗi hay mắc 7 ngày gần nhất (xếp theo tần suất giảm dần, tất định) + fallback theo recommend_lessons
    week_ago = now - timedelta(days=7)
    recent_errs = Counter(
        db.scalars(select(ErrorEvent.error_type).where(ErrorEvent.user_id == user.user_id, ErrorEvent.created_at >= week_ago))
    )
    ranked_errs = [err for err, _cnt in sorted(recent_errs.items(), key=lambda kv: (-kv[1], kv[0]))]

    ex_query = select(Exercise).where(
        Exercise.language_code == lang,
        Exercise.validation_status == "validated",
        Exercise.review_status != "rejected_by_human",
    )
    if not settings.show_unreviewed_exercises:
        ex_query = ex_query.where(Exercise.review_status == "approved")
    # Cùng điều kiện hiển thị với GET /exercises/{id}: bước "Mở" không bao giờ trỏ tới bài người học không mở được.
    from app.services.exercises import is_kids_topic_exercise_allowed

    ex_rows = [
        e for e in db.scalars(ex_query.order_by(Exercise.document_id, Exercise.exercise_id))
        if is_kids_topic_exercise_allowed(e, show_unreviewed_content=settings.show_unreviewed_content)
    ]

    error_exercises: list[dict] = []
    for err_rank, err_code in enumerate(ranked_errs):
        for e in ex_rows:
            if e.error_type == err_code:
                error_exercises.append(
                    {
                        "id": str(e.exercise_id),
                        "title": f"Luyện lỗi: {e.topic}",
                        "level": e.level_code,
                        "document_id": e.document_id,
                        "topic": e.topic,
                        "error_type": e.error_type,
                        "target_key": e.document_id or e.topic,
                        "priority": err_rank,
                    }
                )

    graph = load_lesson_graph()
    recs = recommend_lessons(
        LearnerRecommendationState(current_level=user_level, mastery=mastery_map),
        graph,
        seed=seed,
        max_items=6,
    )
    rec_priority = {r.lesson_id: idx for idx, r in enumerate(recs)}
    fallback_exercises = [
        {
            "id": str(e.exercise_id),
            "title": f"Bài luyện: {e.topic}",
            "level": e.level_code,
            "document_id": e.document_id,
            "topic": e.topic,
            "error_type": e.error_type,
            "target_key": e.document_id or e.topic,
            "priority": rec_priority.get(e.document_id or "", 100),
        }
        for e in ex_rows
    ]

    # Đếm các bước thực sự đã làm hôm nay phía máy chủ
    done_refs: set[str] = set()
    for pid in db.scalars(
        select(DictationAttempt.pair_id).where(DictationAttempt.user_id == user.user_id, DictationAttempt.created_at >= start)
    ):
        done_refs.add(f"dictation:{pid}")
    for w in db.scalars(
        select(VocabProgress.word).where(VocabProgress.user_id == user.user_id, VocabProgress.updated_at >= start)
    ):
        done_refs.add(f"vocab:{w}")
        done_refs.add(f"review:v-{w}")
    for eid in db.scalars(
        select(ExerciseAttempt.exercise_id).where(ExerciseAttempt.user_id == user.user_id, ExerciseAttempt.created_at >= start)
    ):
        done_refs.add(f"exercise:{eid}")
        done_refs.add(f"review:{eid}")

    plan = plan_fn.build_daily_plan(
        seed=seed,
        due_reviews=due_reviews,
        dictation_pool=dict_pool,
        new_vocab_pool=vocab_pool,
        error_exercises=error_exercises,
        fallback_exercises=fallback_exercises,
        completed_refs=done_refs,
        min_minutes=settings.daily_plan_min_minutes,
        max_minutes=settings.daily_plan_max_minutes,
        current_level=user_level,
        mastery=mastery_map,
        has_completed_placement=has_placement,
        lesson_graph=graph,
    )
    plan_dict = _pin_today_plan(db, user, lang, plan_date, plan.to_dict(), done_refs, seed=seed)
    learned_today = set(db.scalars(
        select(VocabProgress.word).where(VocabProgress.user_id == user.user_id, VocabProgress.language_code == lang, VocabProgress.created_at >= start)
    ))
    plan_dict["steps"] = [_step_for_display(st, lang) for st in _credit_other_new_words(plan_dict["steps"], learned_today)]
    plan_dict["completed_steps"] = sum(1 for st in plan_dict["steps"] if st["completed"])
    already = db.scalar(
        select(DailyPlanCompletion).where(
            DailyPlanCompletion.user_id == user.user_id,
            DailyPlanCompletion.language_code == lang,
            DailyPlanCompletion.plan_date == plan_date,
        )
    )
    # Tổng hoạt động thật hôm nay (dùng để kiểm tra hoàn thành không cộng điểm giả)
    actual_actions_today = (
        (db.scalar(select(func.count()).select_from(DictationAttempt).where(DictationAttempt.user_id == user.user_id, DictationAttempt.created_at >= start)) or 0)
        + (db.scalar(select(func.count()).select_from(VocabProgress).where(VocabProgress.user_id == user.user_id, VocabProgress.updated_at >= start)) or 0)
        + (db.scalar(select(func.count()).select_from(ExerciseAttempt).where(ExerciseAttempt.user_id == user.user_id, ExerciseAttempt.created_at >= start)) or 0)
        + (db.scalar(select(func.count()).select_from(StoryPackAttempt).where(StoryPackAttempt.user_id == user.user_id, StoryPackAttempt.created_at >= start)) or 0)
    )
    return {
        "plan_date": plan_date,
        "completed_today": already is not None,
        "actual_actions_today": actual_actions_today,
        **plan_dict,
    }


def _credit_other_new_words(steps: list[dict], learned_today: set[str]) -> list[dict]:
    """Học từ mới ở bộ khác cũng tính cho bước "Từ mới": đã đủ hạn mức ngày thì không còn cách nào học đúng từ trong kế hoạch."""
    spare = len(learned_today - {st.get("ref_id") for st in steps if st.get("kind") == "vocab"})
    out = []
    for st in steps:
        if st.get("kind") == "vocab" and not st.get("completed") and spare > 0:
            spare -= 1
            st = {**st, "completed": True}
        out.append(st)
    return out


def _step_for_display(step: dict, lang: str) -> dict:
    """Bước bài tập lưu tên chủ đề gốc ("Luyện lỗi: present simple"); đổi tên lúc trả ra để kế hoạch đã chốt cũng hiện đúng."""
    if str(step.get("ref_id") or "").startswith("v-"):  # kế hoạch chốt trước khi có trang Từ vựng
        return {**step, "target_path": "/vocab"}
    head, sep, topic = str(step.get("title") or "").partition(": ")
    if step.get("kind") != "exercise" or not sep:
        return step
    return {**step, "title": f"{head}{sep}{topic_name(lang, topic)}"}


_READY_TABLES: set[str] = set()


def _table_ready(db: Session, table: str) -> bool:
    """Bảng của migration mới đã có chưa (trang chủ vẫn chạy khi chưa `alembic upgrade head`). Chỉ nhớ kết quả CÓ."""
    if table in _READY_TABLES:
        return True
    from sqlalchemy import inspect as sa_inspect

    try:
        ready = sa_inspect(db.connection()).has_table(table)
    except Exception:  # pragma: no cover - lỗi kết nối thì để luồng chính tự báo
        ready = False
    if ready:
        _READY_TABLES.add(table)
    else:
        logger.warning("Chưa có bảng %s. Chạy: alembic upgrade head", table)
    return ready


def _snapshot_table_ready(db: Session) -> bool:
    """Chưa có bảng `daily_plan_snapshots` (migration a8c3d5e7f901) thì Bài hôm nay tính lại mỗi lần tải."""
    return _table_ready(db, "daily_plan_snapshots")


def _apply_done(steps: list[dict], done_refs: set[str]) -> list[dict]:
    out = []
    for st in steps:
        st = dict(st)
        st["completed"] = bool(st.get("completed")) or f"{st.get('kind')}:{st.get('ref_id')}" in done_refs
        out.append(st)
    return out


def _visible_plan_steps(db: Session, user: User, steps: list[dict]) -> list[dict]:
    """Bỏ khỏi kế hoạch ĐÃ CHỐT các bước chép chính tả / từ mới (kể cả "Ôn từ") mà người học không còn được xem.

    Ví dụ: kế hoạch chốt lúc nội dung chưa duyệt còn hiện, sau đó cờ SHOW_UNREVIEWED_CONTENT(_ADULTS) tắt, câu chép bị
    báo/ẩn, hoặc đổi nhóm tuổi. Bước bài tập giữ nguyên. Chỉ lọc khi trả kết quả — bản chốt trong DB không đổi.
    """
    kinds = {st.get("kind") for st in steps}
    if not kinds & {"dictation", "vocab", "review"}:
        return steps
    show_unreviewed = show_unreviewed_for(user)
    dict_ok: set[str] = set()
    if "dictation" in kinds:
        hidden = _hidden_dictation_ids(db, user)
        dict_ok = {
            p.pair_id for p in load_tatoeba()
            if p.pair_id not in hidden and _is_content_approved(p.review_status, show_unreviewed)
            and dict_fn.is_child_safe_dictation(p.en, p.vi)
        }
    book = VocabBook.for_user(db, user)

    out = []
    for st in steps:
        kind, ref = st.get("kind"), str(st.get("ref_id") or "")
        if kind == "dictation" and ref not in dict_ok:
            continue
        if kind == "vocab" and book.entry(ref) is None:
            continue
        if kind == "review" and ref.startswith("v-") and book.entry(ref[2:]) is None:
            continue
        out.append(st)
    return out


def _pin_today_plan(db: Session, user: User, lang: str, plan_date: str, fresh: dict, done_refs: set[str],
                    seed: int = 0) -> dict:
    """Chốt kế hoạch của ngày: lần tải đầu tiên lưu danh sách bước, các lần sau dùng lại đúng danh sách đó.

    Nhờ vậy bước đã làm (ví dụ thẻ từ đã học, bài đã nộp) không biến mất khỏi kế hoạch, và huy hiệu
    chỉ tính khi làm xong đủ số BƯỚC CỦA KẾ HOẠCH — không phải bất kỳ hoạt động nào.
    Nếu chưa chạy migration thì giữ cách cũ (tính lại mỗi lần), không lỗi 500.
    """
    if not _snapshot_table_ready(db):
        return fresh
    snap = db.scalar(
        select(DailyPlanSnapshot).where(
            DailyPlanSnapshot.user_id == user.user_id,
            DailyPlanSnapshot.language_code == lang,
            DailyPlanSnapshot.plan_date == plan_date,
        )
    )
    if snap is None:
        stored = [{k: v for k, v in st.items() if k != "completed"} for st in fresh["steps"]]
        snap = DailyPlanSnapshot(
            user_id=user.user_id,
            language_code=lang,
            plan_date=plan_date,
            steps=stored,
            estimated_minutes=float(fresh["estimated_minutes"]),
            min_steps_to_complete=int(fresh["min_steps_to_complete"]),
        )
        db.add(snap)
        try:
            db.commit()
            # Tuần 17 (B3): kế hoạch chốt đúng 1 lần/ngày → điểm ghi log DailyPlan không nhân đôi khi tải lại.
            from app.services import selection_log

            selection_log.record_plan_steps(db, user_id=user.user_id, language_code=lang, steps=stored, seed=seed)
        except IntegrityError:
            # Hai yêu cầu cùng lúc: yêu cầu kia đã lưu trước, dùng bản của nó.
            db.rollback()
            snap = db.scalar(
                select(DailyPlanSnapshot).where(
                    DailyPlanSnapshot.user_id == user.user_id,
                    DailyPlanSnapshot.language_code == lang,
                    DailyPlanSnapshot.plan_date == plan_date,
                )
            )
            if snap is None:  # pragma: no cover
                return fresh
    steps = _apply_done(_visible_plan_steps(db, user, list(snap.steps or [])), done_refs)
    # Bước bị bỏ không tính vào số bước tối thiểu: không bao giờ đòi nhiều bước hơn số bước còn lại.
    return {
        "steps": steps,
        "estimated_minutes": float(snap.estimated_minutes),
        "min_steps_to_complete": min(int(snap.min_steps_to_complete), len(steps)),
        "completed_steps": sum(1 for st in steps if st["completed"]),
        "total_steps": len(steps),
    }


def complete_today_plan(db: Session, user: User) -> dict:
    """Ghi hoàn thành Bài hôm nay — CHỈ cho phép khi máy chủ xác nhận đủ số bước tối thiểu."""
    lang = _lang(user)
    plan = get_today_plan(db, user)
    if plan["completed_today"]:
        return {"plan_date": plan["plan_date"], "completed": True, "already_completed": True}

    min_req = max(1, plan["min_steps_to_complete"])
    # Quy tắc huy hiệu: phải làm xong đủ số BƯỚC TRONG KẾ HOẠCH hôm nay (hoạt động ngoài kế hoạch không tính).
    if plan["completed_steps"] < min_req:
        raise AppError(
            409,
            "daily_plan_incomplete",
            f"Bạn cần làm xong ít nhất {min_req} bước trong Bài hôm nay trước khi đánh dấu hoàn thành (hiện xong {plan['completed_steps']}).",
        )

    row = DailyPlanCompletion(
        user_id=user.user_id,
        language_code=lang,
        plan_date=plan["plan_date"],
        steps_completed=plan["completed_steps"],
        steps_total=max(plan["total_steps"], min_req),
    )
    db.add(row)
    db.commit()
    return {"plan_date": plan["plan_date"], "completed": True, "already_completed": False}


# ---------- A4: Gói bài ngắn (StoryPack) ----------


def list_story_packs(level: str | None = None, user: User | None = None) -> list[dict]:
    show_unreviewed = show_unreviewed_for(user)
    packs = pack_fn.load_story_packs()
    out = []
    for p in packs:
        if not _is_content_approved(p.get("review_status", "unreviewed"), show_unreviewed):
            continue
        if level and p.get("level") != level:
            continue
        out.append({
            "id": p["id"],
            "level": p["level"],
            "title": p["title"],
            "word_count": sum(len(s.get("en", "").split()) for s in p.get("sentences", [])),
            "new_words_count": len(p.get("new_words", [])),
            "review_status": p.get("review_status", "unreviewed"),
            "label": "Đã duyệt" if p.get("review_status") == "approved" else "",
        })
    return out


def get_story_pack_public(pack_id: str, user: User | None = None) -> dict:
    """Chi tiết gói bài ngắn (KHÔNG trả đáp án quiz trước khi nộp)."""
    show_unreviewed = show_unreviewed_for(user)
    pack = next(
        (
            p for p in pack_fn.load_story_packs()
            if p["id"] == pack_id and _is_content_approved(p.get("review_status", "unreviewed"), show_unreviewed)
        ),
        None,
    )
    if pack is None:
        raise AppError(404, "pack_not_found", "Không tìm thấy gói bài ngắn này.")
    public_quizzes = [
        {"id": q.get("id", f"q{i}"), "question": q["question"], "options": q["options"]}
        for i, q in enumerate(pack.get("quizzes", []), start=1)
    ]
    return {
        "id": pack["id"],
        "level": pack["level"],
        "title": pack["title"],
        "sentences": pack["sentences"],
        "new_words": pack["new_words"],
        "quizzes": public_quizzes,
        "review_status": pack.get("review_status", "unreviewed"),
        "label": "Đã duyệt" if pack.get("review_status") == "approved" else "",
    }


def submit_story_pack_quiz(db: Session, user: User, pack_id: str, answers: dict[str, str]) -> dict:
    show_unreviewed = show_unreviewed_for(user)
    pack = next(
        (
            p for p in pack_fn.load_story_packs()
            if p["id"] == pack_id and _is_content_approved(p.get("review_status", "unreviewed"), show_unreviewed)
        ),
        None,
    )
    if pack is None:
        raise AppError(404, "pack_not_found", "Không tìm thấy gói bài ngắn này.")
    graded = pack_fn.grade_story_quiz(pack, answers)
    row = StoryPackAttempt(
        user_id=user.user_id,
        language_code=_lang(user),
        pack_id=pack_id,
        score=graded["score"],
        total_questions=graded["total_questions"],
        correct_count=graded["correct_count"],
        answers_json=answers,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"attempt_id": str(row.attempt_id), **graded}
