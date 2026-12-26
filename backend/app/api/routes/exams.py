"""Đề luyện. Admin (EXERCISE_ADMIN_ENABLED + EXERCISE_ADMIN_EMAILS, ngược lại 404) và mọi người học (mọi nhóm tuổi, mọi trình độ). 0 LLM."""
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import ValidationError

from app.api.deps import CurrentUser, DbSession, Limits
from app.core.errors import AppError
from app.core.limits import log_rejection, rate_limit_error
from app.exams import word
from app.exams.questions import QuestionDraft
from app.exams.workbook import MAX_FILE_BYTES, template
from app.models import User
from app.schemas.exam import (
    ExamAnswersIn,
    ExamAttemptRead,
    ExamHistoryItem,
    ExamPaperAdmin,
    ExamPaperAdminDetail,
    ExamPaperDraftIn,
    ExamPaperRead,
    ExamPaperUpdate,
    ExamQuestionIn,
    ExamResult,
    ExamStatusIn,
    ExamWordIn,
    ExamWordPreview,
)
from app.services import exams as service
from app.services.exercises import require_admin

router = APIRouter(prefix="/exams", tags=["exams"])
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MAX_WORD_BODY = 2 * word.MAX_WORD_BYTES * 4 // 3 + 64 * 1024  # đề + file đáp án dạng base64


def _admin(user: CurrentUser) -> User:
    require_admin(user)
    return user


def _learner(user: CurrentUser, limits: Limits) -> User:
    decision = limits.exam_minute.hit(str(user.user_id))
    if not decision.allowed:
        log_rejection("exam_minute", user_id=user.user_id, retry_after=decision.retry_after)
        raise rate_limit_error(429, "exam_rate_limited", "Bạn thao tác hơi nhanh, đợi một chút nhé.", decision.retry_after)
    return user


Admin = Annotated[User, Depends(_admin)]
Learner = Annotated[User, Depends(_learner)]


async def _read_body(request: Request, limit: int, message: str) -> bytes:
    """Đọc thân yêu cầu, dừng ngay khi quá cỡ (không cần python-multipart)."""
    content = bytearray()
    async for chunk in request.stream():
        content += chunk
        if len(content) > limit:
            raise AppError(413, "exam_file_invalid", message)
    return bytes(content)


async def _upload(request: Request, _: Admin) -> bytes:
    return await _read_body(request, MAX_FILE_BYTES, "File lớn hơn 2 MB.")


async def _word_upload(request: Request, _: Admin) -> ExamWordIn:
    body = await _read_body(request, MAX_WORD_BODY, f"File Word lớn hơn {word.MAX_WORD_BYTES // 1024 // 1024} MB.")
    try:
        return ExamWordIn.model_validate_json(body)
    except ValidationError:
        raise AppError(422, "exam_file_invalid", "Dữ liệu gửi lên không đúng dạng.") from None


# ---------- Admin ----------


@router.get("/admin/template", include_in_schema=False)
def admin_template(_: Admin) -> Response:
    return Response(template(), media_type=XLSX, headers={"Content-Disposition": 'attachment; filename="mau_de_luyen.xlsx"'})


@router.get("/admin/word/template", include_in_schema=False)
def admin_word_template(_: Admin) -> Response:
    return Response(word.template(), media_type=DOCX, headers={"Content-Disposition": 'attachment; filename="mau_de_luyen.docx"'})


@router.post("/admin/word/preview", response_model=ExamWordPreview, include_in_schema=False)
def admin_word_preview(data: Annotated[ExamWordIn, Depends(_word_upload)]):
    return service.read_word(data.file, key_text=data.key_text, key_file=data.key_file, copy_passages=data.copy_passages)


@router.post("/admin/word/papers", response_model=ExamPaperAdminDetail, status_code=201, include_in_schema=False)
def admin_word_save(data: ExamPaperDraftIn, admin: Admin, db: DbSession):
    drafts = [QuestionDraft(**q.model_dump()) for q in data.questions]
    paper = service.create_paper(db, admin, drafts, **data.model_dump(exclude={"questions"}))
    return service.admin_detail(db, paper.paper_id)


@router.get("/admin/papers", response_model=list[ExamPaperAdmin], include_in_schema=False)
def admin_papers(_: Admin, db: DbSession):
    return service.admin_list(db)


@router.post("/admin/papers", response_model=ExamPaperAdminDetail, status_code=201, include_in_schema=False)
def admin_import(
    admin: Admin,
    db: DbSession,
    content: Annotated[bytes, Depends(_upload)],
    title: Annotated[str, Query(min_length=1, max_length=200)],
    level_code: Annotated[str, Query(max_length=16)],
    source: Annotated[str, Query(max_length=300)] = "",
    duration_minutes: Annotated[int | None, Query(ge=1, le=300)] = None,
):
    paper = service.import_paper(db, admin, content, title=title, level_code=level_code, source=source, duration_minutes=duration_minutes)
    return service.admin_detail(db, paper.paper_id)


@router.get("/admin/papers/{paper_id}", response_model=ExamPaperAdminDetail, include_in_schema=False)
def admin_paper(paper_id: uuid.UUID, _: Admin, db: DbSession):
    return service.admin_detail(db, paper_id)


@router.patch("/admin/papers/{paper_id}", response_model=ExamPaperAdminDetail, include_in_schema=False)
def admin_update(paper_id: uuid.UUID, data: ExamPaperUpdate, _: Admin, db: DbSession):
    service.update_paper(db, paper_id, data.model_dump(exclude_unset=True))
    return service.admin_detail(db, paper_id)


@router.delete("/admin/papers/{paper_id}", status_code=204, include_in_schema=False)
def admin_delete(paper_id: uuid.UUID, _: Admin, db: DbSession) -> None:
    service.delete_paper(db, paper_id)


@router.post("/admin/papers/{paper_id}/status", response_model=ExamPaperAdminDetail, include_in_schema=False)
def admin_status(paper_id: uuid.UUID, data: ExamStatusIn, admin: Admin, db: DbSession):
    service.change_status(db, admin, paper_id, data.action)
    return service.admin_detail(db, paper_id)


@router.post("/admin/papers/{paper_id}/versions", response_model=ExamPaperAdminDetail, status_code=201, include_in_schema=False)
def admin_new_version(paper_id: uuid.UUID, admin: Admin, db: DbSession):
    return service.admin_detail(db, service.new_version(db, admin, paper_id))


@router.post("/admin/papers/{paper_id}/try", response_model=ExamResult, include_in_schema=False)
def admin_try(paper_id: uuid.UUID, data: ExamAnswersIn, _: Admin, db: DbSession):
    return service.try_paper(db, paper_id, data.answers)


@router.post("/admin/papers/{paper_id}/questions", response_model=ExamPaperAdminDetail, status_code=201, include_in_schema=False)
def admin_add_question(paper_id: uuid.UUID, data: ExamQuestionIn, _: Admin, db: DbSession):
    service.save_question(db, paper_id, None, QuestionDraft(**data.model_dump()))
    return service.admin_detail(db, paper_id)


@router.patch("/admin/papers/{paper_id}/questions/{question_id}", response_model=ExamPaperAdminDetail, include_in_schema=False)
def admin_edit_question(paper_id: uuid.UUID, question_id: uuid.UUID, data: ExamQuestionIn, _: Admin, db: DbSession):
    service.save_question(db, paper_id, question_id, QuestionDraft(**data.model_dump()))
    return service.admin_detail(db, paper_id)


@router.delete("/admin/papers/{paper_id}/questions/{question_id}", status_code=204, include_in_schema=False)
def admin_delete_question(paper_id: uuid.UUID, question_id: uuid.UUID, _: Admin, db: DbSession) -> None:
    service.delete_question(db, paper_id, question_id)


# ---------- Người học ----------


@router.get("/papers", response_model=list[ExamPaperRead])
def papers(user: Learner, db: DbSession):
    return service.list_papers(db, user)


@router.post("/papers/{paper_id}/attempts", response_model=ExamAttemptRead, status_code=201)
def start(paper_id: uuid.UUID, user: Learner, db: DbSession, response: Response, timed: bool = False):
    """`timed=true`: thi thử có giờ theo số phút của đề. Đang có lượt dở thì trả lượt đó (200)."""
    attempt, created = service.start_attempt(db, user, paper_id, timed=timed)
    if not created:
        response.status_code = 200
    return service.attempt_view(db, attempt)


@router.get("/attempts", response_model=list[ExamHistoryItem])
def attempts(user: Learner, db: DbSession):
    return service.history(db, user)


@router.get("/attempts/{attempt_id}", response_model=ExamAttemptRead)
def attempt_detail(attempt_id: uuid.UUID, user: Learner, db: DbSession):
    return service.attempt_view(db, service.open_attempt(db, user, attempt_id))


@router.post("/attempts/{attempt_id}/retry-incorrect", response_model=ExamAttemptRead, status_code=201)
def retry_incorrect(attempt_id: uuid.UUID, user: Learner, db: DbSession):
    """Lượt mới chỉ gồm các câu chưa đúng của lượt đã nộp `attempt_id`."""
    return service.attempt_view(db, service.retry_incorrect(db, user, attempt_id))


@router.patch("/attempts/{attempt_id}/answers", status_code=204)
def save(attempt_id: uuid.UUID, data: ExamAnswersIn, user: Learner, db: DbSession) -> None:
    service.save_answers(db, user, attempt_id, data.answers, submit=False)


@router.post("/attempts/{attempt_id}/submit", response_model=ExamAttemptRead)
def submit(attempt_id: uuid.UUID, data: ExamAnswersIn, user: Learner, db: DbSession):
    return service.attempt_view(db, service.save_answers(db, user, attempt_id, data.answers, submit=True))
