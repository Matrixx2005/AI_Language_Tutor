"""Bài tập (Tuần 5B). Owner check → 404; không bao giờ trả answer_key trước khi nộp; lỗi theo mã ổn định."""
import uuid
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query, status

from app.api.deps import CurrentUser, DbSession, Limits
from app.core.errors import AppError
from app.core.limits import log_rejection, rate_limit_error
from app.llm import get_llm_service
from app.llm.errors import LLMConfigError
from app.llm.service import LLMService
from app.schemas.exercise import (
    AdminExerciseRead,
    AnalysisErrorCreate,
    AnalysisErrorRead,
    AttemptCreate,
    AttemptRead,
    ExerciseRead,
    ReviewIn,
)
from app.learning.selection import REASONS
from app.services import ai_labels
from app.services import exercises as service
from app.services import learning

router = APIRouter(tags=["exercises"])

# Màn /lesson đếm 5 bài mỗi lượt; để dư cho lượt dài hơn sau này.
MAX_EXCLUDE = 20


def get_grader_llm() -> LLMService | None:
    """LLM để chấm bài dạng mở. Thiếu cấu hình → None: bài làm vẫn được lưu 'pending' (không mất)."""
    try:
        return get_llm_service()
    except LLMConfigError:
        return None


GraderLLM = Annotated[LLMService | None, Depends(get_grader_llm)]


@router.get("/exercises/next", response_model=ExerciseRead)
def next_exercise(user: CurrentUser, db: DbSession, topic: Annotated[str | None, Query(max_length=80)] = None,
                  type: Annotated[str | None, Query(max_length=32)] = None,  # noqa: A002
                  exclude: Annotated[list[uuid.UUID] | None, Query()] = None) -> ExerciseRead:
    """Bài tiếp theo (v2): bài đến hạn ôn → chủ đề yếu/lỗi gần đây → chủ đề mới cùng cấp → luyện thêm; kèm `reason`.

    `exclude` (lặp lại được, tối đa MAX_EXCLUDE): bài đã làm trong lượt học hiện tại, không chọn lại.
    Không còn bài nào khác → 404 exercise_not_available như khi hết bài."""
    if exclude and len(exclude) > MAX_EXCLUDE:
        raise AppError(422, "too_many_excluded", f"Chỉ loại trừ tối đa {MAX_EXCLUDE} bài mỗi lần.")
    exercise, code = learning.next_exercise_v2(db, user, topic, type, frozenset(str(e) for e in exclude or ()))
    return ExerciseRead(**service.public_exercise(exercise), reason={"code": code, "message": REASONS[code]})


@router.get("/exercises/history", response_model=list[AttemptRead])
def history(user: CurrentUser, db: DbSession) -> list[AttemptRead]:
    return [AttemptRead(**service.attempt_view(a, e)) for a, e in service.history(db, user)]


@router.get("/exercises/{exercise_id}", response_model=ExerciseRead)
def get_exercise(exercise_id: uuid.UUID, user: CurrentUser, db: DbSession) -> ExerciseRead:
    return ExerciseRead(**service.public_exercise(service.get_exercise(db, user, exercise_id)))


@router.post("/exercises/{exercise_id}/attempts", response_model=AttemptRead, status_code=status.HTTP_201_CREATED)
def submit(exercise_id: uuid.UUID, data: Annotated[AttemptCreate, Body()], user: CurrentUser, db: DbSession,
           limits: Limits, llm: GraderLLM) -> AttemptRead:
    """Nộp bài. mcq/cloze/reorder chấm bằng quy tắc. Bài cần AI chấm mà AI lỗi: bài làm vẫn được lưu (pending),
    API trả mã lỗi ổn định kèm details.attempt_id để gọi POST /exercises/attempts/{attempt_id}/regrade."""
    box_before = learning.review_box(db, user, exercise_id)
    attempt, ex = service.submit_attempt(db, llm, user, exercise_id, data.answer.model_dump(), limits)
    return AttemptRead(**service.attempt_view(attempt, ex), **learning.result_extras(db, user, attempt, ex, box_before))


@router.post("/exercises/attempts/{attempt_id}/regrade", response_model=AttemptRead)
def regrade(attempt_id: uuid.UUID, user: CurrentUser, db: DbSession, limits: Limits, llm: GraderLLM) -> AttemptRead:
    """Chấm lại bài 'pending'. Đã chấm thì trả nguyên kết quả (idempotent, không tốn lượt)."""
    attempt, ex = service.regrade(db, llm, user, attempt_id, limits)
    return AttemptRead(**service.attempt_view(attempt, ex), **learning.result_extras(db, user, attempt, ex, None))


@router.get("/review/due", response_model=list[ExerciseRead])
def review_due(user: CurrentUser, db: DbSession) -> list[ExerciseRead]:
    """Bài đến hạn ôn hôm nay (quá hạn lâu nhất trước; tối đa REVIEW_DAILY_CAP mỗi ngày). Làm bằng POST /exercises/{id}/attempts."""
    items = learning.due_reviews(db, user, user.profile.language_code if user.profile else "en")
    out = []
    for item in items:
        ex = db.get(service.Exercise, item.exercise_id)
        if ex is not None and ex.validation_status == "validated" and ex.review_status != "rejected_by_human":
            out.append(ExerciseRead(**service.public_exercise(ex), reason={"code": "review_due", "message": REASONS["review_due"]}))
    return out


@router.get("/review/summary")
def review_summary(user: CurrentUser, db: DbSession) -> dict:
    return learning.review_summary(db, user)


@router.get("/dashboard")
def dashboard(user: CurrentUser, db: DbSession) -> dict:
    """Chỉ dữ liệu của chính người dùng: chuỗi ngày, mục tiêu, hoạt động 14 ngày, độ chính xác (lần đầu), mastery, lỗi, ôn tập, sao."""
    return learning.dashboard(db, user)


@router.post("/learning/level-up")
def level_up(user: CurrentUser, db: DbSession) -> dict:
    """Người học xác nhận đề xuất lên cấp (chỉ khi đủ điều kiện; ngưỡng tạm thời)."""
    return {"current_level_code": learning.apply_level_up(db, user)}


@router.get("/errors/summary")
def error_summary(user: CurrentUser, db: DbSession) -> dict:
    """Tổng hợp 30 ngày: loại lỗi hay gặp, độ chính xác theo chủ đề/dạng, xu hướng 7/30 ngày, chủ đề nên luyện."""
    return service.error_summary(db, user)


ANALYSIS_ERROR_EXAMPLES = {
    "co_bai_hoc": {
        "summary": "Lưu lỗi mạo từ kèm bài học nguồn",
        "value": {"error_type": "article", "document_id": "gram-en-a1-articles-003"},
    },
    "khong_bai_hoc": {
        "summary": "Lưu lỗi không gắn bài học",
        "value": {"error_type": "tense_form", "document_id": None},
    },
}


@router.post(
    "/errors/from-analysis",
    response_model=AnalysisErrorRead,
    status_code=status.HTTP_201_CREATED,
)
def save_error_from_analysis(
    data: Annotated[AnalysisErrorCreate, Body(openapi_examples=ANALYSIS_ERROR_EXAMPLES)],
    user: CurrentUser,
    db: DbSession,
    limits: Limits,
) -> AnalysisErrorRead:
    """Tuần 9 (A5 + sửa nhanh 2): người học CHỦ ĐỘNG lưu lỗi từ phân tích chat vào sổ lỗi (`source='chat_analysis'`).

    - Chấp nhận `error_type` (≤ 64 ký tự, phải thuộc `error_taxonomy`) và `document_id` (tùy chọn, ≤ 80 ký tự, phải tồn tại trong corpus ngôn ngữ); thừa trường → 422.
    - Giới hạn tần suất theo người dùng (`CHAT_ANALYSIS_SAVE_PER_HOUR`, mặc định 30 lượt/giờ) → 429 `analysis_error_rate_limited`.
    """
    decision = limits.analysis_error_hour.hit(str(user.user_id))
    if not decision.allowed:
        log_rejection("analysis_error_hour", user_id=user.user_id, retry_after=decision.retry_after)
        raise rate_limit_error(
            429,
            "analysis_error_rate_limited",
            "Bạn đã lưu quá nhiều lỗi từ phân tích trong giờ này. Vui lòng thử lại sau.",
            decision.retry_after,
        )
    event = learning.save_error_from_chat_analysis(
        db, user, error_type=data.error_type, document_id=data.document_id
    )
    return AnalysisErrorRead(
        event_id=event.event_id,
        error_type=event.error_type,
        source=event.source,
        document_id=event.document_id,
        created_at=event.created_at,
    )


@router.get("/exercises/admin/queue", response_model=list[AdminExerciseRead], include_in_schema=False)
def admin_queue(user: CurrentUser, db: DbSession, review_status: Annotated[str | None, Query(max_length=24)] = None) -> list[AdminExerciseRead]:
    service.require_admin(user)
    return _admin_read(db, service.review_queue(db, review_status))


@router.post("/exercises/admin/{exercise_id}/review", response_model=AdminExerciseRead, include_in_schema=False)
def admin_review(exercise_id: uuid.UUID, data: Annotated[ReviewIn, Body()], user: CurrentUser, db: DbSession) -> AdminExerciseRead:
    service.require_admin(user)
    # Người duyệt lấy từ tài khoản đăng nhập (không tin giá trị client gửi).
    return _admin_read(db, [service.review(db, exercise_id, data.decision, user.email, data.edits)])[0]


def _admin_read(db, exercises) -> list[AdminExerciseRead]:
    """Chỉ gọi sau require_admin: kèm nhãn Jev và cờ "Jev không đồng ý" (bước 7, sau đăng ký)."""
    info = ai_labels.exercise_review_info(db, exercises)
    return [AdminExerciseRead.model_validate({**AdminExerciseRead.model_validate(e).model_dump(), **info.get(e.exercise_id, {})})
            for e in exercises]
