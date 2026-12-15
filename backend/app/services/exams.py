"""Đề luyện: admin tải đề lên, duyệt, xuất bản; người học (teen/người lớn) tự chọn bậc và làm đề. 0 LLM.

Trạng thái đề: draft → approved → published → hidden (→ published). Đề đã có người làm thì câu hỏi KHÔNG đổi được nữa
(điểm cũ phải khớp đề cũ): tạo phiên bản mới; khi bản mới xuất bản, bản cũ cùng họ tự ẩn.
"""
from __future__ import annotations

import logging
import uuid
from collections import defaultdict
from dataclasses import replace
from datetime import datetime, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.languages import get_language_config
from app.exams import workbook
from app.exams.questions import MAX_QUESTIONS, QuestionDraft, is_correct, validate
from app.models import ExamAttempt, ExamPaper, ExamQuestion, User

logger = logging.getLogger("app.exams")

IN_PROGRESS, COMPLETED = "in_progress", "completed"
MAX_ANSWER = 500
WEAK_PERCENT = 60


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _norm(language_code: str):
    return get_language_config(language_code).exercises.normalization


def _draft(q: ExamQuestion) -> QuestionDraft:
    return QuestionDraft(q.question_type, q.prompt, list(q.options), list(q.answers), q.explanation, q.topic)


def questions_of(db: Session, paper_id: uuid.UUID) -> list[ExamQuestion]:
    return list(db.scalars(select(ExamQuestion).where(ExamQuestion.paper_id == paper_id).order_by(ExamQuestion.position)))


# ---------- Admin ----------


def _paper(db: Session, paper_id: uuid.UUID, *, lock: bool = False) -> ExamPaper:
    query = select(ExamPaper).where(ExamPaper.paper_id == paper_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    paper = db.scalar(query)
    if paper is None:
        raise AppError(404, "exam_not_found", "Không tìm thấy đề.")
    return paper


def _attempt_count(db: Session, paper_id: uuid.UUID) -> int:
    return db.scalar(select(func.count()).select_from(ExamAttempt).where(ExamAttempt.paper_id == paper_id)) or 0


def _check_level(language_code: str, level_code: str) -> None:
    if not get_language_config(language_code).is_valid_level(level_code):
        raise AppError(422, "exam_level_invalid", "Trình độ không hợp lệ.")


def user_label(user: User) -> str:
    return (user.email or str(user.user_id))[:120]


def _add_questions(db: Session, paper: ExamPaper, drafts: list[QuestionDraft]) -> None:
    db.add_all(
        ExamQuestion(paper_id=paper.paper_id, position=i, question_type=d.question_type, prompt=d.prompt, options=d.options,
                     answers=d.answers, explanation=d.explanation, topic=d.topic)
        for i, d in enumerate(drafts, 1)
    )


def import_paper(db: Session, admin: User, content: bytes, *, title: str, level_code: str, source: str,
                 duration_minutes: int | None) -> ExamPaper:
    """Có bất kỳ lỗi nào trong file thì KHÔNG lưu gì, trả lỗi theo từng dòng."""
    language = "en"
    _check_level(language, level_code)
    if not title.strip():
        raise AppError(422, "exam_title_missing", "Hãy nhập tên đề.")
    try:
        drafts, errors = workbook.parse(content, _norm(language))
    except workbook.WorkbookError as error:
        raise AppError(422, "exam_file_invalid", str(error)) from None
    if errors:
        rows = len({e["row"] for e in errors})
        raise AppError(422, "exam_rows_invalid", f"Có {rows} dòng cần sửa. Chưa lưu gì.", details=errors)
    paper = ExamPaper(family_id=uuid.uuid4(), version=1, language_code=language, level_code=level_code, title=title.strip(),
                      source=source.strip(), duration_minutes=duration_minutes, status="draft", created_by=user_label(admin))
    db.add(paper)
    db.flush()
    _add_questions(db, paper, drafts)
    db.commit()
    logger.info("exam import paper=%s questions=%d", paper.paper_id, len(drafts))
    return paper


def admin_view(p: ExamPaper, question_count: int, attempt_count: int) -> dict:
    return {
        "paper_id": p.paper_id, "version": p.version, "level_code": p.level_code, "title": p.title, "source": p.source,
        "duration_minutes": p.duration_minutes, "status": p.status, "created_by": p.created_by, "reviewer": p.reviewer,
        "reviewed_at": p.reviewed_at, "published_at": p.published_at, "created_at": p.created_at,
        "question_count": question_count, "attempt_count": attempt_count,
    }


def admin_list(db: Session) -> list[dict]:
    questions = dict(db.execute(select(ExamQuestion.paper_id, func.count()).group_by(ExamQuestion.paper_id)).all())
    attempts = dict(db.execute(select(ExamAttempt.paper_id, func.count()).group_by(ExamAttempt.paper_id)).all())
    papers = db.scalars(select(ExamPaper).order_by(ExamPaper.created_at.desc()))
    return [admin_view(p, questions.get(p.paper_id, 0), attempts.get(p.paper_id, 0)) for p in papers]


def admin_detail(db: Session, paper_id: uuid.UUID) -> dict:
    paper = _paper(db, paper_id)
    qs = questions_of(db, paper_id)
    return admin_view(paper, len(qs), _attempt_count(db, paper_id)) | {"questions": [
        {"question_id": q.question_id, "position": q.position, "question_type": q.question_type, "prompt": q.prompt,
         "options": q.options, "answers": q.answers, "explanation": q.explanation, "topic": q.topic}
        for q in qs
    ]}


def _editable(db: Session, paper_id: uuid.UUID) -> ExamPaper:
    paper = _paper(db, paper_id, lock=True)
    if _attempt_count(db, paper_id):
        raise AppError(409, "exam_has_attempts", "Đề đã có người làm nên không sửa được. Hãy tạo bản mới.")
    if paper.status == "published":
        raise AppError(409, "exam_published", "Đề đang xuất bản. Hãy ẩn đề trước khi sửa.")
    return paper


def _back_to_draft(paper: ExamPaper) -> None:
    """Nội dung đổi sau khi duyệt thì phải duyệt lại."""
    paper.status, paper.reviewer, paper.reviewed_at = "draft", None, None


def update_paper(db: Session, paper_id: uuid.UUID, changes: dict) -> None:
    paper = _editable(db, paper_id)
    if "level_code" in changes:
        _check_level(paper.language_code, changes["level_code"])
    if "title" in changes and not changes["title"].strip():
        raise AppError(422, "exam_title_missing", "Hãy nhập tên đề.")
    for key, value in changes.items():
        setattr(paper, key, value.strip() if isinstance(value, str) else value)
    _back_to_draft(paper)
    db.commit()


def save_question(db: Session, paper_id: uuid.UUID, question_id: uuid.UUID | None, draft: QuestionDraft) -> None:
    """Sửa một câu, hoặc thêm câu mới vào cuối đề khi question_id là None."""
    paper = _editable(db, paper_id)
    draft = replace(draft, prompt=draft.prompt.strip(), options=[o.strip() for o in draft.options],
                    answers=[a.strip() for a in draft.answers], explanation=draft.explanation.strip(), topic=draft.topic.strip())
    others = questions_of(db, paper_id)
    errors = validate(draft, _norm(paper.language_code))
    if question_id is None and len(others) >= MAX_QUESTIONS:
        errors.append(f"Một đề tối đa {MAX_QUESTIONS} câu.")
    errors += [
        f"Trùng với câu {o.position}." for o in others
        if o.question_id != question_id and o.prompt.casefold() == draft.prompt.casefold() and sorted(o.options) == sorted(draft.options)
    ]
    if errors:
        raise AppError(422, "exam_question_invalid", " ".join(errors))
    values = {"question_type": draft.question_type, "prompt": draft.prompt, "options": draft.options, "answers": draft.answers,
              "explanation": draft.explanation, "topic": draft.topic}
    if question_id is None:
        db.add(ExamQuestion(paper_id=paper_id, position=max((o.position for o in others), default=0) + 1, **values))
    else:
        question = next((o for o in others if o.question_id == question_id), None)
        if question is None:
            raise AppError(404, "exam_question_not_found", "Không tìm thấy câu hỏi.")
        for key, value in values.items():
            setattr(question, key, value)
    _back_to_draft(paper)
    db.commit()


def delete_question(db: Session, paper_id: uuid.UUID, question_id: uuid.UUID) -> None:
    paper = _editable(db, paper_id)
    qs = questions_of(db, paper_id)
    target = next((q for q in qs if q.question_id == question_id), None)
    if target is None:
        raise AppError(404, "exam_question_not_found", "Không tìm thấy câu hỏi.")
    if len(qs) == 1:
        raise AppError(409, "exam_last_question", "Đề phải còn ít nhất một câu.")
    removed = target.position
    db.delete(target)
    db.flush()
    for q in qs:  # dồn số thứ tự, từng câu một để không đụng ràng buộc duy nhất
        if q is not target and q.position > removed:
            q.position -= 1
            db.flush()
    _back_to_draft(paper)
    db.commit()


def delete_paper(db: Session, paper_id: uuid.UUID) -> None:
    paper = _editable(db, paper_id)
    db.execute(delete(ExamQuestion).where(ExamQuestion.paper_id == paper_id))
    db.delete(paper)
    db.commit()


def try_paper(db: Session, paper_id: uuid.UUID, answers: dict[uuid.UUID, str]) -> dict:
    """Admin làm thử trước khi duyệt: chấm y như người học nhưng KHÔNG lưu gì."""
    paper = _paper(db, paper_id)
    qs = questions_of(db, paper_id)
    given = _clean_answers(qs, answers)
    return _result(qs, given, _correct_ids(qs, given, paper.language_code))


_FROM = {"approve": {"draft"}, "publish": {"approved", "hidden"}, "hide": {"published"}}


def change_status(db: Session, admin: User, paper_id: uuid.UUID, action: str) -> None:
    paper = _paper(db, paper_id, lock=True)
    if paper.status not in _FROM[action]:
        raise AppError(409, "exam_status_conflict", "Không làm được bước này với trạng thái hiện tại của đề. Hãy tải lại trang.")
    if action == "approve":
        paper.status, paper.reviewer, paper.reviewed_at = "approved", user_label(admin), _now()
    elif action == "publish":
        siblings = select(ExamPaper).where(ExamPaper.family_id == paper.family_id, ExamPaper.status == "published",
                                           ExamPaper.paper_id != paper.paper_id)
        for old in db.scalars(siblings.with_for_update()):
            old.status = "hidden"
        paper.status, paper.published_at = "published", _now()
    else:
        paper.status = "hidden"
    db.commit()
    logger.info("exam status paper=%s action=%s", paper_id, action)


def new_version(db: Session, admin: User, paper_id: uuid.UUID) -> uuid.UUID:
    old = _paper(db, paper_id)
    top = db.scalar(select(func.max(ExamPaper.version)).where(ExamPaper.family_id == old.family_id)) or 1
    paper = ExamPaper(family_id=old.family_id, version=top + 1, language_code=old.language_code, level_code=old.level_code,
                      title=old.title, source=old.source, duration_minutes=old.duration_minutes, status="draft", created_by=user_label(admin))
    db.add(paper)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise AppError(409, "exam_status_conflict", "Bản mới vừa được tạo. Hãy tải lại trang.") from None
    _add_questions(db, paper, [_draft(q) for q in questions_of(db, paper_id)])
    db.commit()
    return paper.paper_id


# ---------- Người học ----------


def require_learner(user: User) -> None:
    """Bản đầu chỉ dành cho teen/người lớn. Thiếu hồ sơ hoặc nhóm tuổi thì coi là trẻ em, giống phần hồ sơ."""
    if (getattr(user.profile, "age_group", None) or "child") == "child":
        raise AppError(403, "exam_not_for_child", "Luyện đề hiện dành cho teen và người lớn.")


def list_papers(db: Session, user: User) -> list[dict]:
    """Đề đã xuất bản ở MỌI bậc (người học tự chọn), kèm lượt đang dở và điểm cao nhất của chính họ."""
    papers = list(db.scalars(
        select(ExamPaper).where(ExamPaper.language_code == user.profile.language_code, ExamPaper.status == "published")
        .order_by(ExamPaper.published_at.desc())
    ))
    counts = dict(db.execute(
        select(ExamQuestion.paper_id, func.count()).where(ExamQuestion.paper_id.in_([p.paper_id for p in papers]))
        .group_by(ExamQuestion.paper_id)
    ).all())
    mine: dict[uuid.UUID, list[ExamAttempt]] = defaultdict(list)
    for a in db.scalars(select(ExamAttempt).where(ExamAttempt.user_id == user.user_id)):
        mine[a.paper_id].append(a)
    out = []
    for p in papers:
        done = [a for a in mine[p.paper_id] if a.status == COMPLETED]
        out.append({
            "paper_id": p.paper_id, "title": p.title, "level_code": p.level_code, "source": p.source,
            "duration_minutes": p.duration_minutes, "question_count": counts.get(p.paper_id, 0),
            "best_score": max((a.score for a in done), default=None), "times_done": len(done),
            "in_progress_attempt_id": next((a.attempt_id for a in mine[p.paper_id] if a.status == IN_PROGRESS), None),
        })
    return out


def start_attempt(db: Session, user: User, paper_id: uuid.UUID) -> tuple[ExamAttempt, bool]:
    """Trả (lượt, có_tạo_mới). Đang dở thì làm tiếp, kể cả khi đề vừa bị ẩn."""
    current = select(ExamAttempt).where(ExamAttempt.user_id == user.user_id, ExamAttempt.paper_id == paper_id,
                                        ExamAttempt.status == IN_PROGRESS)
    if (existing := db.scalar(current)) is not None:
        return existing, False
    language = user.profile.language_code
    # Khóa đề để admin không sửa câu hỏi đúng lúc lượt làm được tạo.
    paper = db.scalar(select(ExamPaper).where(ExamPaper.paper_id == paper_id).with_for_update(read=True)
                      .execution_options(populate_existing=True))
    if paper is None or paper.status != "published" or paper.language_code != language:
        db.rollback()
        raise AppError(404, "exam_not_found", "Không tìm thấy đề.")
    attempt = ExamAttempt(user_id=user.user_id, paper_id=paper_id)
    db.add(attempt)
    try:
        db.commit()
    except IntegrityError:  # bấm hai lần: dùng lượt vừa tạo
        db.rollback()
        if (existing := db.scalar(current)) is None:
            raise
        return existing, False
    return attempt, True


def get_attempt(db: Session, user: User, attempt_id: uuid.UUID, *, lock: bool = False) -> ExamAttempt:
    """Lượt của người khác → 404 như không tồn tại."""
    query = select(ExamAttempt).where(ExamAttempt.attempt_id == attempt_id, ExamAttempt.user_id == user.user_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    attempt = db.scalar(query)
    if attempt is None:
        raise AppError(404, "exam_attempt_not_found", "Không tìm thấy bài làm.")
    return attempt


def _clean_answers(qs: list[ExamQuestion], answers: dict[uuid.UUID, str]) -> dict[str, str]:
    by_id = {q.question_id: q for q in qs}
    out: dict[str, str] = {}
    for qid, value in answers.items():
        q = by_id.get(qid)
        if q is None:
            raise AppError(422, "exam_answer_invalid", "Có câu hỏi không thuộc đề này.")
        if len(value) > MAX_ANSWER or "\x00" in value or (q.question_type == "mcq" and value and value not in q.options):
            raise AppError(422, "exam_answer_invalid", f"Câu trả lời của câu {q.position} không hợp lệ.")
        if value.strip():
            out[str(qid)] = value.strip()
    return out


def _correct_ids(qs: list[ExamQuestion], answers: dict[str, str], language_code: str) -> list[str]:
    norm = _norm(language_code)
    return [str(q.question_id) for q in qs if is_correct(q.question_type, q.answers, answers.get(str(q.question_id)), norm)]


def save_answers(db: Session, user: User, attempt_id: uuid.UUID, answers: dict[uuid.UUID, str], *, submit: bool) -> ExamAttempt:
    """Thay toàn bộ câu trả lời đang lưu bằng `answers`; `submit` = nộp và chấm (được bỏ trống câu)."""
    attempt = get_attempt(db, user, attempt_id, lock=True)
    if attempt.status != IN_PROGRESS:
        db.rollback()
        raise AppError(409, "exam_already_submitted", "Bài này đã được nộp.")
    qs = questions_of(db, attempt.paper_id)
    attempt.answers = _clean_answers(qs, answers)
    if submit:
        attempt.correct_ids = _correct_ids(qs, attempt.answers, _paper(db, attempt.paper_id).language_code)
        attempt.score, attempt.max_score = len(attempt.correct_ids), len(qs)
        attempt.status, attempt.completed_at = COMPLETED, _now()
    db.commit()
    return attempt


def _result(qs: list[ExamQuestion], answers: dict[str, str], correct_ids: list[str]) -> dict:
    correct = set(correct_ids)
    topics: dict[str, list[bool]] = {}
    for q in qs:
        if q.topic:
            topics.setdefault(q.topic, []).append(str(q.question_id) in correct)
    rows = [{"topic": t, "correct": sum(v), "total": len(v), "percent": round(100 * sum(v) / len(v), 1)} for t, v in topics.items()]
    return {
        "score": len(correct), "max_score": len(qs), "percent": round(100 * len(correct) / len(qs), 1) if qs else 0.0,
        "review_topics": sorted((r for r in rows if r["percent"] < WEAK_PERCENT), key=lambda r: (r["percent"], -r["total"])),
        "review": [
            {"question_id": q.question_id, "position": q.position, "prompt": q.prompt, "options": q.options,
             "answer": answers.get(str(q.question_id)), "correct_answers": q.answers,
             "is_correct": str(q.question_id) in correct, "explanation": q.explanation, "topic": q.topic}
            for q in qs
        ],
    }


def attempt_view(db: Session, attempt: ExamAttempt) -> dict:
    """Đang làm: câu hỏi KHÔNG kèm đáp án, giải thích hay chủ đề. Đã nộp: kết quả đầy đủ."""
    paper = _paper(db, attempt.paper_id)
    qs = questions_of(db, attempt.paper_id)
    done = attempt.status == COMPLETED
    return {
        "attempt_id": attempt.attempt_id, "paper_id": paper.paper_id, "title": paper.title, "level_code": paper.level_code,
        "duration_minutes": paper.duration_minutes, "status": attempt.status, "started_at": attempt.started_at,
        "completed_at": attempt.completed_at, "can_retry": paper.status == "published",
        "questions": None if done else [
            {"question_id": q.question_id, "position": q.position, "question_type": q.question_type, "prompt": q.prompt, "options": q.options}
            for q in qs
        ],
        "answers": {} if done else attempt.answers,
        "result": _result(qs, attempt.answers, attempt.correct_ids) if done else None,
    }


def history(db: Session, user: User, limit: int = 50) -> list[dict]:
    rows = db.execute(
        select(ExamAttempt, ExamPaper).join(ExamPaper, ExamPaper.paper_id == ExamAttempt.paper_id)
        .where(ExamAttempt.user_id == user.user_id, ExamAttempt.status == COMPLETED)
        .order_by(ExamAttempt.completed_at.desc()).limit(limit)
    ).all()
    return [{"attempt_id": a.attempt_id, "paper_id": p.paper_id, "title": p.title, "level_code": p.level_code,
             "score": a.score, "max_score": a.max_score, "completed_at": a.completed_at} for a, p in rows]
