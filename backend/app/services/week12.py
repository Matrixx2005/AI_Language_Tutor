"""Tuần 12 (sau đăng ký): Dịch vụ gợi ý bài học, thẻ học nhanh tất định, bộ luyện tập và gia sư nâng cao."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core import limits as limits_module
from app.learning import recommendations as rec_fn
from app.models import Exercise, ExerciseAttempt, ReviewItem, TopicMastery, User
from app.retrieval.corpus import load_lessons


def _lang(user: User) -> str:
    return user.profile.language_code if user.profile else "en"


def _level(user: User) -> str:
    return user.profile.current_level_code if user.profile else "A1"


def get_lesson_recommendations(db: Session, user: User) -> dict:
    """GET /learn/recommendations (0 LLM): dùng chung nguồn mastery + due_reviews với Bài hôm nay."""
    lang = _lang(user)
    level = _level(user)
    graph = rec_fn.load_lesson_graph()
    now = limits_module.utcnow()
    settings = get_settings()
    plan_date = now.astimezone(limits_module.ZoneInfo(settings.user_timezone)).date().isoformat()
    seed = int(uuid.UUID(str(user.user_id)).int % 1_000_003) + int(plan_date.replace("-", ""))

    mastery_rows = list(
        db.scalars(
            select(TopicMastery).where(TopicMastery.user_id == user.user_id, TopicMastery.language_code == lang)
        )
    )
    mastery = {r.document_id: float(r.mastery) for r in mastery_rows}

    _, tomorrow = limits_module.local_day_bounds(now, settings.user_timezone)
    due_rows = list(
        db.scalars(
            select(ReviewItem.document_id)
            .where(
                ReviewItem.user_id == user.user_id,
                ReviewItem.language_code == lang,
                ReviewItem.due_at.is_not(None),
                ReviewItem.due_at < tomorrow,
            )
            .order_by(ReviewItem.due_at)
            .limit(10)
        )
    )
    due_lessons = tuple(dict.fromkeys(due_rows))

    recent_ex_ids = list(
        db.scalars(
            select(ExerciseAttempt.exercise_id)
            .where(ExerciseAttempt.user_id == user.user_id)
            .order_by(ExerciseAttempt.created_at.desc())
            .limit(3)
        )
    )
    recent_lessons: list[str] = []
    if recent_ex_ids:
        recent_lessons = list(
            db.scalars(select(Exercise.document_id).where(Exercise.exercise_id.in_(recent_ex_ids)))
        )

    state = rec_fn.LearnerRecommendationState(
        current_level=level,
        mastery=mastery,
        due_review_lessons=due_lessons,
        recent_lesson_ids=tuple(dict.fromkeys(recent_lessons)),
        challenges_today=0,
    )
    recs = rec_fn.recommend_lessons(state, graph, seed=seed, max_items=3)
    statuses = rec_fn.lesson_status_map(graph, mastery, level)

    titles = {l.document_id: l.title for l in load_lessons(lang)}
    path = [
        {
            "lesson_id": n.lesson_id,
            "title": titles.get(n.lesson_id, n.lesson_id),
            "level": n.level,
            "order": n.order,
            "status": statuses[n.lesson_id],
            "mastery": round(mastery.get(n.lesson_id, 0.0), 4),
            "estimated_minutes": n.estimated_minutes,
        }
        for n in graph
    ]
    return {
        "level": level,
        "recommendations": [
            {**r.to_dict(), "title": titles.get(r.lesson_id, r.lesson_id)}
            for r in recs
        ],
        "path": path,
    }
