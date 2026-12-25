"""Cá nhân hóa (Tuần 6A): cập nhật mô hình người học sau chấm, chọn bài v2, ôn tập, dashboard, đề xuất lên cấp.

Mọi truy vấn lọc theo user hiện tại. Hàm tính toán nằm ở app/learning/* (thuần, có test); ở đây chỉ đọc/ghi DB.
"""
from __future__ import annotations

import uuid
from collections import Counter
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import limits as limits_module
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.languages import get_language_config
from app.core.limits import local_day_bounds
from app.learning import dashboard as dash
from app.learning import mastery as mastery_fn
from app.learning import scheduler, selection
from app.learning.display_names import lesson_name
from app.llm.usage import llm_calls_between
from app.models import ErrorEvent, Exercise, ExerciseAttempt, PlacementResult, ReviewItem, TopicMastery, User
from app.retrieval.corpus import load_lessons
from app.services import selection_log


def _lang(user: User) -> str:
    return user.profile.language_code if user.profile else "en"


def _lessons(lang: str) -> dict[str, object]:
    try:
        return {x.document_id: x for x in load_lessons(lang)}
    except Exception:
        return {}


def placement_missed_docs(db: Session, user: User, lang: str) -> set[str]:
    latest = db.scalar(select(PlacementResult).where(PlacementResult.user_id == user.user_id, PlacementResult.language_code == lang,
                                                     PlacementResult.status == "completed").order_by(PlacementResult.completed_at.desc()).limit(1))
    missed = {t.lower() for t in ((latest.answer_summary or {}).get("missed_topics", []) if latest else [])}
    return {d for d, x in _lessons(lang).items() if x.topic.lower() in missed}


# ---------- Sau khi chấm (gọi trong cùng giao dịch ghi kết quả) ----------


def is_first_attempt(db: Session, attempt: ExerciseAttempt) -> bool:
    earlier = db.scalar(select(func.count()).select_from(ExerciseAttempt).where(
        ExerciseAttempt.user_id == attempt.user_id, ExerciseAttempt.exercise_id == attempt.exercise_id,
        ExerciseAttempt.created_at < attempt.created_at)) or 0
    return earlier == 0


def after_grade(db: Session, user: User, attempt: ExerciseAttempt, ex: Exercise, score: float) -> None:
    """Cập nhật thành thạo (CHỈ lần nộp đầu) và lịch ôn (mọi lần nộp) — không commit (người gọi commit)."""
    cfg = get_language_config(ex.language_code).learning
    if cfg is None:
        return
    settings = get_settings()
    now = limits_module.utcnow()
    correct = bool(attempt.is_correct)
    db.flush()
    if is_first_attempt(db, attempt):
        row = db.scalar(select(TopicMastery).where(TopicMastery.user_id == user.user_id, TopicMastery.language_code == ex.language_code,
                                                   TopicMastery.document_id == ex.document_id))
        if row is None:
            row = TopicMastery(user_id=user.user_id, language_code=ex.language_code, document_id=ex.document_id,
                               mastery=mastery_fn.initial_mastery(ex.document_id, placement_missed_docs(db, user, ex.language_code), cfg),
                               attempts=0, correct=0)
            db.add(row)
        current = mastery_fn.decayed(row.mastery, row.last_attempt_at, now, cfg)
        row.mastery = mastery_fn.update(current, score, ex.exercise_type, cfg)
        row.attempts = (row.attempts or 0) + 1
        row.correct = (row.correct or 0) + int(correct)
        row.last_attempt_at = now
        if correct:
            row.last_correct_at = now
    item = db.scalar(select(ReviewItem).where(ReviewItem.user_id == user.user_id, ReviewItem.exercise_id == ex.exercise_id))
    if item is None:
        if not correct:
            s = scheduler.start_review(now, settings.user_timezone, cfg.review_intervals_days)
            db.add(ReviewItem(user_id=user.user_id, language_code=ex.language_code, exercise_id=ex.exercise_id, document_id=ex.document_id,
                              error_type=(attempt.error_types or [ex.error_type])[0], box=s.box, due_at=s.due_at, last_result=s.last_result,
                              lapses=0))
    elif item.due_at is not None:  # đang trong lịch ôn
        s = scheduler.after_review(item.box, item.lapses, correct, now, settings.user_timezone, cfg.review_intervals_days)
        item.box, item.due_at, item.lapses, item.last_result = s.box, s.due_at, s.lapses, s.last_result
    elif not correct:  # đã hoàn tất mà lại sai → ôn lại từ hộp 1
        s = scheduler.after_review(item.box, item.lapses, False, now, settings.user_timezone, cfg.review_intervals_days)
        item.box, item.due_at, item.lapses, item.last_result = s.box, s.due_at, s.lapses, s.last_result


def review_box(db: Session, user: User, exercise_id) -> int | None:
    """Hộp Leitner hiện tại của bài (None = chưa có thẻ hoặc đã hoàn tất) — đọc TRƯỚC khi nộp để báo lên/xuống hộp."""
    item = db.scalar(select(ReviewItem).where(ReviewItem.user_id == user.user_id, ReviewItem.exercise_id == exercise_id))
    return item.box if item is not None and item.due_at is not None else None


def result_extras(db: Session, user: User, attempt: ExerciseAttempt, ex: Exercise, box_before: int | None) -> dict:
    """Thông tin hiển thị sau khi chấm: sao (chỉ lần nộp đầu, làm đúng) và trạng thái thẻ ôn. Chưa chấm → không có gì."""
    if attempt.grading_status != "graded":
        return {"stars_earned": None, "review": None}
    cfg = get_language_config(ex.language_code).learning
    stars = (cfg.stars or {}).get(ex.exercise_type, 0) if cfg and attempt.is_correct and is_first_attempt(db, attempt) else 0
    item = db.scalar(select(ReviewItem).where(ReviewItem.user_id == user.user_id, ReviewItem.exercise_id == ex.exercise_id))
    review = None if item is None else {"box_before": box_before, "box": item.box, "due_at": item.due_at,
                                        "completed": item.due_at is None, "lapses": item.lapses}
    return {"stars_earned": stars, "review": review}


# ---------- Trạng thái người học ----------


def mastery_map(db: Session, user: User, lang: str) -> dict[str, TopicMastery]:
    return {r.document_id: r for r in db.scalars(select(TopicMastery).where(TopicMastery.user_id == user.user_id, TopicMastery.language_code == lang))}


def decayed_mastery(db: Session, user: User, lang: str, now: datetime) -> dict[str, float]:
    cfg = get_language_config(lang).learning
    return {d: mastery_fn.decayed(r.mastery, r.last_attempt_at, now, cfg) for d, r in mastery_map(db, user, lang).items()}


def due_reviews(db: Session, user: User, lang: str) -> list[ReviewItem]:
    settings = get_settings()
    now = limits_module.utcnow()
    _, tomorrow = local_day_bounds(now, settings.user_timezone)
    rows = list(db.scalars(select(ReviewItem).where(ReviewItem.user_id == user.user_id, ReviewItem.language_code == lang,
                                                    ReviewItem.due_at.is_not(None), ReviewItem.due_at < tomorrow)
                           .order_by(ReviewItem.due_at, ReviewItem.review_id)))
    start, _ = local_day_bounds(now, settings.user_timezone)
    reviewed_today = db.scalar(select(func.count()).select_from(ReviewItem).where(
        ReviewItem.user_id == user.user_id, ReviewItem.updated_at >= start, ReviewItem.created_at < start)) or 0
    return rows[: max(0, settings.review_daily_cap - reviewed_today)]


def review_summary(db: Session, user: User) -> dict:
    lang, settings, now = _lang(user), get_settings(), limits_module.utcnow()
    cfg = get_language_config(lang).learning
    intervals = list(cfg.review_intervals_days) if cfg else []
    items = list(db.scalars(select(ReviewItem).where(ReviewItem.user_id == user.user_id, ReviewItem.language_code == lang)))
    today = [i for i in items if scheduler.is_due_today(i.due_at, now, settings.user_timezone)]
    tomorrow = [i for i in items if scheduler.is_due_tomorrow(i.due_at, now, settings.user_timezone)]
    return {"due_today": len(today), "due_tomorrow": len(tomorrow), "active": sum(1 for i in items if i.due_at is not None),
            "completed": sum(1 for i in items if i.due_at is None), "daily_cap": settings.review_daily_cap,
            "due_by_topic": dict(Counter(i.document_id for i in today)),
            # Số thẻ đang ôn ở từng hộp Leitner và khoảng ngày của hộp (đúng cấu hình đang dùng để tính lịch).
            "box_counts": [sum(1 for i in items if i.due_at is not None and i.box == n) for n in range(1, len(intervals) + 1)],
            "box_intervals_days": intervals}


# ---------- Chọn bài v2 ----------


def next_exercise_v2(db: Session, user: User, topic: str | None, exercise_type: str | None,
                     exclude: frozenset[str] = frozenset()) -> tuple[Exercise, str]:
    """`exclude`: mã bài đã làm trong lượt học hiện tại (màn /lesson) — không bao giờ chọn lại các bài này."""
    lang, settings, now = _lang(user), get_settings(), limits_module.utcnow()
    cfg = get_language_config(lang).learning
    q = select(Exercise).where(
        Exercise.language_code == lang, Exercise.validation_status == "validated", Exercise.review_status != "rejected_by_human")
    if not settings.show_unreviewed_exercises:
        q = q.where(Exercise.review_status == "approved")
    from app.services.exercises import is_kids_topic_exercise_allowed

    raw_rows = [
        ex for ex in db.scalars(q)
        if is_kids_topic_exercise_allowed(ex, show_unreviewed_content=settings.show_unreviewed_content)
        and str(ex.exercise_id) not in exclude
    ]
    since_24h = now - timedelta(hours=24)
    recent_24h_sources = {
        str(meta["source_key"])
        for meta in db.scalars(
            select(Exercise.generation_meta)
            .join(ExerciseAttempt, ExerciseAttempt.exercise_id == Exercise.exercise_id)
            .where(ExerciseAttempt.user_id == user.user_id, ExerciseAttempt.created_at >= since_24h)
        )
        if isinstance(meta, dict) and meta.get("source_key")
    }
    # Chống cặp cùng nguồn câu (source_key) trong 24h (Tuần 12C Mục 3). Xen kẽ dạng bài do selection.choose lo;
    # không dùng arrange_diverse_session ở đây vì nó bỏ bớt bài khi chỉ còn một dạng, làm bài cũ bị đưa lại.
    filtered_rows = [
        ex for ex in raw_rows
        if not (isinstance(ex.generation_meta, dict) and ex.generation_meta.get("source_key") in recent_24h_sources)
    ] or raw_rows
    candidates = [selection.Item(str(ex.exercise_id), ex.document_id, ex.exercise_type, ex.level_code) for ex in filtered_rows]
    recent_attempts = db.execute(select(ExerciseAttempt.exercise_id, Exercise.exercise_type, Exercise.document_id).join(Exercise, Exercise.exercise_id == ExerciseAttempt.exercise_id)
                                 .where(ExerciseAttempt.user_id == user.user_id).order_by(ExerciseAttempt.created_at.desc()).limit(10)).all()
    # 10 lượt gần nhất tính cả các lần thử lại nên có khi chỉ là 3-4 bài: cần thêm danh sách bài đã làm để không lặp giữa các lượt học.
    last_done = {str(r[0]): r[1] for r in db.execute(
        select(ExerciseAttempt.exercise_id, func.max(ExerciseAttempt.created_at))
        .where(ExerciseAttempt.user_id == user.user_id).group_by(ExerciseAttempt.exercise_id))}
    week_ago = now - timedelta(days=7)
    recent_errors = set(db.scalars(select(ErrorEvent.document_id).where(ErrorEvent.user_id == user.user_id, ErrorEvent.created_at >= week_ago)))
    start, end = local_day_bounds(now, settings.user_timezone)
    prefer = selection.prefer_rule_graded(settings.exercise_prefer_rule_graded, llm_calls_between(db, start, end), settings.llm_global_per_day)
    masteries = decayed_mastery(db, user, lang, now)
    attempts_count = db.scalar(select(func.count()).select_from(ExerciseAttempt).where(ExerciseAttempt.user_id == user.user_id)) or 0
    seed = int(uuid.UUID(str(user.user_id)).int % 1_000_003) + attempts_count
    picked = selection.choose(
        candidates, due_review_ids=[str(i.exercise_id) for i in due_reviews(db, user, lang)], mastery=masteries,
        recent_error_docs={d for d in recent_errors if d}, attempted_docs=set(masteries),
        current_level=user.profile.current_level_code if user.profile else "", recent_exercise_ids=[str(r[0]) for r in recent_attempts],
        last_type=recent_attempts[0][1] if recent_attempts else None, weak_threshold=cfg.weak_threshold if cfg else 0.3,
        rule_graded_types=cfg.rule_graded_types if cfg else (), prefer_rule=prefer,
        seed=seed, topic=topic, exercise_type=exercise_type,
        recent_docs=[r[2] for r in recent_attempts],
        done_ids=set(last_done), done_24h_ids={i for i, at in last_done.items() if at >= since_24h})
    if picked is None:
        raise AppError(404, "exercise_not_available", "Chưa có bài tập phù hợp với lựa chọn này.")
    item, reason = picked
    exercise = db.get(Exercise, uuid.UUID(item.exercise_id))
    # Tuần 15 (A2): ghi đúng MỘT dòng log cho lần chọn này. Lỗi ghi log không ảnh hưởng kết quả (A4).
    selection_log.record_pick(
        db, user_id=user.user_id, language_code=lang, source="exercises_next", reason_code=reason, exercise_id=exercise.exercise_id,
        document_id=item.document_id, exercise_type=item.exercise_type, level_code=item.level_code,
        mastery_at_pick=masteries.get(item.document_id), candidate_count=len(candidates), seed=seed)
    return exercise, reason


# ---------- Dashboard + lên cấp ----------


def _attempt_rows(db: Session, user: User, lang: str) -> list[dash.AttemptRow]:
    rows = db.execute(select(ExerciseAttempt.exercise_id, Exercise.document_id, Exercise.exercise_type, ExerciseAttempt.is_correct,
                             ExerciseAttempt.created_at, ExerciseAttempt.grading_status)
                      .join(Exercise, Exercise.exercise_id == ExerciseAttempt.exercise_id)
                      .where(ExerciseAttempt.user_id == user.user_id, ExerciseAttempt.language_code == lang)).all()
    return [dash.AttemptRow(str(r[0]), r[1], r[2], r[3], r[4], r[5] == "graded") for r in rows]


def level_suggestion(db: Session, user: User) -> dict | None:
    lang, now = _lang(user), limits_module.utcnow()
    config = get_language_config(lang)
    lessons = _lessons(lang)
    states = [mastery_fn.TopicState(d, getattr(lessons.get(d), "level", ""), m, mastery_map(db, user, lang)[d].attempts)
              for d, m in decayed_mastery(db, user, lang, now).items()]
    return mastery_fn.level_up_suggestion(states, user.profile.current_level_code, config.level_codes, config.learning)


def apply_level_up(db: Session, user: User) -> str:
    suggestion = level_suggestion(db, user)
    if suggestion is None:
        raise AppError(409, "level_up_not_eligible", "Chưa đủ điều kiện để lên trình độ tiếp theo.")
    user.profile.current_level_code = suggestion["to_level"]
    db.commit()
    return suggestion["to_level"]


def _mastery_item(lang: str, document_id: str, value: float, row: TopicMastery | None, lessons: dict, cfg) -> dict:
    """Tuần 15 (C3): thêm số lần làm và độ chắc chắn. Ít lần làm → giao diện hiện "Đang làm quen" thay cho phần trăm."""
    attempts = int(row.attempts or 0) if row is not None else 0
    k = cfg.confidence_k if cfg is not None else 3.0
    min_attempts = cfg.level_up_min_topic_attempts if cfg is not None else 3
    return {"document_id": document_id, "title": lesson_name(lang, document_id), "level": getattr(lessons.get(document_id), "level", ""),
            "mastery": round(value, 4), "attempts": attempts, "mastery_confidence": round(mastery_fn.confidence(attempts, k), 4),
            "getting_familiar": attempts < min_attempts}


def dashboard(db: Session, user: User) -> dict:
    lang, settings, now = _lang(user), get_settings(), limits_module.utcnow()
    config = get_language_config(lang)
    tz = settings.user_timezone
    rows = _attempt_rows(db, user, lang)
    days = {dash.local_day(r.created_at, tz) for r in rows}
    today = dash.local_day(now, tz)
    done_today = sum(1 for r in rows if dash.local_day(r.created_at, tz) == today)
    names = {t.id: t.name_vi for t in config.error_taxonomy}
    since = now - timedelta(days=30)
    errors = Counter(db.scalars(select(ErrorEvent.error_type).where(ErrorEvent.user_id == user.user_id, ErrorEvent.created_at >= since)))
    lessons = _lessons(lang)
    masteries = decayed_mastery(db, user, lang, now)
    rows_by_doc = mastery_map(db, user, lang)
    recent = db.execute(select(ExerciseAttempt, Exercise).join(Exercise, Exercise.exercise_id == ExerciseAttempt.exercise_id)
                        .where(ExerciseAttempt.user_id == user.user_id).order_by(ExerciseAttempt.created_at.desc()).limit(10)).all()
    goal = user.profile.daily_goal if user.profile else 10
    return {
        "streak_days": dash.streak(days, today),
        "daily_goal": goal, "done_today": done_today, "goal_progress": round(min(1.0, done_today / goal), 4) if goal else None,
        "activity_14d": dash.activity(rows, now, tz, 14),
        "accuracy_by_topic": dash.accuracy_by(rows, "document_id"),
        "accuracy_by_type": dash.accuracy_by(rows, "exercise_type"),
        "first_attempts": len(dash.first_attempts(rows)), "total_attempts": len(rows),
        "stars": dash.stars(rows, config.learning.stars if config.learning else {}),
        "mastery": [_mastery_item(lang, d, m, rows_by_doc.get(d), lessons, config.learning) for d, m in sorted(masteries.items())],
        "top_errors": [{"error_type": t, "name_vi": names.get(t, t), "count": c} for t, c in errors.most_common(5)],
        "review": review_summary(db, user),
        "level_suggestion": level_suggestion(db, user),
        "recent_attempts": [{"attempt_id": a.attempt_id, "exercise_type": e.exercise_type, "document_id": e.document_id,
                             "grading_status": a.grading_status, "is_correct": a.is_correct if a.grading_status == "graded" else None,
                             "created_at": a.created_at} for a, e in recent],
    }


# ---------- Tuần 9 (A5): lưu lỗi chủ động từ phân tích chat ----------


def save_error_from_chat_analysis(
    db: Session,
    user: User,
    *,
    error_type: str,
    document_id: str | None = None,
    language_code: str | None = None,
    source: str = "chat_analysis",
    commit: bool = True,
) -> ErrorEvent:
    """Người học CHỦ ĐỘNG bấm 'Lưu lỗi vào sổ lỗi' sau khi xem phân tích.

    - Chỉ chấp nhận error_type có trong taxonomy của ngôn ngữ (lạ → 422).
    - Ghi ErrorEvent với source='chat_analysis'.
    - Nếu có document_id hợp lệ, cập nhật nhẹ TopicMastery bằng trọng số thấp hơn bài tập.
    """
    lang = language_code or _lang(user)
    config = get_language_config(lang)
    if error_type not in config.error_type_ids:
        raise AppError(422, "invalid_error_type", f"Mã lỗi không thuộc danh mục hợp lệ: {error_type!r}")
    if document_id is not None and document_id not in _lessons(lang):
        raise AppError(422, "invalid_document_id", f"Mã bài học không tồn tại trong chương trình của ngôn ngữ {lang!r}.")

    event = ErrorEvent(
        user_id=user.user_id,
        language_code=lang,
        error_type=error_type,
        source=source,  # Tuần 13: 'teacher' khi đến từ giáo viên ảo (mặc định giữ 'chat_analysis')
        document_id=document_id,
    )
    db.add(event)

    if document_id and config.learning is not None:
        settings = get_settings()
        now = limits_module.utcnow()
        row = db.scalar(
            select(TopicMastery).where(
                TopicMastery.user_id == user.user_id,
                TopicMastery.language_code == lang,
                TopicMastery.document_id == document_id,
            )
        )
        if row is None:
            row = TopicMastery(
                user_id=user.user_id,
                language_code=lang,
                document_id=document_id,
                mastery=mastery_fn.initial_mastery(document_id, placement_missed_docs(db, user, lang), config.learning),
                attempts=0,
                correct=0,
            )
            db.add(row)
        current = mastery_fn.decayed(row.mastery, row.last_attempt_at, now, config.learning)
        row.mastery = mastery_fn.update_from_chat_analysis(current, settings.chat_analysis_error_weight, config.learning)

    if commit:
        db.commit()
        db.refresh(event)
    return event


# ---------- C5: ngữ cảnh người học cho gia sư ----------

LEARNER_CONTEXT_MAX_CHARS = 400


def learner_context_text(db: Session, user: User, lang: str) -> str:
    """Khối ngắn: trình độ, ≤ 3 chủ đề yếu, ≤ 3 loại lỗi gần đây (chỉ TÊN, không có câu trả lời gốc). Chỉ dữ liệu của chính `user`."""
    from app.core.prompts import render_prompt

    config = get_language_config(lang)
    now = limits_module.utcnow()
    lessons = _lessons(lang)
    threshold = config.learning.weak_threshold + 0.2 if config.learning else 0.5  # "chưa vững" cho gia sư
    weak = sorted(((m, d) for d, m in decayed_mastery(db, user, lang, now).items() if m < threshold))[:3]
    names = {t.id: t.name_vi for t in config.error_taxonomy}
    week_ago = now - timedelta(days=7)
    errors = Counter(db.scalars(select(ErrorEvent.error_type).where(ErrorEvent.user_id == user.user_id, ErrorEvent.created_at >= week_ago)))
    text = render_prompt(lang, "learner_context", level_code=user.profile.current_level_code if user.profile else "",
                         weak_topics=", ".join(getattr(lessons.get(d), "title", d) for _, d in weak) or "none yet",
                         recent_errors=", ".join(names.get(t, t) for t, _ in errors.most_common(3)) or "none yet")
    return text[:LEARNER_CONTEXT_MAX_CHARS]


# ---------- Tuần 13 (A1/A2 — sau đăng ký): thẻ ngữ cảnh người học ----------

CONTEXT_CARD_MAX_CHARS = 600


def context_card_for(db: Session, user: User, lang: str, now: datetime | None = None, session_hint=None):
    """Đọc dữ liệu của CHÍNH `user` rồi gọi hàm thuần build_context_card. Chỉ đọc mã lỗi + thời điểm, không đọc câu trả lời."""
    from app.learning.context_card import ErrorInput, MasteryInput, build_context_card
    from app.models.week10 import VocabProgress

    config = get_language_config(lang)
    now = now or limits_module.utcnow()
    lessons = _lessons(lang)
    rows = [MasteryInput(d, m, str(getattr(lessons.get(d), "title", "") or ""))
            for d, m in sorted(decayed_mastery(db, user, lang, now).items())]
    since = now - timedelta(days=14)
    events = [ErrorInput(t, c) for t, c in db.execute(
        select(ErrorEvent.error_type, ErrorEvent.created_at)
        .where(ErrorEvent.user_id == user.user_id, ErrorEvent.language_code == lang, ErrorEvent.created_at >= since))]
    reviewing = db.scalar(select(func.count()).select_from(VocabProgress).where(
        VocabProgress.user_id == user.user_id, VocabProgress.language_code == lang, VocabProgress.due_at.is_not(None))) or 0
    return build_context_card(user.profile, rows, events, int(reviewing), session_hint, now,
                              valid_error_codes=config.error_type_ids)
