"""Tuần 8: xóa tài khoản và toàn bộ dữ liệu học tập của chính người dùng (KNOWN_RISKS R9, PRIVACY_NOTES mục 4).

Xóa trong MỘT transaction, theo thứ tự khóa ngoại (các FK tới users phần lớn là RESTRICT):
feedback → error_events → review_items → topic_mastery → chat_messages → chat_sessions → exercise_attempts →
placement_results → learner_profiles → users.

`llm_usage` là sổ hạn mức/ngân sách và KHÔNG chứa nội dung: giữ lại, chỉ bỏ liên kết (`user_id = NULL`), giống
`scripts/seed_demo.cleanup`. Bảng dùng chung (`exercises`, `questions`) không thuộc về người dùng nên không đụng tới.
"""
from __future__ import annotations

import logging

from datetime import datetime, timezone

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    ChatMessageRow,
    ChatSession,
    ErrorEvent,
    ExerciseAttempt,
    Feedback,
    LearnerProfile,
    LlmUsage,
    PlacementResult,
    ReviewItem,
    TopicMastery,
    User,
)

logger = logging.getLogger("app.account")


def delete_account(session: Session, user: User) -> dict[str, int]:
    """Xóa người dùng và mọi dữ liệu của họ. Trả số dòng đã xóa theo bảng (chỉ để test/log, không trả cho client)."""
    uid = user.user_id
    counts: dict[str, int] = {}

    def _delete(name: str, statement) -> None:
        counts[name] = session.execute(statement).rowcount or 0

    _delete("feedback", delete(Feedback).where(Feedback.user_id == uid))
    _delete("error_events", delete(ErrorEvent).where(ErrorEvent.user_id == uid))
    _delete("review_items", delete(ReviewItem).where(ReviewItem.user_id == uid))
    _delete("topic_mastery", delete(TopicMastery).where(TopicMastery.user_id == uid))
    own_sessions = select(ChatSession.session_id).where(ChatSession.user_id == uid)
    _delete("chat_messages", delete(ChatMessageRow).where(ChatMessageRow.session_id.in_(own_sessions)))
    _delete("chat_sessions", delete(ChatSession).where(ChatSession.user_id == uid))
    _delete("exercise_attempts", delete(ExerciseAttempt).where(ExerciseAttempt.user_id == uid))
    _delete("placement_results", delete(PlacementResult).where(PlacementResult.user_id == uid))
    counts["llm_usage_unlinked"] = session.execute(
        update(LlmUsage).where(LlmUsage.user_id == uid).values(user_id=None)
    ).rowcount or 0
    _delete("learner_profiles", delete(LearnerProfile).where(LearnerProfile.user_id == uid))
    session.expunge(user)  # tránh ORM tự flush lại đối tượng đã bị xóa bằng câu lệnh SQL
    _delete("users", delete(User).where(User.user_id == uid))
    session.commit()
    # Chỉ ghi user_id rút gọn và số dòng; không ghi email hay nội dung.
    logger.info("account_deleted user=%s rows=%s", str(uid)[:8], sum(v for k, v in counts.items() if k != "llm_usage_unlinked"))
    return counts


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt is not None else None


def export_account_data(session: Session, user: User) -> dict:
    """Tuần 8 (A5): xuất toàn bộ dữ liệu học tập của CHÍNH người dùng (không bao giờ gồm password_hash hay dữ liệu người khác)."""
    uid = user.user_id
    settings = get_settings()
    profile = session.get(LearnerProfile, uid)
    sessions = list(session.scalars(select(ChatSession).where(ChatSession.user_id == uid).order_by(ChatSession.created_at.asc())))
    chats = []
    for cs in sessions:
        msgs = list(session.scalars(
            select(ChatMessageRow).where(ChatMessageRow.session_id == cs.session_id).order_by(ChatMessageRow.created_at.asc())
        ))
        chats.append({
            "session_id": str(cs.session_id),
            "title": cs.title,
            "language_code": cs.language_code,
            "created_at": _iso(cs.created_at),
            "messages": [{"role": m.role, "content": m.content, "status": m.status, "created_at": _iso(m.created_at)} for m in msgs],
        })
    attempts = list(session.scalars(select(ExerciseAttempt).where(ExerciseAttempt.user_id == uid).order_by(ExerciseAttempt.created_at.asc())))
    errors = list(session.scalars(select(ErrorEvent).where(ErrorEvent.user_id == uid).order_by(ErrorEvent.created_at.asc())))
    masteries = list(session.scalars(select(TopicMastery).where(TopicMastery.user_id == uid)))
    reviews = list(session.scalars(select(ReviewItem).where(ReviewItem.user_id == uid)))
    placements = list(session.scalars(select(PlacementResult).where(PlacementResult.user_id == uid).order_by(PlacementResult.started_at.asc())))
    feedbacks = list(session.scalars(select(Feedback).where(Feedback.user_id == uid).order_by(Feedback.created_at.asc())))

    return {
        "format": "ai-language-tutor-export-v1",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "retention_policy_days": settings.data_retention_days,
        "account": {
            "user_id": str(uid),
            "email": user.email,
            "display_name": user.display_name,
            "created_at": _iso(user.created_at),
            "language_code": profile.language_code if profile else None,
            "current_level_code": profile.current_level_code if profile else None,
            "learning_goal": profile.learning_goal if profile else None,
            "daily_goal": profile.daily_goal if profile else None,
        },
        "chats": chats,
        "exercise_attempts": [
            {"attempt_id": str(a.attempt_id), "exercise_id": str(a.exercise_id), "answer": a.answer,
             "is_correct": a.is_correct, "score": a.score, "grading_status": a.grading_status, "created_at": _iso(a.created_at)}
            for a in attempts
        ],
        "error_events": [
            {
                "error_type": e.error_type,
                "source": getattr(e, "source", "exercise"),
                "document_id": e.document_id,
                "created_at": _iso(e.created_at),
            }
            for e in errors
        ],
        "topic_mastery": [
            {"topic": m.topic, "mastery_score": m.mastery_score, "attempts_count": m.attempts_count} for m in masteries
        ],
        "review_items": [
            {"exercise_id": str(r.exercise_id), "box": r.box, "due_at": _iso(r.due_at), "status": r.status} for r in reviews
        ],
        "placement_results": [
            {"result_id": str(p.result_id), "status": p.status, "level_code": p.level_code,
             "score": float(p.score) if p.score is not None else None, "started_at": _iso(p.started_at)}
            for p in placements
        ],
        "feedback": [
            {"target_type": f.target_type, "rating": f.rating, "comment": f.comment, "created_at": _iso(f.created_at)} for f in feedbacks
        ],
    }
