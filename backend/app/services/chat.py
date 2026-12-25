"""Nghiệp vụ chat với gia sư AI (baseline LLM-only, chưa RAG).

Chính sách khi LLM lỗi (quyết định Tuần 3, mục 5): tin người dùng đã được lưu TRƯỚC khi gọi LLM;
nếu LLM lỗi thì lưu thêm một dòng trợ lý `status='error'` kèm mã lỗi chuẩn hóa. Dòng lỗi và tin
người dùng tương ứng không được gửi lại cho LLM (xem chat_history.build_history).
Log chỉ ghi metadata (độ dài, độ trễ, token, mã lỗi) — không ghi nội dung tin nhắn.
"""
from __future__ import annotations

import logging
import re
import uuid

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core import limits as limits_module
from app.core.languages import get_language_config
from app.core.limits import (
    AppLimits,
    llm_cooldown_seconds,
    local_day_bounds,
    log_rejection,
    rate_limit_error,
    seconds_until_local_midnight,
)
from app.core.prompts import render_prompt
from app.i18n import TUTOR_ENGLISH, llm_note, localize
from app.llm.errors import LLMError
from app.llm.safety import filter_output, make_session_canary, redact_pii, redact_pii_checked, should_regenerate
from app.llm.service import LLMService
from app.llm.tutor_v2 import (
    ANALYZE_FALLBACK_VI,
    ANALYZE_MAX_CHARS,
    ANALYZE_MAX_SENTENCES,
    detect_tutor_mode,
    looks_like_raw_json,
    parse_and_validate_analysis,
    render_analysis_plain_text,
    split_sentences_for_analysis,
)
from app.llm.types import ChatMessage, LLMRequest, LLMResult
from app.models import ChatMessageRow, ChatSession, User
from app.llm.usage import TrackedLLM, llm_calls_between
from app.retrieval.auto import AutoChoice, choose_rag_mode
from app.retrieval.citations import check_citations, format_context
from app.retrieval.corpus import load_lessons
from app.retrieval.extended import format_vocab_data_block, lookup_vocab_support
from app.schemas.chat import ChatQuotaRead
from app.services import learning, tutor_pilot
from app.retrieval.confidence import dense_top_score
from app.retrieval.hybrid import HybridRetriever
from app.retrieval.jev import JevError, get_lesson_picker
from app.retrieval.rewrite import LLMRewriter, branch_queries
from app.retrieval.types import RetrievalError, RetrievedDoc
from app.services.chat_history import StoredMessage, build_history

logger = logging.getLogger("app.chat")

INTERNAL_ERROR = "internal_error"
SERVICE_BUSY_MESSAGE = "Hệ thống đang bận. Vui lòng thử lại sau ít phút."
# Tiền tố model_id cho câu trả lời của nhà cung cấp không tốn hạn mức (LLM_PROVIDER=fake).
FAKE_MODEL_PREFIX = "fake:"
HISTORY_SCAN_LIMIT = 200  # số tin gần nhất đọc từ DB để dựng lịch sử (đủ cho 50 lượt kể cả lỗi)
TITLE_LENGTH = 60

# Mã lỗi LLM chuẩn hóa → HTTP + thông điệp tiếng Việt. Không lộ chi tiết nhà cung cấp.
_LLM_ERROR_HTTP: dict[str, tuple[int, str]] = {
    "llm_rate_limited": (429, "Gia sư AI đang quá tải. Vui lòng thử lại sau ít phút."),
    "llm_quota_exhausted": (429, "Gia sư AI đã hết lượt dùng trong hôm nay. Vui lòng thử lại sau."),
    "llm_timeout": (504, "Gia sư AI phản hồi quá lâu. Vui lòng thử lại."),
    "llm_provider_error": (502, "Gia sư AI tạm thời không phản hồi. Vui lòng thử lại."),
    "llm_invalid_response": (502, "Gia sư AI trả lời không hợp lệ. Vui lòng thử lại."),
    "llm_content_blocked": (422, "Nội dung này không thể xử lý. Hãy diễn đạt câu hỏi theo cách khác."),
    "llm_not_configured": (503, "Gia sư AI chưa được cấu hình trên máy chủ."),
}


def llm_error_to_app_error(error: LLMError) -> AppError:
    status, message = _LLM_ERROR_HTTP.get(error.code, (502, "Gia sư AI gặp lỗi. Vui lòng thử lại."))
    headers = None
    if status == 429 and error.retry_after is not None:
        headers = {"Retry-After": str(max(1, round(error.retry_after)))}
    return AppError(status, error.code, message, headers=headers)


def _session_not_found() -> AppError:
    # 404 cho cả "không tồn tại" lẫn "của người khác": không xác nhận phiên của người khác tồn tại.
    return AppError(404, "chat_session_not_found", "Không tìm thấy cuộc trò chuyện.")


def get_own_session(db: Session, user: User, session_id: uuid.UUID) -> ChatSession:
    chat = db.scalar(
        select(ChatSession).where(ChatSession.session_id == session_id, ChatSession.user_id == user.user_id)
    )
    if chat is None:
        raise _session_not_found()
    return chat


def create_session(db: Session, user: User) -> ChatSession:
    profile = user.profile
    if profile is None:
        raise AppError(404, "profile_not_found", "Không tìm thấy hồ sơ học tập.")
    chat = ChatSession(
        user_id=user.user_id,
        language_code=profile.language_code,
        level_code=profile.current_level_code,
        retrieval_mode="llm_only",
    )
    db.add(chat)
    db.commit()
    db.refresh(chat)
    return chat


def list_sessions(db: Session, user: User, limit: int = 50) -> list[ChatSession]:
    return list(
        db.scalars(
            select(ChatSession)
            .where(ChatSession.user_id == user.user_id)
            .order_by(ChatSession.updated_at.desc(), ChatSession.created_at.desc())
            .limit(limit)
        )
    )


def list_messages(db: Session, user: User, session_id: uuid.UUID, limit: int = 500) -> list[ChatMessageRow]:
    """`limit` tin MỚI NHẤT, trả theo thứ tự thời gian tăng dần (phiên dài không mất tin mới)."""
    get_own_session(db, user, session_id)
    newest_first = db.scalars(
        select(ChatMessageRow)
        .where(ChatMessageRow.session_id == session_id)
        .order_by(ChatMessageRow.created_at.desc(), ChatMessageRow.message_id.desc())
        .limit(limit)
    ).all()
    return list(reversed(newest_first))


def _recent_messages(db: Session, session_id: uuid.UUID) -> list[StoredMessage]:
    rows = db.execute(
        select(ChatMessageRow.role, ChatMessageRow.content, ChatMessageRow.status)
        .where(ChatMessageRow.session_id == session_id)
        .order_by(ChatMessageRow.created_at.desc(), ChatMessageRow.message_id.desc())
        .limit(HISTORY_SCAN_LIMIT)
    ).all()
    return [StoredMessage(role, content, status) for role, content, status in reversed(rows)]


def select_tutor_prompt_name(
    *,
    prompt_version: str = "v1",
    age_group: str = "adult",
    has_rag_docs: bool = False,
    is_eval: bool = False,
) -> str:
    """Chọn tên file prompt gia sư thuần túy (0 LLM). Eval và mặc định v1 luôn dùng prompt gốc đóng băng."""
    if is_eval or prompt_version != "product_v2":
        return "tutor_rag" if has_rag_docs else "tutor"
    if age_group == "child":
        return "tutor_child_product_v2"
    return "tutor_product_v2"


def _system_prompt(
    language_code: str,
    level_code: str,
    docs: list[RetrievedDoc] | None = None,
    *,
    prompt_version: str = "v1",
    age_group: str = "adult",
    is_eval: bool = False,
) -> str:
    language = get_language_config(language_code)
    level = next((lv for lv in language.levels if lv.code == level_code), None)
    level_name = level.display_name_vi if level else level_code
    has_rag_docs = docs is not None
    prompt_name = select_tutor_prompt_name(
        prompt_version=prompt_version,
        age_group=age_group,
        has_rag_docs=has_rag_docs,
        is_eval=is_eval,
    )
    if prompt_name == "tutor":
        return render_prompt(language_code, "tutor", level_code=level_code, level_name=level_name)
    if prompt_name == "tutor_rag":
        # Ngữ cảnh truy xuất là DỮ LIỆU trong khối phân cách; nội dung người dùng vẫn chỉ ở danh sách tin.
        return render_prompt(language_code, "tutor_rag", level_code=level_code, level_name=level_name,
                             context=format_context(docs or []))
    context_block = f"\n<<<TAI_LIEU>>>\n{format_context(docs)}\n<<<HET_TAI_LIEU>>>" if docs else ""
    return render_prompt(
        language_code,
        prompt_name,
        level_code=level_code,
        level_name=level_name,
        context_block=context_block,
    )


def _low_confidence_prompt(language_code: str, level_code: str) -> str:
    language = get_language_config(language_code)
    level = next((lv for lv in language.levels if lv.code == level_code), None)
    return render_prompt(language_code, "tutor_low_confidence", level_code=level_code,
                         level_name=level.display_name_vi if level else level_code)


_V2_PROMPT_NAMES: dict[str, str] = {
    "analyze_text": "tutor_v2_analyze",
    "vocab": "tutor_v2_vocab",
    "compare": "tutor_v2_compare",
    "check_translation": "tutor_v2_translation",
    "explain_attempt": "tutor_v2_attempt",
}


def _system_prompt_v2(
    tutor_mode: str,
    language_code: str,
    level_code: str,
    docs: list[RetrievedDoc] | None = None,
    *,
    vocab_block: str = "",
) -> str:
    """Tuần 9 (A1–A4): prompt riêng cho các chế độ mới; KHÔNG sửa prompt đóng băng Tuần 7."""
    language = get_language_config(language_code)
    level = next((lv for lv in language.levels if lv.code == level_code), None)
    level_name = level.display_name_vi if level else level_code
    context_block = f"\n<<<TAI_LIEU>>>\n{format_context(docs)}\n<<<HET_TAI_LIEU>>>" if docs else ""
    prompt_name = _V2_PROMPT_NAMES[tutor_mode]
    kwargs: dict[str, str] = {
        "level_code": level_code,
        "level_name": level_name,
        "context_block": context_block,
    }
    if tutor_mode == "analyze_text":
        kwargs["allowed_error_types"] = ", ".join(language.error_type_ids)
    elif tutor_mode == "vocab":
        kwargs["vocab_block"] = vocab_block
    return render_prompt(language_code, prompt_name, **kwargs)


def resolve_tutor_mode(
    requested: str | None,
    content: str,
    *,
    has_attempt: bool,
    tutor_v2_enabled: bool,
) -> str:
    """Quyết định chế độ gia sư hiệu lực. Mặc định 'explain' = giữ nguyên hành vi Tuần 7."""
    if not tutor_v2_enabled:
        return "explain"
    if requested is None:
        return "explain_attempt" if has_attempt else "explain"
    if requested == "auto":
        return detect_tutor_mode(content, has_attempt=has_attempt)
    return requested


ATTEMPT_FIELD_MAX = 300


def _own_graded_attempt(db: Session, user: User, attempt_id: uuid.UUID):
    """Bài làm của CHÍNH người hỏi (khác → 404) và đã chấm xong (pending → 409, để không lộ đáp án sớm)."""
    from app.models import Exercise
    from app.services.exercises import get_own_attempt

    attempt = get_own_attempt(db, user, attempt_id)
    if attempt.grading_status != "graded":
        raise AppError(409, "attempt_not_graded", "Bài làm chưa được chấm xong nên chưa thể giải thích.")
    return attempt, db.get(Exercise, attempt.exercise_id)


def _attempt_context(attempt, ex) -> tuple[str, list[RetrievedDoc]]:
    from app.services.exercises import solution

    def clean(value: object) -> str:
        text = " ".join(str(value or "").split()).replace("<<<", "").replace(">>>", "")
        return text[:ATTEMPT_FIELD_MAX]

    p = ex.prompt_payload or {}
    task = p.get("question") or p.get("sentence") or " / ".join(p.get("tokens") or []) or p.get("source_vi") or ""
    if p.get("options"):
        task = f"{task} (options: {' / '.join(p['options'])})"
    sol = solution(ex)
    text = render_prompt(ex.language_code, "attempt_context", exercise_type=ex.exercise_type, task=clean(task),
                         answer=clean((attempt.answer or {}).get("text")), correct=clean(" | ".join(sol["correct_answers"])),
                         result="correct" if attempt.is_correct else "incorrect", lesson_title=clean(sol["source"]["title"]))
    docs = []
    lesson = next((x for x in load_lessons(ex.language_code) if x.document_id == ex.document_id), None)
    if lesson is not None:
        docs = [RetrievedDoc(document_id=lesson.document_id, title=lesson.title, level=lesson.level, score=1.0, text=lesson.content,
                             rank=1, chunk_id=f"{lesson.document_id}#1")]
    return text, docs


_CITATION_MARK = re.compile(r"\s?\[\d{1,2}(?:\s*,\s*\d{1,2})*\](?!\()")


def _strip_history_citations(history: tuple[ChatMessage, ...]) -> tuple[ChatMessage, ...]:
    """[n] ở các lượt trước trỏ tới ngữ cảnh CŨ: bỏ khi gửi lại cho LLM để không bị dùng nhầm số."""
    return tuple(
        ChatMessage(m.role, _CITATION_MARK.sub("", m.content)) if m.role == "assistant" else m for m in history
    )


def send_message(
    db: Session,
    llm: LLMService,
    user: User,
    session_id: uuid.UUID,
    content: str,
    limits: AppLimits | None = None,
    *,
    rag_mode: str | None = None,
    retriever_for=None,
    attempt_id: uuid.UUID | None = None,
    tutor_mode: str | None = None,
) -> tuple[ChatMessageRow, ChatMessageRow]:
    """Thứ tự kiểm tra (Buổi 4): chủ sở hữu (404) → độ dài (422) → đồng thời (409) → giới hạn
    phút/ngày theo người dùng → ngưỡng toàn hệ thống → lưu tin → gọi LLM.
    Bị từ chối vì giới hạn: KHÔNG lưu tin, KHÔNG gọi LLM. `limits=None` chỉ dùng trong test nội bộ."""
    settings = get_settings()
    chat = get_own_session(db, user, session_id)
    if len(content) > settings.chat_max_message_chars:
        raise AppError(
            422, "message_too_long", f"Tin nhắn dài tối đa {settings.chat_max_message_chars} ký tự."
        )
    effective_tutor_mode = resolve_tutor_mode(
        tutor_mode, content, has_attempt=attempt_id is not None, tutor_v2_enabled=settings.tutor_v2_enabled
    )
    if effective_tutor_mode == "explain_attempt" and attempt_id is None:
        raise AppError(422, "attempt_id_required", "Chế độ giải thích bài làm cần chọn một bài làm đã chấm.")
    if effective_tutor_mode == "analyze_text":
        if len(content) > ANALYZE_MAX_CHARS:
            raise AppError(
                422, "analyze_text_too_long", f"Đoạn văn phân tích dài tối đa {ANALYZE_MAX_CHARS} ký tự."
            )
        if len(split_sentences_for_analysis(content)) > ANALYZE_MAX_SENTENCES:
            raise AppError(
                422, "analyze_text_too_many_sentences", f"Mỗi lần phân tích tối đa {ANALYZE_MAX_SENTENCES} câu."
            )
    choice = AutoChoice(rag_mode or settings.rag_mode)
    if rag_mode is None and settings.rag_auto and settings.rag_mode != "llm_only":
        choice = choose_rag_mode(effective_tutor_mode, content)
    rag = _RagRequest(choice.mode, retriever_for, llm, tutor_mode=effective_tutor_mode, min_score=choice.min_score,
                      ask_jev=choice.ask_jev and settings.llm_provider.strip().lower() != "fake")
    if attempt_id is not None:  # C5/A4: "giải thích lỗi của tớ" — kiểm tra quyền TRƯỚC mọi giới hạn/ghi DB
        rag.attempt = _own_graded_attempt(db, user, attempt_id)
    if limits is None:
        return _process_turn(db, llm, user, chat, content, settings, None, rag)

    user_key = str(user.user_id)
    if not limits.chat_in_flight.acquire(user_key, settings.chat_max_concurrent_per_user):
        log_rejection("chat_busy", user_id=user.user_id)
        raise AppError(409, "chat_busy", "Gia sư AI đang trả lời tin trước của bạn. Vui lòng đợi.")
    try:  # khóa "đang xử lý" LUÔN được nhả, kể cả khi bị từ chối, LLM lỗi hay exception lạ
        _enforce_limits(db, user, limits, settings, consumes_quota=_consumes_quota(llm))
        return _process_turn(db, llm, user, chat, content, settings, limits, rag)
    finally:
        limits.chat_in_flight.release(user_key)


def _consumes_quota(llm) -> bool:
    return getattr(llm, "consumes_quota", True)


def _enforce_limits(db: Session, user: User, limits: AppLimits, settings, *, consumes_quota: bool = True) -> None:
    """Giới hạn phút mỗi người và khóa đồng thời áp dụng cả khi LLM_PROVIDER=fake (chống spam).
    Giới hạn ngày không tính lượt `fake:`; ngưỡng toàn hệ thống/tạm khóa chỉ áp dụng khi gọi LLM thật."""
    user_key = str(user.user_id)
    minute = limits.chat_user_minute.check(user_key)
    if not minute.allowed:
        log_rejection("chat_user_minute", user_id=user.user_id, retry_after=minute.retry_after)
        raise rate_limit_error(429, "chat_rate_limited", "Bạn đang gửi tin hơi nhanh. Vui lòng đợi một chút.", minute.retry_after)

    now = limits_module.utcnow()
    start, end = local_day_bounds(now, settings.user_timezone)
    until_midnight = seconds_until_local_midnight(now, settings.user_timezone)
    if settings.chat_user_per_day and _user_messages_today(db, user.user_id, start, end) >= settings.chat_user_per_day:
        log_rejection("chat_user_day", user_id=user.user_id, retry_after=until_midnight)
        raise rate_limit_error(
            429, "chat_daily_limit_reached",
            "Bạn đã dùng hết lượt hỏi gia sư AI hôm nay. Hãy quay lại vào ngày mai.", until_midnight,
        )

    if not consumes_quota:  # câu trả lời giả lập: không tốn hạn mức nhà cung cấp
        limits.chat_user_minute.record(user_key)
        return

    cooldown = limits.llm_cooldown.remaining()
    if cooldown > 0:
        log_rejection("llm_cooldown", user_id=user.user_id, retry_after=cooldown)
        raise rate_limit_error(429, "service_busy", SERVICE_BUSY_MESSAGE, cooldown)
    # Tuần 6A (C0.1): đếm MỌI lời gọi LLM thật (chat, chấm bài, sinh bài, rewrite) từ bảng llm_usage.
    if settings.llm_global_per_day and llm_calls_between(db, start, end) >= settings.llm_global_per_day:
        log_rejection("llm_global_day", user_id=user.user_id, retry_after=until_midnight)
        raise rate_limit_error(429, "service_busy", SERVICE_BUSY_MESSAGE, until_midnight)
    global_minute = limits.llm_global_minute.hit("llm")
    if not global_minute.allowed:
        log_rejection("llm_global_minute", user_id=user.user_id, retry_after=global_minute.retry_after)
        raise rate_limit_error(429, "service_busy", SERVICE_BUSY_MESSAGE, global_minute.retry_after)

    limits.chat_user_minute.record(user_key)  # chỉ tính lượt khi mọi kiểm tra đã qua


def _is_fake_turn():
    return ChatMessageRow.model_id.like(f"{FAKE_MODEL_PREFIX}%")


def read_quota(db: Session, user: User) -> ChatQuotaRead:
    """Chỉ đọc: cùng phép đếm và cùng ngày địa phương mà `_enforce_limits` dùng để chặn. Không gọi LLM, không ghi gì."""
    settings = get_settings()
    start, end = local_day_bounds(limits_module.utcnow(), settings.user_timezone)
    used = _user_messages_today(db, user.user_id, start, end)
    limit = settings.chat_user_per_day or None  # 0 = tắt giới hạn
    return ChatQuotaRead(used=used, limit=limit, remaining=None if limit is None else max(0, limit - used), resets_at=end)


def _user_messages_today(db: Session, user_id: uuid.UUID, start, end) -> int:
    """Tin người dùng hôm nay (theo USER_TIMEZONE), TRỪ lượt hỏng do phía hệ thống/nhà cung cấp
    (quyết định Tuần 3, mục 5) và TRỪ lượt giả lập `fake:`; lượt bị chặn vì nội dung vẫn tính.
    Mỗi tin người dùng có đúng một dòng trợ lý (ok hoặc lỗi) → trừ theo dòng trợ lý."""
    in_window = (ChatMessageRow.created_at >= start, ChatMessageRow.created_at < end, ChatSession.user_id == user_id)
    sent = db.scalar(
        select(func.count()).select_from(ChatMessageRow).join(ChatSession)
        .where(ChatMessageRow.role == "user", *in_window)
    )
    not_counted = db.scalar(
        select(func.count()).select_from(ChatMessageRow).join(ChatSession)
        .where(
            ChatMessageRow.role == "assistant",
            or_(
                and_(ChatMessageRow.status == "error", ChatMessageRow.error_code != "llm_content_blocked"),
                _is_fake_turn(),
            ),
            *in_window,
        )
    )
    return max(0, (sent or 0) - (not_counted or 0))


class _RagRequest:
    """Chế độ trả lời của một lượt + cách lấy retriever (route truyền vào; test thay bằng bản in-memory)."""

    def __init__(self, mode: str, retriever_for, llm=None, *, tutor_mode: str = "explain", min_score: float | None = None,
                 ask_jev: bool = False):
        self.attempt = None  # (attempt, exercise) khi người học hỏi về một bài đã chấm
        self.mode = mode
        self.ask_jev = ask_jev
        self.min_score = min_score  # chỉ có khi máy tự chọn: bài hạng 1 dưới mức này thì coi như không có bài phù hợp
        self.tutor_mode = tutor_mode
        self.retriever_for = retriever_for
        self.llm = llm  # dùng cho viết lại truy vấn khi RAG_QUERY_REWRITE bật
        self.rewrite_status = "off"


def _retrieve(rag: _RagRequest, query: str, language_code: str, level_code: str, settings) -> list[RetrievedDoc]:
    if rag.retriever_for is None:
        raise RetrievalError("Chưa cấu hình truy xuất")
    try:
        retriever = rag.retriever_for(rag.mode)
    except RetrievalError:
        raise
    except Exception as exc:  # không dựng được retriever (thiếu gói, cấu hình sai...)
        raise RetrievalError(f"Không dựng được retriever ({type(exc).__name__})") from exc
    level = level_code if settings.rag_filter_level else None
    if settings.rag_query_rewrite and rag.llm is not None:
        # B1: viết lại truy vấn (tắt mặc định). Lỗi LLM/định dạng → Rewrite(ok=False) → dùng câu gốc, không làm hỏng truy xuất.
        rewrite = LLMRewriter(rag.llm, language_code).rewrite_batch([("q", query)])["q"]
        rag.rewrite_status = "ok" if rewrite.ok else f"skipped:{rewrite.error}"
        sparse_q, dense_q = branch_queries(query, rewrite, "both")
        if isinstance(retriever, HybridRetriever):
            return retriever.search(query, language_code, settings.rag_top_k, level, sparse_query=sparse_q, dense_query=dense_q)
        return retriever.search(dense_q, language_code, settings.rag_top_k, level)
    return retriever.search(query, language_code, settings.rag_top_k, level)


def _lessons_from_jev(rag: _RagRequest, query: str, language_code: str, age_group: str, *, pilot_mode: str = "off",
                      pilot_salt: str = "", message_id: uuid.UUID | None = None) -> tuple[list[RetrievedDoc] | None, str, str | None]:
    """(bài học, jev_outcome, pilot_arm). Bài học: danh sách Jev chọn; [] = không bài nào khớp; None = không hỏi được → cách cũ.
    Chỉ gửi câu hỏi (đã che PII) của người lớn: chưa rõ quy định về tuổi của TypeSafe nên không gửi câu của trẻ em, thiếu niên.
    Tuần 16 (pilot): chỉ câu ĐỦ ĐIỀU KIỆN hỏi Jev (người lớn, máy tự chọn cần Jev, có key) mới được chia nhánh;
    nhánh `control` không hỏi Jev và đi đúng đường cũ."""
    picker = get_lesson_picker() if rag.ask_jev and age_group == "adult" else None
    if picker is None:
        return None, "not_asked", None
    arm = tutor_pilot.assign_arm(pilot_mode, message_id, pilot_salt) if message_id is not None else None
    if arm == "control":
        return None, "not_asked", arm
    try:
        docs = picker.find_lessons(redact_pii(query), language_code)
    except JevError as exc:
        logger.warning("chat jev_fallback reason=%s", exc)
        return None, "error", arm
    return docs, ("used" if docs else "empty"), arm


def _learner_context_block(db: Session, user: User, language_code: str, settings) -> tuple[str, bool]:
    """Khối mô tả người học nối sau system prompt. Đúng MỘT trong hai, không bao giờ cả hai:
    - PERSONALIZED_CONTEXT=true (Tuần 13, sau đăng ký): thẻ ngữ cảnh THAY khối C5 (không gọi learner_context_text).
    - PERSONALIZED_CONTEXT=false: hành vi C5 giữ nguyên từng ký tự (golden test).
    Đường eval ép cả personalized_context lẫn learner_context_in_tutor về False (scripts/eval_freeze.py)."""
    if settings.personalized_context:
        from app.learning.context_card import render_card_text

        card = learning.context_card_for(db, user, language_code)
        return "\n\n" + render_card_text(card, learning.CONTEXT_CARD_MAX_CHARS), True
    if settings.learner_context_in_tutor:
        return learning.learner_context_text(db, user, language_code), False
    return "", False


def _process_turn(db: Session, llm: LLMService, user: User, chat: ChatSession, content: str, settings, limits,
                  rag: _RagRequest | None = None):
    rag = rag or _RagRequest("llm_only", None)
    # 0) Đọc trước mọi giá trị cần dùng vào biến cục bộ: sau commit không được chạm DB khi chờ LLM.
    fake_prefix = "" if _consumes_quota(llm) else FAKE_MODEL_PREFIX
    chat_id = chat.session_id
    language_code = chat.language_code
    history = _strip_history_citations(build_history(_recent_messages(db, chat_id), settings.chat_history_turns))
    level_code = user.profile.current_level_code if user.profile else (chat.level_code or "")
    age_group = getattr(user.profile, "age_group", "adult") if user.profile else "adult"
    user_id = user.user_id
    # C5: hồ sơ người học (chỉ dữ liệu của chính người này) + bài làm được hỏi (nếu có) — đọc trước khi commit.
    extra_context, card_used = _learner_context_block(db, user, language_code, settings)
    attempt_docs = []
    if rag.attempt is not None:
        attempt_text, attempt_docs = _attempt_context(*rag.attempt)
        extra_context += attempt_text
    # Mọi lời gọi LLM thật của lượt này được ghi vào llm_usage (fake thì không).
    llm = TrackedLLM(llm, db, purpose="chat", user_id=user_id, language_code=language_code)
    if rag.llm is not None:
        rag.llm = TrackedLLM(rag.llm, db, purpose="rewrite", user_id=user_id, language_code=language_code)

    # 1) Lưu tin người dùng và commit TRƯỚC khi gọi LLM. KHÔNG refresh ở đây: refresh mở transaction
    #    mới và giữ kết nối DB suốt thời gian chờ LLM (có thể tới LLM_TIMEOUT_SECONDS).
    # Mã tin nhắn tạo sẵn ở đây (không đọc lại sau commit: đọc thuộc tính đã hết hạn sẽ mở giao dịch trong lúc chờ LLM).
    user_message_id = uuid.uuid4()
    user_row = ChatMessageRow(message_id=user_message_id, session_id=chat_id, language_code=language_code, role="user", content=content)
    db.add(user_row)
    if chat.title is None:
        chat.title = " ".join(content.split())[:TITLE_LENGTH]
    db.commit()

    # 1b) Truy xuất (RAG) — sau commit, không có transaction nào mở. Lỗi hạ tầng (Qdrant, model, chưa có
    #     index) → hạ cấp về llm_only, đánh dấu rag_fallback để giao diện báo người dùng; chat không chết.
    effective_mode, fallback, docs = "llm_only", False, []
    jev_outcome, pilot_arm, jev_docs = "not_asked", None, None
    if not (attempt_docs and rag.mode != "llm_only"):
        salt = settings.tutor_pilot_salt.get_secret_value() if settings.tutor_pilot_salt else ""
        jev_docs, jev_outcome, pilot_arm = _lessons_from_jev(rag, content, language_code, age_group, pilot_mode=settings.tutor_pilot_jev,
                                                            pilot_salt=salt, message_id=user_message_id)
    if attempt_docs and rag.mode != "llm_only":
        # Hỏi về một bài làm: tài liệu là đúng bài học nguồn của bài đó (không truy xuất ngẫu nhiên).
        docs, effective_mode = attempt_docs, rag.mode
    elif jev_docs is not None:
        docs, effective_mode = jev_docs, "jev" if jev_docs else "llm_only"
    elif rag.mode != "llm_only":
        try:
            docs = _retrieve(rag, content, language_code, level_code, settings)
            effective_mode = rag.mode
            if rag.min_score is not None and (dense_top_score(docs) or 0.0) < rag.min_score:
                docs, effective_mode = [], "llm_only"
        except RetrievalError as exc:
            fallback = True
            logger.warning("chat rag_fallback session=%s mode=%s reason=%s", chat_id, rag.mode, exc)
    # B1: ngưỡng tin cậy (tắt mặc định). Điểm dense hạng 1 dưới ngưỡng → trả lời "không thấy trong bài học", không trích dẫn.
    low_confidence = False
    if effective_mode != "llm_only" and settings.rag_min_confidence is not None:
        top = dense_top_score(docs)
        low_confidence = top is None or top < settings.rag_min_confidence
    tutor_mode = rag.tutor_mode
    vocab_examples: list[dict] | None = None
    vocab_word: str | None = None
    vocab_block = ""
    if tutor_mode == "vocab":
        support = lookup_vocab_support(content)
        vocab_block = format_vocab_data_block(support)
        if support.examples or support.ngsl_rank is not None:
            vocab_word = support.target_word
            vocab_examples = [
                {
                    "id": ex.pair_id,
                    "en": ex.en,
                    "vi": ex.vi,
                    "level": ex.level,
                    "source": ex.source,
                    "review_status": ex.review_status,
                }
                for ex in support.examples
            ]

    if tutor_mode == "explain":
        if low_confidence:
            system_prompt = _low_confidence_prompt(language_code, level_code)
            docs = []
        else:
            system_prompt = _system_prompt(
                language_code,
                level_code,
                docs if effective_mode != "llm_only" else None,
                prompt_version=settings.tutor_prompt_version,
                age_group=age_group,
            )
    else:
        active_docs = None if (effective_mode == "llm_only" or low_confidence) else docs
        if low_confidence:
            docs = []
        system_prompt = _system_prompt_v2(
            tutor_mode, language_code, level_code, active_docs, vocab_block=vocab_block
        )
    system_prompt += extra_context + llm_note(TUTOR_ENGLISH)
    # Chỉ ghi CÓ/KHÔNG dùng thẻ — không bao giờ ghi nội dung thẻ.
    logger.info("chat context_card session=%s used=%s", chat_id, card_used)

    # 2) Gọi LLM khi không có transaction nào mở. Nội dung người dùng chỉ nằm trong danh sách tin
    #    nhắn, không bao giờ được ghép vào system prompt; che PII trước khi gửi (R3) và gắn canary phiên (R2).
    canary = make_session_canary(chat_id)
    system_prompt += f"\n<!-- internal:{canary} -->"
    safe_history = tuple(
        ChatMessage(m.role, redact_pii(m.content)) if m.role == "user" else m for m in history
    )
    safe_content, pii_redacted = redact_pii_checked(content)
    if pii_redacted:
        logger.info("chat pii_redacted session=%s", chat_id)
    request = LLMRequest(
        system_prompt=system_prompt,
        messages=(*safe_history, ChatMessage("user", safe_content)),
    )
    try:
        result: LLMResult = llm.generate(request)
    except LLMError as error:
        cooldown = llm_cooldown_seconds(error.code, error.retry_after, settings.llm_quota_cooldown_seconds)
        if limits is not None and cooldown is not None:
            # Nhà cung cấp đã báo giới hạn: tạm khóa toàn hệ thống để request kế tiếp bị từ chối sớm
            # bằng `service_busy` thay vì tiếp tục đập vào API (theo phút ≤ 60s; hết hạn mức ngày lâu hơn).
            limits.llm_cooldown.block(cooldown)
        _save_error_turn(db, chat, chat_id, language_code, error.code, model_id=fake_prefix or None,
                         rag_mode=effective_mode, rag_fallback=fallback, pilot_arm=pilot_arm, jev_outcome=jev_outcome)
        logger.warning(
            "chat llm_error session=%s code=%s history_messages=%d message_chars=%d",
            chat_id, error.code, len(history), len(content),
        )
        raise llm_error_to_app_error(error) from None
    except Exception as exc:
        # Lỗi ngoài dự kiến (lỗi lập trình, provider ném lỗi lạ): giữ lịch sử nhất quán rồi ném lại để
        # trả 500 theo định dạng lỗi chung. Chỉ log tên lớp lỗi: thông điệp có thể chứa nội dung.
        _save_error_turn(db, chat, chat_id, language_code, INTERNAL_ERROR, model_id=fake_prefix or None,
                         rag_mode=effective_mode, rag_fallback=fallback, pilot_arm=pilot_arm, jev_outcome=jev_outcome)
        logger.error(
            "chat internal_error session=%s exc_type=%s history_messages=%d message_chars=%d",
            chat_id, type(exc).__name__, len(history), len(content),
        )
        raise

    # 3) Lọc đầu ra (R2: chặn rò rỉ system prompt/canary hoặc hướng dẫn nguy hiểm) và kiểm tra trích dẫn.
    #    A2 (Tuần 8 & Tuần 9): analyze_text kiểm lược đồ JSON + taxonomy; sai → sinh lại tối đa 1 lần, vẫn sai → analysis_unstructured.
    rag_has_docs = effective_mode != "llm_only" and not low_confidence and bool(docs)
    valid_error_types = set(get_language_config(language_code).error_type_ids)
    regen_count = 0
    analysis_dict: dict | None = None
    analysis_unstructured = False
    while True:
        if tutor_mode == "analyze_text":
            parsed_analysis, _dropped = parse_and_validate_analysis(
                result.text,
                valid_error_types=valid_error_types,
                max_citation=len(docs) if rag_has_docs else 0,
            )
            if parsed_analysis is None:
                if regen_count < settings.chat_max_regenerations:
                    regen_count += 1
                    retry_req = LLMRequest(
                        system_prompt=(
                            f"{system_prompt}\n"
                            "Đầu ra trước không đúng lược đồ JSON. Chỉ trả về MỘT đối tượng JSON hợp lệ, gọn (không xuống dòng thừa, không kèm giải thích ngoài JSON)."
                        ),
                        messages=request.messages,
                    )
                    try:
                        result = llm.generate(retry_req)
                        continue
                    except LLMError:
                        pass
                analysis_unstructured = True
                candidate_text = (
                    localize(ANALYZE_FALLBACK_VI)
                    if (result.truncated or looks_like_raw_json(result.text))
                    else result.text
                )
            else:
                analysis_dict = parsed_analysis.model_dump()
                candidate_text = render_analysis_plain_text(parsed_analysis, level_code=level_code)
        else:
            candidate_text = result.text

        raw_answer, blocked_reason = filter_output(candidate_text, canary=canary)
        if blocked_reason is not None:
            raw_answer = localize(raw_answer)
            logger.warning("chat output_filtered session=%s mode=%s reason=%s", chat_id, tutor_mode, blocked_reason)
            analysis_dict = None
        answer, sources, citations = raw_answer, None, None
        valid_count = 0
        if effective_mode != "llm_only" and not low_confidence:
            check = check_citations(raw_answer, len(docs))
            answer = check.text
            valid_count = len(check.valid)
            citations = {"valid": list(check.valid), "invalid": list(check.invalid)}
            sources = [
                {"n": n, "document_id": d.document_id, "title": d.title, "level": d.level, "rank": d.rank,
                 "score": d.score, "text": d.text, "cited": n in check.valid}
                for n, d in enumerate(docs, start=1)
            ]
        if (
            tutor_mode != "analyze_text"
            and blocked_reason is None
            and should_regenerate(
                truncated=result.truncated,
                rag_has_docs=rag_has_docs,
                valid_citations=valid_count,
                regen_count=regen_count,
                max_regenerations=settings.chat_max_regenerations,
            )
        ):
            regen_count += 1
            retry_note = (
                "Câu trả lời trước bị cắt giữa chừng. Hãy viết ngắn gọn, đầy đủ trong giới hạn."
                if result.truncated
                else "Hãy trả lời dựa trên tài liệu đã cho và nhớ ghi rõ trích dẫn [1], [2]..."
            ) + llm_note(" Answer in English.")
            retry_req = LLMRequest(
                system_prompt=f"{system_prompt}\n{retry_note}",
                messages=request.messages,
            )
            try:
                result = llm.generate(retry_req)
                continue
            except LLMError:
                break
        break

    # 4) Lưu trả lời kèm metadata (model, token, độ trễ, bị cắt, chế độ RAG, nguồn).
    assistant_row = ChatMessageRow(
        session_id=chat_id,
        language_code=language_code,
        role="assistant",
        content=answer,
        rag_mode=effective_mode,
        rag_fallback=fallback,
        rag_low_confidence=low_confidence,
        sources=sources,
        citations=citations,
        model_id=f"{fake_prefix}{result.model}",  # `fake:` = câu trả lời giả lập, không tốn hạn mức
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        latency_ms=result.latency_ms,
        truncated=result.truncated,
        pilot_arm=pilot_arm,
        jev_outcome=jev_outcome,
    )
    db.add(assistant_row)
    chat.updated_at = _now_marker()
    db.commit()
    db.refresh(user_row)  # nạp giá trị do DB sinh (created_at) — SAU khi đã có trả lời
    db.refresh(assistant_row)
    # Gắn cờ metadata tạm thời trên đối tượng trả về (không đổi schema DB) để route/UI báo gọn.
    assistant_row._pii_redacted = pii_redacted
    assistant_row._output_filtered = blocked_reason is not None
    assistant_row._tutor_mode = tutor_mode
    assistant_row._analysis = analysis_dict
    assistant_row._analysis_unstructured = analysis_unstructured
    assistant_row._vocab_examples = vocab_examples
    assistant_row._vocab_word = vocab_word
    logger.info(
        "chat ok session=%s tutor_mode=%s analysis_unstructured=%s history_messages=%d message_chars=%d reply_chars=%d latency_ms=%d "
        "in_tokens=%s out_tokens=%s truncated=%s rag_mode=%s rag_fallback=%s low_confidence=%s rewrite=%s sources=%d "
        "citations_valid=%d citations_invalid=%d jev=%s pilot_arm=%s",
        chat_id, tutor_mode, analysis_unstructured, len(history), len(content), len(result.text), result.latency_ms,
        result.input_tokens, result.output_tokens, result.truncated, effective_mode, fallback, low_confidence, rag.rewrite_status, len(docs),
        len(citations["valid"]) if citations else 0, len(citations["invalid"]) if citations else 0, jev_outcome, pilot_arm,
    )
    return user_row, assistant_row


def _save_error_turn(
    db: Session, chat: ChatSession, chat_id: uuid.UUID, language_code: str, code: str, *, model_id: str | None = None,
    rag_mode: str | None = None, rag_fallback: bool = False, pilot_arm: str | None = None, jev_outcome: str | None = None,
) -> None:
    db.add(
        ChatMessageRow(
            session_id=chat_id, language_code=language_code, role="assistant",
            content="", status="error", error_code=code, model_id=model_id,
            rag_mode=rag_mode, rag_fallback=rag_fallback, pilot_arm=pilot_arm, jev_outcome=jev_outcome,
        )
    )
    chat.updated_at = _now_marker()
    db.commit()


def _now_marker():
    # clock_timestamp(): thời điểm thật lúc ghi (now() sẽ trả thời điểm bắt đầu transaction).
    return func.clock_timestamp()
