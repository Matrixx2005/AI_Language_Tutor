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
)
from app.retrieval.extended import TatoebaPair, load_ngsl, load_tatoeba

logger = logging.getLogger(__name__)

VOCAB_GLOSSES_PATH = PROJECT_ROOT / "data" / "extended" / "vocab_glosses_vi.json"
APPROX_LEVEL_NOTE = "Ánh xạ xấp xỉ theo tần suất NGSL, không phải CEFR chính thức."


def _lang(user: User) -> str:
    return user.profile.language_code if user.profile else "en"


def _level(user: User) -> str:
    return user.profile.current_level_code if user.profile else "A1"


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
    word_re = re.compile(r"[a-zA-Z]+")
    for pair in load_tatoeba():
        if not dict_fn.is_child_safe_dictation(pair.en, pair.vi):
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


def _build_vocab_card(
    word: str,
    rank: int,
    examples: list[TatoebaPair],
    gloss: dict | None,
    progress: VocabProgress | None = None,
    *,
    show_unreviewed: bool = False,
) -> dict:
    visible_examples = [ex for ex in examples if _is_content_approved(ex.review_status, show_unreviewed)]
    return {
        "word": word,
        "ngsl_rank": rank,
        "level": ngsl_approx_level(rank),
        "level_note": APPROX_LEVEL_NOTE,
        "pos": (gloss or {}).get("pos", ""),
        "meaning_vi": (gloss or {}).get("meaning_vi", ""),
        "common_mistake_vi": (gloss or {}).get("common_mistake_vi", ""),
        "examples": [
            {"id": ex.pair_id, "en": ex.en, "vi": ex.vi, "source": "Tatoeba", "review_status": ex.review_status}
            for ex in visible_examples[:2]
        ],
        "review_status": (gloss or {}).get("review_status", "unreviewed"),
        "box": progress.box if progress else 0,
        "due_at": progress.due_at.isoformat() if (progress and progress.due_at) else None,
        "lapses": progress.lapses if progress else 0,
    }


# ---------- A1: Từ vựng ----------


def _vocab_word_visible(gloss: dict | None, show_unreviewed: bool) -> bool:
    """Thẻ từ chỉ hiện khi nghĩa đã duyệt (hoặc bật SHOW_UNREVIEWED_CONTENT). Dùng chung cho danh sách và bộ đếm."""
    return show_unreviewed or (gloss is not None and _is_content_approved(gloss.get("review_status"), False))


def get_new_vocab_cards(db: Session, user: User, limit: int | None = None) -> list[dict]:
    """Lấy tối đa N thẻ từ mới chưa học cho người dùng (chỉ từ có ≥ 1 câu ví dụ Tatoeba đã lọc)."""
    lang = _lang(user)
    if lang != "en":
        return []
    settings = get_settings()
    profile_cap = getattr(user.profile, "vocab_daily_new_limit", None) or settings.vocab_default_daily_new
    cap = min(limit or profile_cap, profile_cap)

    now = limits_module.utcnow()
    start, _ = local_day_bounds(now, settings.user_timezone)
    learned_today = db.scalar(
        select(func.count()).select_from(VocabProgress).where(
            VocabProgress.user_id == user.user_id,
            VocabProgress.language_code == lang,
            VocabProgress.created_at >= start,
        )
    ) or 0
    remaining = max(0, cap - learned_today)
    if remaining == 0:
        return []

    known = set(
        db.scalars(
            select(VocabProgress.word).where(VocabProgress.user_id == user.user_id, VocabProgress.language_code == lang)
        )
    )
    ngsl = load_ngsl()
    glosses = load_vocab_glosses()
    ex_idx = _vocab_example_index()
    target_level = _level(user)
    show_unreviewed = show_unreviewed_for(user)

    # Ưu tiên từ đã có nghĩa tiếng Việt và cùng mức xấp xỉ
    ordered_words = sorted(ngsl.items(), key=lambda kv: (0 if kv[0] in glosses else 1, 0 if ngsl_approx_level(kv[1]) == target_level else 1, kv[1]))
    cards: list[dict] = []
    for word, rank in ordered_words:
        if word in known:
            continue
        gloss = glosses.get(word)
        if not show_unreviewed and (gloss is None or not _is_content_approved(gloss.get("review_status"), False)):
            continue
        examples = [ex for ex in ex_idx.get(word, []) if _is_content_approved(ex.review_status, show_unreviewed)]
        if not examples:
            continue  # A1 & Tuần 11B: mỗi từ mới CHỈ xuất hiện khi có ≥ 1 câu ví dụ đã lọc (và đã duyệt khi flag=false)
        cards.append(_build_vocab_card(word, rank, examples, gloss, show_unreviewed=show_unreviewed))
        if len(cards) >= remaining:
            break
    return cards


def get_due_vocab_cards(db: Session, user: User, limit: int = 20) -> list[dict]:
    lang = _lang(user)
    settings = get_settings()
    show_unreviewed = show_unreviewed_for(user)
    now = limits_module.utcnow()
    _, tomorrow = local_day_bounds(now, settings.user_timezone)
    rows = list(
        db.scalars(
            select(VocabProgress)
            .where(
                VocabProgress.user_id == user.user_id,
                VocabProgress.language_code == lang,
                VocabProgress.due_at.is_not(None),
                VocabProgress.due_at < tomorrow,
            )
            .order_by(VocabProgress.due_at, VocabProgress.word)
            .limit(limit)
        )
    )
    ngsl = load_ngsl()
    glosses = load_vocab_glosses()
    ex_idx = _vocab_example_index()
    out: list[dict] = []
    for r in rows:
        gloss = glosses.get(r.word)
        if not _vocab_word_visible(gloss, show_unreviewed):
            continue
        out.append(_build_vocab_card(r.word, ngsl.get(r.word, 1500), ex_idx.get(r.word, []), gloss, r, show_unreviewed=show_unreviewed))
    return out


def submit_vocab_review(db: Session, user: User, *, word: str, remembered: bool, submission_key: str | None = None) -> dict:
    """Nộp 'nhớ / chưa nhớ' cho thẻ từ vựng của chính mình; trùng lặp `submission_key` là idempotent."""
    lang = _lang(user)
    norm_word = word.strip().lower()
    ngsl = load_ngsl()
    if norm_word not in ngsl:
        raise AppError(404, "vocab_word_not_found", "Không tìm thấy từ vựng này trong danh mục học.")

    cfg = get_language_config(lang).learning
    intervals = cfg.review_intervals_days if cfg else (1, 2, 4, 8, 16)
    settings = get_settings()
    now = limits_module.utcnow()

    row = db.scalar(
        select(VocabProgress).where(
            VocabProgress.user_id == user.user_id,
            VocabProgress.language_code == lang,
            VocabProgress.word == norm_word,
        )
    )
    if row is not None and submission_key and row.last_submission_key == submission_key:
        # Idempotent: không tăng hộp hai lần nếu mạng gửi lặp cùng submission_key
        return {
            "word": row.word,
            "box": row.box,
            "due_at": row.due_at.isoformat() if row.due_at else None,
            "lapses": row.lapses,
            "last_result": row.last_result,
            "idempotent_replay": True,
        }

    if row is None:
        sched = (
            scheduler.after_review(1, 0, True, now, settings.user_timezone, intervals)
            if remembered
            else scheduler.start_review(now, settings.user_timezone, intervals)
        )
        row = VocabProgress(
            user_id=user.user_id,
            language_code=lang,
            word=norm_word,
            box=sched.box,
            due_at=sched.due_at,
            lapses=sched.lapses,
            last_result=sched.last_result,
            last_submission_key=submission_key,
        )
        db.add(row)
    else:
        sched = scheduler.after_review(row.box, row.lapses, remembered, now, settings.user_timezone, intervals)
        row.box = sched.box
        row.due_at = sched.due_at
        row.lapses = sched.lapses
        row.last_result = sched.last_result
        row.last_submission_key = submission_key

    db.commit()
    db.refresh(row)
    return {
        "word": row.word,
        "box": row.box,
        "due_at": row.due_at.isoformat() if row.due_at else None,
        "lapses": row.lapses,
        "last_result": row.last_result,
        "idempotent_replay": False,
    }


def vocab_summary(db: Session, user: User) -> dict:
    lang = _lang(user)
    settings = get_settings()
    now = limits_module.utcnow()
    rows = list(
        db.scalars(select(VocabProgress).where(VocabProgress.user_id == user.user_id, VocabProgress.language_code == lang))
    )
    glosses = load_vocab_glosses()
    # Chỉ đếm thẻ người học thật sự ôn được (cùng điều kiện với get_due_vocab_cards), tránh "2 thẻ đến hạn" mà danh sách trống.
    due_today = sum(
        1 for r in rows
        if scheduler.is_due_today(r.due_at, now, settings.user_timezone)
        and _vocab_word_visible(glosses.get(r.word), show_unreviewed_for(user))
    )
    mastered = sum(1 for r in rows if r.due_at is None or r.box >= 4)
    profile_cap = getattr(user.profile, "vocab_daily_new_limit", None) or settings.vocab_default_daily_new
    start, _ = local_day_bounds(now, settings.user_timezone)
    # Cùng cách đếm với get_new_vocab_cards: đủ hạn mức thì hôm nay không còn thẻ mới.
    new_today = sum(1 for r in rows if r.created_at is not None and r.created_at >= start)
    return {
        "total_started": len(rows),
        "mastered": mastered,
        "due_today": due_today,
        "daily_new_limit": profile_cap,
        "new_today": new_today,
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
    plan_dict = _pin_today_plan(db, user, lang, plan_date, plan.to_dict(), done_refs)
    plan_dict["steps"] = [_step_for_display(st, lang) for st in plan_dict["steps"]]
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


def _step_for_display(step: dict, lang: str) -> dict:
    """Bước bài tập lưu tên chủ đề gốc ("Luyện lỗi: present simple"); đổi tên lúc trả ra để kế hoạch đã chốt cũng hiện đúng."""
    head, sep, topic = str(step.get("title") or "").partition(": ")
    if step.get("kind") != "exercise" or not sep:
        return step
    return {**step, "title": f"{head}{sep}{topic_name(lang, topic)}"}


_SNAPSHOT_TABLE_READY = False


def _snapshot_table_ready(db: Session) -> bool:
    """Bảng `daily_plan_snapshots` có chưa (migration a8c3d5e7f901). Chỉ nhớ kết quả CÓ."""
    global _SNAPSHOT_TABLE_READY
    if _SNAPSHOT_TABLE_READY:
        return True
    from sqlalchemy import inspect as sa_inspect

    try:
        ready = sa_inspect(db.connection()).has_table("daily_plan_snapshots")
    except Exception:  # pragma: no cover - lỗi kết nối thì để luồng chính tự báo
        ready = False
    if ready:
        _SNAPSHOT_TABLE_READY = True
    else:
        logger.warning("Chưa có bảng daily_plan_snapshots — Bài hôm nay tính lại mỗi lần tải. Chạy: alembic upgrade head")
    return ready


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
    glosses = load_vocab_glosses()
    ex_idx = _vocab_example_index()

    def new_word_ok(word: str) -> bool:
        return _vocab_word_visible(glosses.get(word), show_unreviewed) and any(
            _is_content_approved(ex.review_status, show_unreviewed) for ex in ex_idx.get(word, []))

    out = []
    for st in steps:
        kind, ref = st.get("kind"), str(st.get("ref_id") or "")
        if kind == "dictation" and ref not in dict_ok:
            continue
        if kind == "vocab" and not new_word_ok(ref):
            continue
        if kind == "review" and ref.startswith("v-") and not _vocab_word_visible(glosses.get(ref[2:]), show_unreviewed):
            continue
        out.append(st)
    return out


def _pin_today_plan(db: Session, user: User, lang: str, plan_date: str, fresh: dict, done_refs: set[str]) -> dict:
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
