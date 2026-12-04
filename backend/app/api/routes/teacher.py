"""Tuần 13 (B2 — sau đăng ký, sản phẩm, KHÔNG thuộc thí nghiệm): giáo viên ảo bản chữ.

Cờ TEACHER_ENABLED=false → 404 `teacher_disabled`. CSRF áp tự động qua middleware cho mọi POST.
Chỉ chủ phiên truy cập được phiên của mình (phiên của người khác → 404, như chat).
"""
import uuid

from fastapi import APIRouter, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import LLM, CurrentUser, DbSession, Limits
from app.services import teacher as svc

router = APIRouter(prefix="/teacher", tags=["teacher"])


class TeacherSessionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario_id: str = Field(min_length=1, max_length=32)


class TeacherTurnIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # Rỗng = "Mình bí rồi" (giáo viên gợi ý bằng tiếng Việt). Giới hạn chặt kiểm trong service (422 message_too_long).
    content: str = Field(default="", max_length=2000)


@router.get("/scenarios")
def list_scenarios(user: CurrentUser, db: DbSession) -> dict:
    return svc.list_scenarios(db, user)


@router.post("/sessions", status_code=status.HTTP_201_CREATED)
def create_session(body: TeacherSessionIn, user: CurrentUser, db: DbSession, limits: Limits) -> dict:
    return svc.create_session(db, user, body.scenario_id, limits)


@router.get("/sessions/{session_id}")
def get_session(session_id: uuid.UUID, user: CurrentUser, db: DbSession) -> dict:
    return svc.get_session(db, user, session_id)


@router.post("/sessions/{session_id}/turn")
def send_turn(session_id: uuid.UUID, body: TeacherTurnIn, user: CurrentUser, db: DbSession, llm: LLM, limits: Limits) -> dict:
    return svc.send_turn(db, llm, user, session_id, body.content, limits)


@router.post("/sessions/{session_id}/end")
def end_session(session_id: uuid.UUID, user: CurrentUser, db: DbSession) -> dict:
    return svc.end_session(db, user, session_id)
