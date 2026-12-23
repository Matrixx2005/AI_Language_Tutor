"""Tuần 8: xóa tài khoản và toàn bộ dữ liệu học tập của chính người dùng (KNOWN_RISKS R9, PRIVACY_NOTES mục 4).

Xóa trong MỘT transaction, theo thứ tự khóa ngoại (các FK tới users phần lớn là RESTRICT):
feedback → error_events → review_items → topic_mastery → chat_messages → chat_sessions → teacher_turns →
teacher_sessions (Tuần 13) → selection_events (Tuần 15) → exercise_attempts → exam_attempts →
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
    AiLabel,
    ChatMessageRow,
    ChatSession,
    DailyPlanCompletion,
    DailyPlanSnapshot,
    DictationAttempt,
    DictationFlag,
    ErrorEvent,
    ExamAttempt,
    ExamPaper,
    ExerciseAttempt,
    Feedback,
    LearnerProfile,
    LlmUsage,
    PlacementResult,
    ReviewItem,
    SelectionEvent,
    StoryPackAttempt,
    TeacherSession,
    TeacherTurn,
    TopicMastery,
    User,
    VocabProgress,
    VocabQuiz,
    VocabUserWord,
)

logger = logging.getLogger("app.account")


def delete_account(session: Session, user: User) -> dict[str, int]:
    """Xóa người dùng và mọi dữ liệu của họ. Trả số dòng đã xóa theo bảng (chỉ để test/log, không trả cho client)."""
    uid = user.user_id
    counts: dict[str, int] = {}

    def _delete(name: str, statement) -> None:
        counts[name] = session.execute(statement).rowcount or 0

    _delete("feedback", delete(Feedback).where(Feedback.user_id == uid))
    _delete("daily_plan_completions", delete(DailyPlanCompletion).where(DailyPlanCompletion.user_id == uid))
    from app.services.week10 import _snapshot_table_ready, _table_ready

    for name, model in (("vocab_quizzes", VocabQuiz), ("vocab_user_words", VocabUserWord)):
        if _table_ready(session, name):
            _delete(name, delete(model).where(model.user_id == uid))
    if _snapshot_table_ready(session):
        _delete("daily_plan_snapshots", delete(DailyPlanSnapshot).where(DailyPlanSnapshot.user_id == uid))
    _delete("story_pack_attempts", delete(StoryPackAttempt).where(StoryPackAttempt.user_id == uid))
    _delete("dictation_flags", delete(DictationFlag).where(DictationFlag.user_id == uid))
    _delete("dictation_attempts", delete(DictationAttempt).where(DictationAttempt.user_id == uid))
    _delete("vocab_progress", delete(VocabProgress).where(VocabProgress.user_id == uid))
    _delete("error_events", delete(ErrorEvent).where(ErrorEvent.user_id == uid))
    _delete("review_items", delete(ReviewItem).where(ReviewItem.user_id == uid))
    _delete("topic_mastery", delete(TopicMastery).where(TopicMastery.user_id == uid))
    own_sessions = select(ChatSession.session_id).where(ChatSession.user_id == uid)
    _delete("chat_messages", delete(ChatMessageRow).where(ChatMessageRow.session_id.in_(own_sessions)))
    _delete("chat_sessions", delete(ChatSession).where(ChatSession.user_id == uid))
    own_teacher = select(TeacherSession.session_id).where(TeacherSession.user_id == uid)
    _delete("teacher_turns", delete(TeacherTurn).where(TeacherTurn.session_id.in_(own_teacher)))
    _delete("teacher_sessions", delete(TeacherSession).where(TeacherSession.user_id == uid))
    if _table_ready(session, "ai_labels"):  # nhãn AI gắn với bài làm của người này (bảng mới, DB cũ có thể chưa migrate)
        own_attempts = select(ExerciseAttempt.attempt_id).where(ExerciseAttempt.user_id == uid)
        _delete("ai_labels", delete(AiLabel).where(AiLabel.target_kind == "attempt", AiLabel.target_id.in_(own_attempts)))
    if _table_ready(session, "selection_events"):  # Tuần 15 (A5): log chọn bài trỏ tới bài làm → xóa TRƯỚC exercise_attempts
        _delete("selection_events", delete(SelectionEvent).where(SelectionEvent.user_id == uid))
    _delete("exercise_attempts", delete(ExerciseAttempt).where(ExerciseAttempt.user_id == uid))
    _delete("exam_attempts", delete(ExamAttempt).where(ExamAttempt.user_id == uid))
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
            "messages": [{"role": m.role, "content": m.content, "status": m.status, "created_at": _iso(m.created_at),
                          # Tuần 16: nhánh pilot Gia sư và kết quả hỏi Jev là dữ liệu của chính người này → có trong bản xuất
                          **({"pilot_arm": m.pilot_arm} if m.pilot_arm else {}),
                          **({"jev_outcome": m.jev_outcome} if m.jev_outcome else {})} for m in msgs],
        })
    attempts = list(session.scalars(select(ExerciseAttempt).where(ExerciseAttempt.user_id == uid).order_by(ExerciseAttempt.created_at.asc())))
    errors = list(session.scalars(select(ErrorEvent).where(ErrorEvent.user_id == uid).order_by(ErrorEvent.created_at.asc())))
    masteries = list(session.scalars(select(TopicMastery).where(TopicMastery.user_id == uid)))
    reviews = list(session.scalars(select(ReviewItem).where(ReviewItem.user_id == uid)))
    placements = list(session.scalars(select(PlacementResult).where(PlacementResult.user_id == uid).order_by(PlacementResult.started_at.asc())))
    exam_rows = session.execute(
        select(ExamAttempt, ExamPaper).join(ExamPaper, ExamPaper.paper_id == ExamAttempt.paper_id)
        .where(ExamAttempt.user_id == uid).order_by(ExamAttempt.started_at.asc())).all()
    feedbacks = list(session.scalars(select(Feedback).where(Feedback.user_id == uid).order_by(Feedback.created_at.asc())))
    vocab_rows = list(session.scalars(select(VocabProgress).where(VocabProgress.user_id == uid).order_by(VocabProgress.created_at.asc())))
    dictation_rows = list(session.scalars(select(DictationAttempt).where(DictationAttempt.user_id == uid).order_by(DictationAttempt.created_at.asc())))
    dictation_flag_rows = list(session.scalars(select(DictationFlag).where(DictationFlag.user_id == uid).order_by(DictationFlag.created_at.asc())))
    pack_rows = list(session.scalars(select(StoryPackAttempt).where(StoryPackAttempt.user_id == uid).order_by(StoryPackAttempt.created_at.asc())))
    teacher_rows = list(session.scalars(select(TeacherSession).where(TeacherSession.user_id == uid).order_by(TeacherSession.created_at.asc())))
    teacher_sessions = []
    for ts in teacher_rows:
        turns = list(session.scalars(select(TeacherTurn).where(TeacherTurn.session_id == ts.session_id).order_by(TeacherTurn.turn_index.asc(), TeacherTurn.created_at.asc())))
        teacher_sessions.append({
            "session_id": str(ts.session_id), "scenario_id": ts.scenario_id, "status": ts.status, "goals": ts.goals,
            "turn_count": ts.turn_count, "created_at": _iso(ts.created_at), "ended_at": _iso(ts.ended_at), "summary": ts.summary,
            "turns": [{"turn_index": t.turn_index, "role": t.role, "content": t.content, "corrections": t.corrections,
                       "created_at": _iso(t.created_at)} for t in turns],
        })
    daily_rows = list(session.scalars(select(DailyPlanCompletion).where(DailyPlanCompletion.user_id == uid).order_by(DailyPlanCompletion.completed_at.asc())))
    from app.services.week10 import _snapshot_table_ready, user_vocab_words

    user_word_rows = list(user_vocab_words(session, user).values())
    snapshot_rows = (
        list(session.scalars(select(DailyPlanSnapshot).where(DailyPlanSnapshot.user_id == uid).order_by(DailyPlanSnapshot.plan_date.asc())))
        if _snapshot_table_ready(session)
        else []
    )
    from app.services.week10 import _table_ready

    selection_rows = (  # Tuần 15 (A5): log chọn bài của CHÍNH người này (không có seed: chỉ là chi tiết kỹ thuật)
        list(session.scalars(select(SelectionEvent).where(SelectionEvent.user_id == uid).order_by(SelectionEvent.created_at.asc())))
        if _table_ready(session, "selection_events")
        else []
    )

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
            "buddy_kind": getattr(profile, "buddy_kind", None) if profile else None,
            "buddy_color": getattr(profile, "buddy_color", None) if profile else None,
            "buddy_name": getattr(profile, "buddy_name", None) if profile else None,
            "age_group": getattr(profile, "age_group", None) if profile else None,
        },
        "chats": chats,
        "exercise_attempts": [
            {"attempt_id": str(a.attempt_id), "exercise_id": str(a.exercise_id), "answer": a.answer,
             "is_correct": a.is_correct, "score": a.score, "grading_status": a.grading_status, "created_at": _iso(a.created_at),
             "elapsed_ms": a.elapsed_ms, "elapsed_capped": a.elapsed_capped}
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
            {"document_id": m.document_id, "language_code": m.language_code, "mastery": m.mastery, "attempts": m.attempts,
             "correct": m.correct, "last_attempt_at": _iso(m.last_attempt_at)}
            for m in masteries
        ],
        "review_items": [
            {"exercise_id": str(r.exercise_id), "document_id": r.document_id, "error_type": r.error_type, "box": r.box,
             "due_at": _iso(r.due_at), "last_result": r.last_result, "lapses": r.lapses}
            for r in reviews
        ],
        "placement_results": [
            {"result_id": str(p.result_id), "status": p.status, "level_code": p.level_code,
             "score": float(p.score) if p.score is not None else None, "started_at": _iso(p.started_at)}
            for p in placements
        ],
        "exam_attempts": [
            {"attempt_id": str(ea.attempt_id), "paper_title": ep.title, "level_code": ep.level_code, "status": ea.status,
             "answers": ea.answers, "score": ea.score, "max_score": ea.max_score, "started_at": _iso(ea.started_at),
             "completed_at": _iso(ea.completed_at), "deadline_at": _iso(ea.deadline_at), "question_ids": ea.question_ids}
            for ea, ep in exam_rows
        ],
        "feedback": [
            {"target_type": f.target_type, "rating": f.rating, "comment": f.comment, "created_at": _iso(f.created_at)} for f in feedbacks
        ],
        "vocab_progress": [
            {"word": v.word, "language_code": v.language_code, "box": v.box, "due_at": _iso(v.due_at), "lapses": v.lapses, "last_result": v.last_result}
            for v in vocab_rows
        ],
        "vocab_user_words": [
            {"word": uw.word, "language_code": uw.language_code, "meaning_vi": uw.meaning_vi, "example_en": uw.example_en, "created_at": _iso(uw.created_at)}
            for uw in user_word_rows
        ],
        "dictation_attempts": [
            {"pair_id": d.pair_id, "user_text": d.user_text, "score": d.score, "is_correct": d.is_correct, "listen_count": d.listen_count, "created_at": _iso(d.created_at)}
            for d in dictation_rows
        ],
        "dictation_flags": [
            {"pair_id": fl.pair_id, "reason": fl.reason, "created_at": _iso(fl.created_at)}
            for fl in dictation_flag_rows
        ],
        "story_pack_attempts": [
            {"pack_id": p.pack_id, "score": p.score, "correct_count": p.correct_count, "total_questions": p.total_questions, "created_at": _iso(p.created_at)}
            for p in pack_rows
        ],
        "teacher_sessions": teacher_sessions,
        "daily_plan_completions": [
            {"plan_date": dp.plan_date, "steps_completed": dp.steps_completed, "steps_total": dp.steps_total, "completed_at": _iso(dp.completed_at)}
            for dp in daily_rows
        ],
        "daily_plan_snapshots": [
            {"plan_date": sp.plan_date, "language_code": sp.language_code, "steps": sp.steps,
             "min_steps_to_complete": sp.min_steps_to_complete, "created_at": _iso(sp.created_at)}
            for sp in snapshot_rows
        ],
        "selection_events": [
            {"source": se.source, "reason_code": se.reason_code, "exercise_id": str(se.exercise_id) if se.exercise_id else None,
             "document_id": se.document_id, "exercise_type": se.exercise_type, "level_code": se.level_code,
             "mastery_at_pick": se.mastery_at_pick, "created_at": _iso(se.created_at),
             "attempt_id": str(se.attempt_id) if se.attempt_id else None, "answered_at": _iso(se.answered_at),
             "lesson_id": se.lesson_id, "superseded_at": _iso(se.superseded_at)}  # Tuần 17 (B6)
            for se in selection_rows
        ],
    }
