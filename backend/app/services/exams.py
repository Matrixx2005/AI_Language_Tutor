"""Đề luyện: admin tải đề lên, duyệt, xuất bản; mọi người học (mọi nhóm tuổi, mọi trình độ) tự chọn đề để làm. 0 LLM.

Trạng thái đề: draft → approved → published → hidden (→ published). Đề đã có người làm thì câu hỏi KHÔNG đổi được nữa
(điểm cũ phải khớp đề cũ): tạo phiên bản mới; khi bản mới xuất bản, bản cũ cùng họ tự ẩn.

Ba kiểu lượt làm (cùng bảng exam_attempts):
- luyện tự do (mặc định): cả đề, không tính giờ;
- thi thử có giờ (`deadline_at`): cả đề, phải nộp trước mốc. Quá mốc + GRACE thì máy chủ tự nộp bằng các câu đã lưu,
  lúc người học mở lại bài, lưu nháp, nộp hay mở danh sách đề (không cần tác vụ chạy nền);
- làm lại các câu chưa đúng (`question_ids`): chỉ các câu chưa đúng của một lần trước, không tính giờ, không tính
  vào "điểm cao nhất" của đề.
"""
from __future__ import annotations

import logging
import uuid
from collections import defaultdict
from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone
from functools import lru_cache

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.languages import get_language_config
from app.exams import word, workbook
from app.exams.questions import MAX_QUESTIONS, QuestionDraft, duplicate_of, is_correct, plain_key, shuffled, validate
from app.learning import display_names
from app.models import ExamAttempt, ExamPaper, ExamQuestion, User

logger = logging.getLogger("app.exams")

IN_PROGRESS, COMPLETED = "in_progress", "completed"
FULL, REVIEW = "full", "review"
MAX_ANSWER = 500
WEAK_PERCENT = 60
# Thi thử có giờ: chờ thêm cho lần nộp tự động lúc 00:00 đi qua mạng chậm, rồi mới tự nộp ở máy chủ.
GRACE = timedelta(seconds=60)
# Luyện tự do có thể bỏ dở rồi quay lại hôm sau: quá mức này thì thời gian làm bài không còn ý nghĩa, không hiện.
MAX_UNTIMED_ELAPSED = timedelta(hours=3)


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
    return _create_paper(db, admin, drafts, language=language, title=title, level_code=level_code, source=source, duration_minutes=duration_minutes)


def _create_paper(db: Session, admin: User, drafts: list[QuestionDraft], *, language: str, title: str, level_code: str, source: str,
                  duration_minutes: int | None) -> ExamPaper:
    paper = ExamPaper(family_id=uuid.uuid4(), version=1, language_code=language, level_code=level_code, title=title.strip(),
                      source=source.strip(), duration_minutes=duration_minutes, status="draft", created_by=user_label(admin))
    db.add(paper)
    db.flush()
    _add_questions(db, paper, drafts)
    db.commit()
    logger.info("exam import paper=%s questions=%d", paper.paper_id, len(drafts))
    return paper


def read_word(content: bytes, *, key_text: str, key_file: bytes | None, copy_passages: bool) -> dict:
    """Đọc thử file Word, KHÔNG lưu: admin xem lại, sửa rồi mới gọi `create_paper`."""
    try:
        reading = word.parse(content, _norm("en"), key_text=key_text, key_file=key_file, copy_passages=copy_passages)
    except word.WordError as error:
        raise AppError(422, "exam_file_invalid", str(error)) from None
    return {"items": [{"number": it.number, **asdict(it.draft), "answer_source": it.answer_source, "problems": it.problems} for it in reading.items],
            "notes": reading.notes}


def create_paper(db: Session, admin: User, drafts: list[QuestionDraft], *, title: str, level_code: str, source: str,
                 duration_minutes: int | None) -> ExamPaper:
    """Lưu nháp danh sách câu đã xem lại; kiểm tra y như file Excel, có câu chưa đạt thì KHÔNG lưu gì."""
    language = "en"
    _check_level(language, level_code)
    if not title.strip():
        raise AppError(422, "exam_title_missing", "Hãy nhập tên đề.")
    rows = list(enumerate(drafts, 1))
    errors = [{"row": n, "message": p} for n, d in rows for p in validate(d, _norm(language))]
    errors += [{"row": n, "message": f"Trùng với câu ở dòng {first}."} for n, first in duplicate_of(rows).items()]
    if errors:
        raise AppError(422, "exam_rows_invalid", f"Có {len({e['row'] for e in errors})} câu cần sửa. Chưa lưu gì.",
                       details=sorted(errors, key=lambda e: e["row"]))
    return _create_paper(db, admin, drafts, language=language, title=title, level_code=level_code, source=source, duration_minutes=duration_minutes)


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
    return _result(qs, given, _correct_ids(qs, given, paper.language_code), paper.language_code)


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


def _language(user: User) -> str:
    """Ngôn ngữ đang học; tài khoản chưa có hồ sơ thì coi là tiếng Anh (giống phần Học)."""
    return user.profile.language_code if user.profile else "en"


def _kind(attempt: ExamAttempt) -> str:
    return FULL if attempt.question_ids is None else REVIEW


def _attempt_questions(db: Session, attempt: ExamAttempt) -> list[ExamQuestion]:
    """Câu hỏi của lượt: cả đề, hoặc chỉ các câu được chọn để làm lại (giữ thứ tự trong đề)."""
    qs = questions_of(db, attempt.paper_id)
    if attempt.question_ids is None:
        return qs
    wanted = set(attempt.question_ids)
    return [q for q in qs if str(q.question_id) in wanted]


def _overdue(attempt: ExamAttempt, now: datetime) -> bool:
    return attempt.status == IN_PROGRESS and attempt.deadline_at is not None and now > attempt.deadline_at + GRACE


def _grade(db: Session, attempt: ExamAttempt, qs: list[ExamQuestion], now: datetime) -> None:
    """Chấm `attempt.answers` và đóng lượt. Lượt có giờ nộp sau mốc (trong GRACE, hoặc máy chủ tự nộp) tính là nộp lúc hết giờ."""
    attempt.correct_ids = _correct_ids(qs, attempt.answers, _paper(db, attempt.paper_id).language_code)
    attempt.score, attempt.max_score = len(attempt.correct_ids), len(qs)
    attempt.status = COMPLETED
    attempt.completed_at = min(now, attempt.deadline_at) if attempt.deadline_at is not None else now


def _close_overdue(db: Session, user: User) -> None:
    """Tự nộp các lượt thi thử đã quá giờ của người học (bằng câu đã lưu), để bài làm, danh sách đề và lịch sử luôn đúng.
    Lượt đang bị một yêu cầu khác khóa (đang lưu/nộp) thì bỏ qua: yêu cầu đó tự xử lý."""
    now = _now()
    due = list(db.scalars(
        select(ExamAttempt).where(ExamAttempt.user_id == user.user_id, ExamAttempt.status == IN_PROGRESS,
                                  ExamAttempt.deadline_at < now - GRACE)
        .with_for_update(skip_locked=True).execution_options(populate_existing=True)
    ))
    for attempt in due:
        _grade(db, attempt, _attempt_questions(db, attempt), now)
        logger.info("exam auto-submit attempt=%s", attempt.attempt_id)
    if due:
        db.commit()


def list_papers(db: Session, user: User) -> list[dict]:
    """Đề đã xuất bản ở MỌI bậc (người học tự chọn), kèm lượt đang dở và điểm cao nhất (chỉ tính lượt làm cả đề)."""
    _close_overdue(db, user)
    papers = list(db.scalars(
        select(ExamPaper).where(ExamPaper.language_code == _language(user), ExamPaper.status == "published")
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
        done = [a for a in mine[p.paper_id] if a.status == COMPLETED and a.question_ids is None]
        current = next((a for a in mine[p.paper_id] if a.status == IN_PROGRESS), None)
        out.append({
            "paper_id": p.paper_id, "title": p.title, "level_code": p.level_code, "source": p.source,
            "duration_minutes": p.duration_minutes, "question_count": counts.get(p.paper_id, 0),
            "best_score": max((a.score for a in done), default=None), "times_done": len(done),
            "in_progress_attempt_id": current.attempt_id if current else None,
            "in_progress_kind": _kind(current) if current else None,
            "in_progress_deadline_at": current.deadline_at if current else None,
        })
    return out


def _in_progress(db: Session, user: User, paper_id: uuid.UUID) -> ExamAttempt | None:
    return db.scalar(select(ExamAttempt).where(ExamAttempt.user_id == user.user_id, ExamAttempt.paper_id == paper_id,
                                               ExamAttempt.status == IN_PROGRESS))


def _open_paper(db: Session, user: User, paper_id: uuid.UUID) -> ExamPaper:
    """Đề đang xuất bản, đúng ngôn ngữ người học. Khóa đọc để admin không sửa câu hỏi đúng lúc lượt làm được tạo."""
    paper = db.scalar(select(ExamPaper).where(ExamPaper.paper_id == paper_id).with_for_update(read=True)
                      .execution_options(populate_existing=True))
    if paper is None or paper.status != "published" or paper.language_code != _language(user):
        db.rollback()
        raise AppError(404, "exam_not_found", "Không tìm thấy đề.")
    return paper


def start_attempt(db: Session, user: User, paper_id: uuid.UUID, *, timed: bool = False) -> tuple[ExamAttempt, bool]:
    """Trả (lượt, có_tạo_mới). Đang dở thì làm tiếp (giữ kiểu lượt đang dở), kể cả khi đề vừa bị ẩn.
    `timed`: thi thử có giờ theo số phút của đề."""
    _close_overdue(db, user)
    if (existing := _in_progress(db, user, paper_id)) is not None:
        return existing, False
    paper = _open_paper(db, user, paper_id)
    if timed and paper.duration_minutes is None:
        db.rollback()
        raise AppError(422, "exam_not_timed", "Đề này không có giờ làm bài.")
    now = _now()
    attempt = ExamAttempt(user_id=user.user_id, paper_id=paper_id, started_at=now,
                          deadline_at=now + timedelta(minutes=paper.duration_minutes) if timed else None)
    db.add(attempt)
    try:
        db.commit()
    except IntegrityError:  # bấm hai lần: dùng lượt vừa tạo
        db.rollback()
        if (existing := _in_progress(db, user, paper_id)) is None:
            raise
        return existing, False
    return attempt, True


def retry_incorrect(db: Session, user: User, attempt_id: uuid.UUID) -> ExamAttempt:
    """Lượt mới chỉ gồm các câu chưa đúng (kể cả câu bỏ trống) của lượt `attempt_id` đã nộp. Không tính giờ."""
    _close_overdue(db, user)
    source = get_attempt(db, user, attempt_id)
    if source.status != COMPLETED:
        raise AppError(409, "exam_not_submitted", "Hãy nộp bài trước khi làm lại các câu chưa đúng.")
    correct = set(source.correct_ids)
    ids = [str(q.question_id) for q in _attempt_questions(db, source) if str(q.question_id) not in correct]
    if not ids:
        raise AppError(409, "exam_nothing_to_retry", "Bạn đã làm đúng hết, không còn câu nào để làm lại.")
    busy = AppError(409, "exam_in_progress", "Bạn đang làm dở đề này. Hãy làm xong lượt đó trước.")
    if _in_progress(db, user, source.paper_id) is not None:
        raise busy
    _open_paper(db, user, source.paper_id)
    attempt = ExamAttempt(user_id=user.user_id, paper_id=source.paper_id, started_at=_now(), question_ids=ids)
    db.add(attempt)
    try:
        db.commit()
    except IntegrityError:  # vừa có lượt khác được tạo cho đề này
        db.rollback()
        raise busy from None
    return attempt


def get_attempt(db: Session, user: User, attempt_id: uuid.UUID, *, lock: bool = False) -> ExamAttempt:
    """Lượt của người khác → 404 như không tồn tại."""
    query = select(ExamAttempt).where(ExamAttempt.attempt_id == attempt_id, ExamAttempt.user_id == user.user_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    attempt = db.scalar(query)
    if attempt is None:
        raise AppError(404, "exam_attempt_not_found", "Không tìm thấy bài làm.")
    return attempt


def open_attempt(db: Session, user: User, attempt_id: uuid.UUID) -> ExamAttempt:
    """Mở một lượt để xem; lượt thi thử đã quá giờ thì được tự nộp trước."""
    _close_overdue(db, user)
    return get_attempt(db, user, attempt_id)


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
    """Thay toàn bộ câu trả lời đang lưu bằng `answers`; `submit` = nộp và chấm (được bỏ trống câu).
    Thi thử đã quá giờ (cả GRACE): không nhận câu trả lời mới, nộp bằng các câu đã lưu; lưu nháp lúc đó báo exam_time_up."""
    attempt = get_attempt(db, user, attempt_id, lock=True)
    if attempt.status != IN_PROGRESS:
        db.rollback()
        raise AppError(409, "exam_already_submitted", "Bài này đã được nộp.")
    qs = _attempt_questions(db, attempt)
    now = _now()
    if _overdue(attempt, now):
        _grade(db, attempt, qs, now)
        db.commit()
        if submit:
            return attempt
        raise AppError(409, "exam_time_up", "Đã hết giờ. Bài đã được nộp với các câu đã lưu.")
    attempt.answers = _clean_answers(qs, answers)
    if submit:
        _grade(db, attempt, qs, now)
    db.commit()
    return attempt


@lru_cache(maxsize=8)
def _lesson_index(language_code: str) -> dict[str, str]:
    """Tên chủ đề (bỏ dấu, chữ thường) → mã bài học, theo mã bài, tên gốc, chủ đề gốc và tên tiếng Việt của bài.
    Cột "Chủ đề" của đề do admin gõ tay: chỉ nối khi trùng hẳn một tên, không đoán."""
    index: dict[str, str] = {}
    for lesson in display_names.lessons(language_code):
        vi = display_names.lesson_name(language_code, lesson.document_id, lesson.title)
        names = [lesson.document_id, lesson.title, lesson.topic, vi]
        if plain_key(vi).startswith("thi "):  # "Thì quá khứ đơn": admin hay chỉ ghi "Quá khứ đơn"
            names.append(vi[4:])
        for name in names:
            index.setdefault(plain_key(name), lesson.document_id)
    return index


def lesson_for_topic(language_code: str, topic: str) -> dict:
    lesson_id = _lesson_index(language_code).get(plain_key(topic))
    return {"lesson_id": lesson_id, "lesson_name": display_names.lesson_name(language_code, lesson_id) if lesson_id else None}


def _result(qs: list[ExamQuestion], answers: dict[str, str], correct_ids: list[str], language_code: str) -> dict:
    correct = set(correct_ids)
    topics: dict[str, list[bool]] = {}
    for q in qs:
        if q.topic:
            topics.setdefault(q.topic, []).append(str(q.question_id) in correct)
    rows = [{"topic": t, "correct": sum(v), "total": len(v), "percent": round(100 * sum(v) / len(v), 1)} for t, v in topics.items()]
    return {
        "score": len(correct), "max_score": len(qs), "percent": round(100 * len(correct) / len(qs), 1) if qs else 0.0,
        "review_topics": [
            r | lesson_for_topic(language_code, r["topic"])
            for r in sorted((r for r in rows if r["percent"] < WEAK_PERCENT), key=lambda r: (r["percent"], -r["total"]))
        ],
        "review": [
            {"question_id": q.question_id, "position": q.position, "prompt": q.prompt, "options": q.options,
             "answer": answers.get(str(q.question_id)), "correct_answers": q.answers,
             "is_correct": str(q.question_id) in correct, "explanation": q.explanation, "topic": q.topic}
            for q in qs
        ],
    }


def _elapsed_seconds(attempt: ExamAttempt) -> int | None:
    """Từ lúc bắt đầu tới lúc nộp. Luyện tự do bỏ dở quá lâu thì không đo được (None)."""
    spent = attempt.completed_at - attempt.started_at
    if attempt.deadline_at is None and spent > MAX_UNTIMED_ELAPSED:
        return None
    return max(0, int(spent.total_seconds()))


def _previous(db: Session, attempt: ExamAttempt) -> dict | None:
    """Lần làm cả đề gần nhất TRƯỚC lượt này (cùng đề), để so điểm. Lượt làm lại câu chưa đúng không so.
    So theo lúc BẮT ĐẦU: mỗi đề chỉ có một lượt dở nên bắt đầu trước = làm trước; lúc nộp thì không dùng được vì lượt
    thi thử tự nộp ghi lùi về mốc hết giờ."""
    if attempt.question_ids is not None:
        return None
    prev = db.scalar(
        select(ExamAttempt).where(ExamAttempt.user_id == attempt.user_id, ExamAttempt.paper_id == attempt.paper_id,
                                  ExamAttempt.status == COMPLETED, ExamAttempt.question_ids.is_(None),
                                  ExamAttempt.attempt_id != attempt.attempt_id, ExamAttempt.started_at < attempt.started_at)
        .order_by(ExamAttempt.started_at.desc()).limit(1)
    )
    return {"score": prev.score, "max_score": prev.max_score, "completed_at": prev.completed_at} if prev else None


def attempt_view(db: Session, attempt: ExamAttempt) -> dict:
    """Đang làm: câu hỏi KHÔNG kèm đáp án, giải thích hay chủ đề; lựa chọn trắc nghiệm xáo riêng cho lượt này.
    Đã nộp: kết quả đầy đủ (lựa chọn theo thứ tự gốc của đề)."""
    paper = _paper(db, attempt.paper_id)
    qs = _attempt_questions(db, attempt)
    done = attempt.status == COMPLETED
    seed = str(attempt.attempt_id)
    return {
        "attempt_id": attempt.attempt_id, "paper_id": paper.paper_id, "title": paper.title, "level_code": paper.level_code,
        "duration_minutes": paper.duration_minutes, "status": attempt.status, "kind": _kind(attempt),
        "started_at": attempt.started_at, "completed_at": attempt.completed_at, "deadline_at": attempt.deadline_at,
        "server_now": _now(), "can_retry": paper.status == "published",
        "time_up": done and attempt.deadline_at is not None and attempt.completed_at >= attempt.deadline_at,
        "elapsed_seconds": _elapsed_seconds(attempt) if done else None,
        "previous": _previous(db, attempt) if done else None,
        "questions": None if done else [
            {"question_id": q.question_id, "position": q.position, "question_type": q.question_type, "prompt": q.prompt,
             "options": shuffled(q.options, f"{seed}:{q.question_id}") if q.question_type == "mcq" else q.options}
            for q in qs
        ],
        "answers": {} if done else attempt.answers,
        "result": _result(qs, attempt.answers, attempt.correct_ids, paper.language_code) if done else None,
    }


def history(db: Session, user: User, limit: int = 50) -> list[dict]:
    _close_overdue(db, user)
    rows = db.execute(
        select(ExamAttempt, ExamPaper).join(ExamPaper, ExamPaper.paper_id == ExamAttempt.paper_id)
        .where(ExamAttempt.user_id == user.user_id, ExamAttempt.status == COMPLETED)
        .order_by(ExamAttempt.completed_at.desc()).limit(limit)
    ).all()
    return [{"attempt_id": a.attempt_id, "paper_id": p.paper_id, "title": p.title, "level_code": p.level_code, "kind": _kind(a),
             "score": a.score, "max_score": a.max_score, "completed_at": a.completed_at} for a, p in rows]
