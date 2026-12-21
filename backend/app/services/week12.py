"""Tuần 12 (sau đăng ký): Dịch vụ gợi ý bài học, thẻ học nhanh tất định, bộ luyện tập và gia sư nâng cao."""
from __future__ import annotations

from datetime import timedelta
import json
from pathlib import Path
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.languages import get_language_config
from app.core import limits as limits_module
from app.exercises.grading import grade_without_llm
from app.learning import error_hints as err_fn
from app.learning import mastery as mastery_fn
from app.learning import practice_sets as ps_fn
from app.learning import recommendations as rec_fn
from app.learning import scheduler
from app.learning.display_names import lesson_names, topic_name
from app.models import ErrorEvent, Exercise, ExerciseAttempt, ReviewItem, TopicMastery, User
from app.services import exercises as ex_svc
from app.services import learning as learning_svc
from app.services import selection_log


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
    # Tuần 17 (B2): ghi các gợi ý NGƯỜI HỌC THẤY; cùng bộ trong ngày thì không ghi lại. Lỗi log không làm hỏng trang.
    selection_log.record_shown(
        db, user_id=user.user_id, language_code=lang, source="recommendation",
        items=[selection_log.ShownItem(reason_code=r.reason_code, lesson_id=r.lesson_id, level_code=r.level,
                                       mastery_at_pick=mastery.get(r.lesson_id)) for r in recs],
        candidate_count=len(graph), seed=seed, valid_lessons=frozenset(n.lesson_id for n in graph), now=now)
    statuses = rec_fn.lesson_status_map(graph, mastery, level)

    titles = lesson_names(lang)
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


def submit_retry_attempt(
    db: Session,
    user: User,
    exercise_id: uuid.UUID,
    *,
    answer: dict,
    attempt_index: int,
) -> dict:
    """Tuần 12 (Mục 5): Luồng sửa lỗi thử lại (tối đa 2 lần thử lại = attempt_index 1..3), 0 LLM.

    - Ghi `attempt_index` mỗi lần thử (đã che PII trước khi lưu).
    - Chỉ lần cuối (`is_final`) mới cập nhật TopicMastery; ErrorEvent chỉ ghi 1 lần khi chốt sai.
    - Câu sai vào hàng ôn Leitner ngắn (10 phút -> 1 -> 3 -> 7 ngày), tối đa 10 thẻ lỗi mới/ngày.
    """
    ex = ex_svc.get_exercise(db, user, exercise_id)
    config = get_language_config(ex.language_code)
    safe_answer = ex_svc.redact_answer_pii(answer)
    outcome = grade_without_llm(ex.exercise_type, ex.prompt_payload, ex.answer_key, safe_answer, config)
    is_correct = bool(outcome.is_correct)

    decision = err_fn.evaluate_retry_step(attempt_index, is_correct, ex.error_type)
    attempt = ExerciseAttempt(
        user_id=user.user_id,
        exercise_id=ex.exercise_id,
        language_code=ex.language_code,
        answer=safe_answer,
        is_correct=is_correct,
        score=float(outcome.score or 0.0),
        graded_by="rule",
        grading_status="graded",
        feedback={"hint_level": decision.hint_level, "hint_vi": decision.hint_vi, "explain_vi": decision.explain_vi},
        error_types=[] if is_correct else [ex.error_type],
        attempt_index=decision.attempt_index,
    )
    db.add(attempt)
    db.flush()
    selection_log.link_attempt(db, attempt)  # Tuần 15 (A3): chỉ lần nộp đầu khớp được (các lần thử lại không còn sự kiện chưa trả lời)

    if decision.record_error_event:
        db.add(
            ErrorEvent(
                user_id=user.user_id,
                language_code=ex.language_code,
                error_type=ex.error_type,
                source="exercise",
                document_id=ex.document_id,
                exercise_id=ex.exercise_id,
                attempt_id=attempt.attempt_id,
            )
        )

    if decision.record_mastery:
        now = limits_module.utcnow()
        settings = get_settings()
        cfg = config.learning
        if cfg is not None:
            row = db.scalar(
                select(TopicMastery).where(
                    TopicMastery.user_id == user.user_id,
                    TopicMastery.language_code == ex.language_code,
                    TopicMastery.document_id == ex.document_id,
                )
            )
            if row is None:
                row = TopicMastery(
                    user_id=user.user_id,
                    language_code=ex.language_code,
                    document_id=ex.document_id,
                    mastery=mastery_fn.initial_mastery(
                        ex.document_id,
                        learning_svc.placement_missed_docs(db, user, ex.language_code),
                        cfg,
                    ),
                    attempts=0,
                    correct=0,
                )
                db.add(row)
            current = mastery_fn.decayed(row.mastery, row.last_attempt_at, now, cfg)
            row.mastery = mastery_fn.update(current, float(attempt.score or 0.0), ex.exercise_type, cfg)
            row.attempts = (row.attempts or 0) + 1
            row.correct = (row.correct or 0) + int(is_correct)
            row.last_attempt_at = now
            if is_correct:
                row.last_correct_at = now

            rev = db.scalar(
                select(ReviewItem).where(
                    ReviewItem.user_id == user.user_id,
                    ReviewItem.exercise_id == ex.exercise_id,
                )
            )
            if not is_correct:
                # Lịch ôn Leitner ngắn (10 phút -> 1 -> 3 -> 7 ngày), trần 10 thẻ lỗi mới/ngày
                start, _ = limits_module.local_day_bounds(now, settings.user_timezone)
                created_today = (
                    db.scalar(
                        select(func.count())
                        .select_from(ReviewItem)
                        .where(
                            ReviewItem.user_id == user.user_id,
                            ReviewItem.created_at >= start,
                        )
                    )
                    or 0
                )
                if rev is None:
                    short_due = err_fn.next_error_review_due(0, now, error_cards_created_today=created_today)
                    if short_due is not None:
                        db.add(
                            ReviewItem(
                                user_id=user.user_id,
                                language_code=ex.language_code,
                                exercise_id=ex.exercise_id,
                                document_id=ex.document_id,
                                error_type=ex.error_type,
                                box=1,
                                due_at=short_due,
                                last_result="wrong",
                                lapses=0,
                            )
                        )
                else:
                    short_due = err_fn.next_error_review_due(0, now, error_cards_created_today=0)
                    rev.box = 1
                    rev.due_at = short_due
                    rev.last_result = "wrong"
                    rev.lapses = (rev.lapses or 0) + 1
            elif rev is not None and rev.due_at is not None:
                s = scheduler.after_review(
                    rev.box, rev.lapses, True, now, settings.user_timezone, cfg.review_intervals_days
                )
                rev.box, rev.due_at, rev.lapses, rev.last_result = s.box, s.due_at, s.lapses, s.last_result

    db.commit()
    db.refresh(attempt)
    return {
        "attempt_id": str(attempt.attempt_id),
        "exercise_id": str(ex.exercise_id),
        "document_id": ex.document_id,
        "topic": topic_name(ex.language_code, ex.topic),
        "attempt_index": decision.attempt_index,
        "max_retries": err_fn.MAX_RETRIES,
        "retries_left": max(0, (err_fn.MAX_RETRIES + 1) - decision.attempt_index) if decision.can_retry else 0,
        "is_correct": decision.is_correct,
        "score": attempt.score,
        "is_final": decision.is_final,
        "can_retry": decision.can_retry,
        "hint_level": decision.hint_level,
        "hint_vi": decision.hint_vi,
        "explain_vi": decision.explain_vi,
        "error_type": None if decision.is_correct else ex.error_type,
        "lesson_card_path": f"/api/v1/lessons/{ex.document_id}/card",
        "solution": ex_svc.solution(ex) if decision.reveal_solution else None,
    }


def create_practice_set(
    db: Session,
    user: User,
    *,
    target_error_type: str | None = None,
    target_lesson_id: str | None = None,
    missed_exercise_type: str | None = None,
    size: int = 5,
) -> dict:
    """Tuần 12 (Mục 6, sau đăng ký): Tạo bộ luyện tập 5 câu tập trung, 0 LLM, chống lặp 24h."""
    lang = _lang(user)
    settings = get_settings()
    now = limits_module.utcnow()

    q = select(Exercise).where(
        Exercise.language_code == lang,
        Exercise.validation_status == "validated",
        Exercise.review_status != "rejected_by_human",
    )
    if not settings.show_unreviewed_exercises:
        q = q.where(Exercise.review_status == "approved")
    if target_error_type:
        q = q.where(Exercise.error_type == target_error_type)
    if target_lesson_id:
        q = q.where(Exercise.document_id == target_lesson_id)

    rows = [
        ex
        for ex in db.scalars(q)
        if ex_svc.is_kids_topic_exercise_allowed(ex, show_unreviewed_content=settings.show_unreviewed_content)
    ]
    ex_by_id = {str(ex.exercise_id): ex for ex in rows}

    since_24h = now - timedelta(hours=24)
    recent_rows = db.execute(
        select(ExerciseAttempt.exercise_id, Exercise.generation_meta)
        .join(Exercise, Exercise.exercise_id == ExerciseAttempt.exercise_id)
        .where(
            ExerciseAttempt.user_id == user.user_id,
            ExerciseAttempt.created_at >= since_24h,
        )
    ).all()
    recent_24h_ids = {str(r[0]) for r in recent_rows}
    recent_24h_source_keys = {
        str(r[1]["source_key"])
        for r in recent_rows
        if isinstance(r[1], dict) and r[1].get("source_key")
    }

    candidates = [
        ps_fn.PracticeCandidate(
            exercise_id=str(ex.exercise_id),
            document_id=ex.document_id,
            exercise_type=ex.exercise_type,
            error_type=ex.error_type,
            level_code=ex.level_code,
            source_key=(ex.generation_meta or {}).get("source_key") if isinstance(ex.generation_meta, dict) else None,
        )
        for ex in rows
    ]
    seed = int(uuid.UUID(str(user.user_id)).int % 1_000_003) + len(recent_24h_ids)
    result = ps_fn.build_practice_set(
        candidates,
        target_error_type=target_error_type,
        target_lesson_id=target_lesson_id,
        missed_exercise_type=missed_exercise_type,
        recent_24h_ids=recent_24h_ids,
        recent_24h_source_keys=recent_24h_source_keys,
        size=size,
        seed=seed,
    )

    exercises_out = [
        {
            "exercise_id": str(ex_by_id[item.exercise_id].exercise_id),
            "language_code": ex_by_id[item.exercise_id].language_code,
            "level_code": ex_by_id[item.exercise_id].level_code,
            "document_id": ex_by_id[item.exercise_id].document_id,
            "exercise_type": ex_by_id[item.exercise_id].exercise_type,
            "error_type": ex_by_id[item.exercise_id].error_type,
            "prompt": ex_svc.sanitize_public_prompt(ex_by_id[item.exercise_id].prompt_payload),
        }
        for item in result.items
        if item.exercise_id in ex_by_id
    ]
    return {
        "target_error_type": target_error_type,
        "target_lesson_id": target_lesson_id,
        "requested": result.requested_size,
        "total": len(exercises_out),
        "notice_vi": result.notice_vi,
        "exercises": exercises_out,
    }


def list_kids_topics() -> dict:
    """Tuần 12B (Mục 4): Trả chủ đề trẻ em từ kids_topics_v1.json CHỈ khi approved hoặc SHOW_UNREVIEWED_CONTENT=true."""
    settings = get_settings()
    path = Path(__file__).resolve().parents[3] / "data" / "extended" / "kids_topics_v1.json"
    if not path.exists():
        return {"items": []}
    raw = json.loads(path.read_text(encoding="utf-8"))
    file_status = str(raw.get("review_status", "unreviewed"))
    if not settings.show_unreviewed_content and file_status != "approved":
        return {"items": []}

    items = []
    for t in raw.get("topics") or []:
        topic_status = str(t.get("review_status", file_status))
        if not settings.show_unreviewed_content and topic_status != "approved":
            continue
        items.append({
            "id": str(t["id"]),
            "slug": str(t["id"]),
            "title_vi": str(t.get("name_vi") or t["id"]),
            "title_en": str(t.get("id", "")).title(),
            "level": "A1",
            "words": [
                {
                    "word": str(w["word"]),
                    "meaning_vi": str(w["meaning_vi"]),
                    "example_en": str(w.get("example_en", "")),
                    "icon_key": w.get("svg_icon"),
                }
                for w in (t.get("words") or [])
            ],
        })
    return {"items": items}
