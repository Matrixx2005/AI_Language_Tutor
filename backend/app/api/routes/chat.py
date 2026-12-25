import uuid
from typing import Annotated

from fastapi import APIRouter, Body, Query, status

from app.api.deps import LLM, CurrentUser, DbSession, Limits, RetrieverFor
from app.core.config import get_settings
from app.learning.display_names import lesson_name
from app.retrieval.service import RAG_MODES
from app.schemas.chat import (
    ChatMessageCreate,
    ChatMessageRead,
    ChatQuotaQuery,
    ChatQuotaRead,
    ChatSessionRead,
    ChatTurnRead,
    RagConfigRead,
)
from app.services import chat as chat_service

# Mọi route đều lọc theo người dùng hiện tại; phiên của người khác → 404 (không phải 403).
router = APIRouter(prefix="/chat", tags=["chat"])

MESSAGE_EXAMPLES = {
    "a_an": {"summary": "Hỏi về a/an", "value": {"content": "Khi nào dùng 'a' và khi nào dùng 'an'?"}},
    "thi": {"summary": "Hỏi về thì", "value": {"content": "Present perfect khác past simple thế nào?"}},
}



def _read(row, user) -> ChatMessageRead:
    """Tin nhắn cho giao diện. Nguồn lưu tên bài gốc trong DB nên đổi tên lúc đọc: tin cũ cũng hiện đúng."""
    message = ChatMessageRead.model_validate(row)
    language_code = user.profile.language_code if user.profile else "en"
    for source in message.sources or []:
        source.title = lesson_name(language_code, source.document_id, source.title)
    return message


@router.get("/rag-config", response_model=RagConfigRead)
def rag_config(user: CurrentUser) -> RagConfigRead:
    """Chế độ trả lời mặc định của máy chủ và các chế độ được chọn (để giao diện hiển thị)."""
    settings = get_settings()
    return RagConfigRead(
        default_mode=settings.rag_mode,
        modes=list(RAG_MODES),
        top_k=settings.rag_top_k,
        show_picker=settings.rag_mode_picker,
    )


@router.get("/quota", response_model=ChatQuotaRead)
def quota(_: Annotated[ChatQuotaQuery, Query()], user: CurrentUser, db: DbSession) -> ChatQuotaRead:
    """Số lượt hỏi gia sư còn lại hôm nay của chính mình (chỉ đọc, không gọi AI)."""
    return chat_service.read_quota(db, user)


@router.post("/sessions", status_code=status.HTTP_201_CREATED, response_model=ChatSessionRead)
def create_session(user: CurrentUser, db: DbSession) -> ChatSessionRead:
    """Tạo cuộc trò chuyện mới theo ngôn ngữ và trình độ hiện tại trong hồ sơ."""
    return ChatSessionRead.model_validate(chat_service.create_session(db, user))


@router.get("/sessions", response_model=list[ChatSessionRead])
def list_sessions(user: CurrentUser, db: DbSession) -> list[ChatSessionRead]:
    """50 cuộc trò chuyện gần nhất của chính mình."""
    return [ChatSessionRead.model_validate(chat) for chat in chat_service.list_sessions(db, user)]


@router.get("/sessions/{session_id}/messages", response_model=list[ChatMessageRead])
def list_messages(session_id: uuid.UUID, user: CurrentUser, db: DbSession) -> list[ChatMessageRead]:
    """Lịch sử theo thứ tự thời gian, gồm cả lượt lỗi (status='error')."""
    return [_read(row, user) for row in chat_service.list_messages(db, user, session_id)]


@router.post("/sessions/{session_id}/messages", response_model=ChatTurnRead)
def send_message(
    session_id: uuid.UUID,
    data: Annotated[ChatMessageCreate, Body(openapi_examples=MESSAGE_EXAMPLES)],
    user: CurrentUser,
    db: DbSession,
    llm: LLM,
    limits: Limits,
    retriever_for: RetrieverFor,
) -> ChatTurnRead:
    """Gửi tin và nhận trả lời (không streaming). Khi AI lỗi: tin của bạn vẫn được lưu, API trả mã lỗi
    ổn định (`llm_timeout`, `llm_rate_limited`, ...) và lịch sử có một dòng trả lời `status='error'`."""
    user_row, assistant_row = chat_service.send_message(
        db, llm, user, session_id, data.content, limits, rag_mode=data.rag_mode, retriever_for=retriever_for,
        attempt_id=data.attempt_id, tutor_mode=data.tutor_mode,
    )
    assistant = _read(assistant_row, user)
    return ChatTurnRead(
        user_message=_read(user_row, user),
        assistant_message=assistant,
        has_citations=any(s.cited for s in assistant.sources or []),
        pii_redacted=bool(getattr(assistant_row, "_pii_redacted", False)),
        output_filtered=bool(getattr(assistant_row, "_output_filtered", False)),
        tutor_mode=str(getattr(assistant_row, "_tutor_mode", "explain")),
        analysis=getattr(assistant_row, "_analysis", None),
        analysis_unstructured=bool(getattr(assistant_row, "_analysis_unstructured", False)),
        vocab_examples=getattr(assistant_row, "_vocab_examples", None),
        vocab_word=getattr(assistant_row, "_vocab_word", None),
    )
