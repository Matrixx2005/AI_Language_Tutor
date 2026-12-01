"""Tuần 8: xóa tài khoản và toàn bộ dữ liệu học tập của chính người dùng (KNOWN_RISKS R9, PRIVACY_NOTES mục 4).

Xóa trong MỘT transaction, theo thứ tự khóa ngoại (các FK tới users phần lớn là RESTRICT):
feedback → error_events → review_items → topic_mastery → chat_messages → chat_sessions → exercise_attempts →
placement_results → learner_profiles → users.

`llm_usage` là sổ hạn mức/ngân sách và KHÔNG chứa nội dung: giữ lại, chỉ bỏ liên kết (`user_id = NULL`), giống
`scripts/seed_demo.cleanup`. Bảng dùng chung (`exercises`, `questions`) không thuộc về người dùng nên không đụng tới.
"""
from __future__ import annotations

import logging

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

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
