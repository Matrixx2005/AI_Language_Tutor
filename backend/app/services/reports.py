"""Tuần 13 – Lượt 2 (C1, C2, C3 — sau đăng ký, sản phẩm, KHÔNG thuộc thí nghiệm):
Dịch vụ đọc DB cho Báo cáo điểm cần luyện, Thư bạn đồng hành hằng tuần và Bài học nhỏ từ lỗi.

- Mọi truy vấn chỉ đọc dữ liệu của CHÍNH `user.user_id` (không nhận user_id từ URL/query).
- KHÔNG gọi LLM, KHÔNG ghi DB.
"""
from __future__ import annotations

from datetime import timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import limits as limits_module
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.languages import get_language_config
from app.learning import dashboard as dash_fn
from app.learning import recommendations as rec_fn
from app.learning.weakness_report import (
    ErrorEventInput,
    MasteryRowInput,
    WINDOW_DAYS,
    build_error_minilesson,
    build_weakness_report,
)
from app.learning.weekly_letter import build_weekly_letter
from app.models import (
    DictationAttempt,
    ErrorEvent,
    ExerciseAttempt,
    StoryPackAttempt,
    User,
    VocabProgress,
)
from app.retrieval.corpus import load_lessons
from app.services import learning as learning_svc


def ensure_weakness_report_enabled(settings=None) -> None:
    s = settings or get_settings()
    if not s.weakness_report_enabled:
        raise AppError(404, "weakness_report_disabled", "Tính năng báo cáo điểm cần luyện chưa mở.")


def ensure_weekly_letter_enabled(settings=None) -> None:
    s = settings or get_settings()
    if not s.weekly_letter_enabled:
        raise AppError(404, "weekly_letter_disabled", "Tính năng thư tuần chưa mở.")


def _lang(user: User) -> str:
    return user.profile.language_code if user.profile else "en"


def _age(user: User) -> str:
    age = getattr(user.profile, "age_group", None) if user.profile else None
    return age if age in ("child", "teen", "adult") else "adult"


def _build_report_from_db(db: Session, user: User, now):
    lang = _lang(user)
    config = get_language_config(lang)
    titles = {l.document_id: l.title for l in load_lessons(lang)}
    decayed = learning_svc.decayed_mastery(db, user, lang, now)
    m_rows = [
        MasteryRowInput(document_id=doc_id, mastery=val, title=titles.get(doc_id, doc_id))
        for doc_id, val in sorted(decayed.items())
    ]
    since_28d = now - timedelta(days=WINDOW_DAYS * 2 + 1)
    ev_rows = [
        ErrorEventInput(error_type=et, created_at=ts, document_id=doc_id)
        for et, ts, doc_id in db.execute(
            select(ErrorEvent.error_type, ErrorEvent.created_at, ErrorEvent.document_id).where(
                ErrorEvent.user_id == user.user_id,
                ErrorEvent.language_code == lang,
                ErrorEvent.created_at >= since_28d,
            )
        ).all()
    ]
    return build_weakness_report(
        user.profile,
        m_rows,
        ev_rows,
        now,
        taxonomy=config.error_taxonomy,
        lesson_titles=titles,
    )


def get_weakness_report(db: Session, user: User) -> dict:
    settings = get_settings()
    ensure_weakness_report_enabled(settings)
    now = limits_module.utcnow()
    report = _build_report_from_db(db, user, now)
    return report.to_dict()


def get_weekly_letter(db: Session, user: User) -> dict:
    settings = get_settings()
    ensure_weekly_letter_enabled(settings)
    lang = _lang(user)
    tz = settings.user_timezone
    now = limits_module.utcnow()

    today = now.astimezone(ZoneInfo(tz)).date()
    window_days = {today - timedelta(days=i) for i in range(7)}
    since_utc = now - timedelta(days=8)

    ex_ts = list(
        db.scalars(
            select(ExerciseAttempt.created_at).where(
                ExerciseAttempt.user_id == user.user_id,
                ExerciseAttempt.language_code == lang,
                ExerciseAttempt.attempt_index == 1,
                ExerciseAttempt.created_at >= since_utc,
            )
        )
    )
    dict_ts = list(
        db.scalars(
            select(DictationAttempt.created_at).where(
                DictationAttempt.user_id == user.user_id,
                DictationAttempt.language_code == lang,
                DictationAttempt.created_at >= since_utc,
            )
        )
    )
    pack_ts = list(
        db.scalars(
            select(StoryPackAttempt.created_at).where(
                StoryPackAttempt.user_id == user.user_id,
                StoryPackAttempt.language_code == lang,
                StoryPackAttempt.created_at >= since_utc,
            )
        )
    )
    vocab_ts = list(
        db.scalars(
            select(VocabProgress.updated_at).where(
                VocabProgress.user_id == user.user_id,
                VocabProgress.language_code == lang,
                VocabProgress.updated_at >= since_utc,
            )
        )
    )

    attempt_timestamps = [
        ts for ts in (*ex_ts, *dict_ts, *pack_ts) if dash_fn.local_day(ts, tz) in window_days
    ]
    active_day_set = {
        dash_fn.local_day(ts, tz)
        for ts in (*ex_ts, *dict_ts, *pack_ts, *vocab_ts)
        if dash_fn.local_day(ts, tz) in window_days
    }

    report = _build_report_from_db(db, user, now)
    top_weakness = report.weaknesses[0] if report.weaknesses else None

    # Bài gợi ý tiếp theo (cho child hoặc khi chưa có điểm cần luyện)
    rec_id: str | None = None
    rec_title: str | None = None
    try:
        graph = rec_fn.load_lesson_graph()
        decayed = learning_svc.decayed_mastery(db, user, lang, now)
        state = rec_fn.LearnerRecommendationState(
            current_level=user.profile.current_level_code if user.profile else "A1",
            mastery=decayed,
        )
        recs = rec_fn.recommend_lessons(state, graph, seed=0, max_items=1)
        if recs:
            rec_id = recs[0].lesson_id
            titles = {l.document_id: l.title for l in load_lessons(lang)}
            rec_title = titles.get(rec_id, rec_id)
    except Exception:
        rec_id = None

    letter = build_weekly_letter(
        user_id=user.user_id,
        profile=user.profile,
        active_days_7d=len(active_day_set),
        total_exercises_7d=len(attempt_timestamps),
        trend_14d=report.trend_14d,
        top_weakness=top_weakness,
        recommended_lesson_id=rec_id,
        recommended_lesson_title=rec_title,
        now=now,
        timezone=tz,
    )
    return letter.to_dict()


def get_minilesson(user: User, error_code: str) -> dict:
    settings = get_settings()
    ensure_weakness_report_enabled(settings)
    lang = _lang(user)
    age = _age(user)
    lesson = build_error_minilesson(error_code, lang=lang, age_group=age)
    if lesson is None:
        raise AppError(404, "error_minilesson_not_found", "Không tìm thấy bài học nhỏ cho mục này.")
    return lesson
