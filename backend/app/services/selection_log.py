"""Tuần 15 (Phần A + B — sau đăng ký): ghi log quyết định chọn bài và gắn bài nộp vào quyết định đó.

Quy tắc an toàn (A4): ghi log KHÔNG BAO GIỜ được làm hỏng việc chọn bài hay nộp bài. Mọi thao tác chạy trong SAVEPOINT
riêng (`begin_nested`) và bọc try/except: lỗi chỉ ghi cảnh báo (không có nội dung người học), giao dịch chính vẫn dùng được.
Không lưu câu trả lời, văn bản người học, email hay tuổi.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta

from sqlalchemy import and_, exists, or_, select, update
from sqlalchemy.orm import Session

from app.core import limits as limits_module
from app.models import Exercise, ExerciseAttempt, SelectionEvent

logger = logging.getLogger("app.selection_log")

MATCH_WINDOW = timedelta(hours=24)  # A3: chỉ gắn với lần chọn trong 24 giờ qua
ELAPSED_CAP_MS = 600_000  # B1: 10 phút; lâu hơn thì lưu 600000 và đánh dấu bị cắt


def table_ready(db: Session) -> bool:
    """DB cũ chưa chạy migration Tuần 15 → coi như tắt log (không lỗi 500)."""
    from app.services.week10 import _table_ready  # có nhớ kết quả CÓ: không hỏi lại DB ở mỗi lần chọn bài

    return _table_ready(db, "selection_events")


def elapsed_signal(picked_at: datetime, submitted_at: datetime) -> tuple[int, bool]:
    """B1 — hàm thuần: thời gian làm bài TÍNH PHÍA MÁY CHỦ = lúc nộp − lúc máy chọn bài. Trả (ms, bị_cắt).
    Âm (đồng hồ lệch) → 0. Trên 10 phút → (600000, True)."""
    ms = max(0, int((submitted_at - picked_at).total_seconds() * 1000))
    return (ELAPSED_CAP_MS, True) if ms > ELAPSED_CAP_MS else (ms, False)


def hint_level_shown(attempt_index: int | None) -> int:
    """B2 — hàm thuần: mức gợi ý đã hiện TRƯỚC lần nộp này, suy từ `attempt_index` (luồng thử lại Tuần 12).
    Lần 1: 0; lần 2: đã thấy gợi ý cấp 1; lần 3: cấp 2. Không thêm nguồn dữ liệu thứ hai."""
    return max(0, min(int(attempt_index or 1) - 1, 2))


def supersede_older(db: Session, *, user_id: uuid.UUID, source: str, now: datetime) -> int:
    """Tuần 17 (A1): trước khi ghi lần chọn mới, đánh dấu `superseded_at` cho các dòng CŨ thỏa TẤT CẢ:
    cùng người dùng, cùng nguồn, chưa trả lời, chưa bị đánh dấu, tạo trong 24 giờ qua, và người này CHƯA nộp bài đó
    kể từ lúc dòng được tạo (bài theo `exercise_id`; dòng gợi ý không có bài thì theo `lesson_id` = `document_id` của bài).
    Chỉ cập nhật cột `superseded_at`; không xóa dòng nào. Người gọi chạy trong SAVEPOINT."""
    submitted = exists().where(
        ExerciseAttempt.user_id == SelectionEvent.user_id,
        ExerciseAttempt.created_at >= SelectionEvent.created_at,
        or_(ExerciseAttempt.exercise_id == SelectionEvent.exercise_id,
            and_(SelectionEvent.exercise_id.is_(None), SelectionEvent.lesson_id.is_not(None),
                 ExerciseAttempt.exercise_id.in_(select(Exercise.exercise_id).where(Exercise.document_id == SelectionEvent.lesson_id)))))
    result = db.execute(
        update(SelectionEvent)
        .where(SelectionEvent.user_id == user_id, SelectionEvent.source == source,
               SelectionEvent.answered_at.is_(None), SelectionEvent.superseded_at.is_(None),
               SelectionEvent.created_at >= now - MATCH_WINDOW, SelectionEvent.created_at <= now, ~submitted)
        .values(superseded_at=now)
        .execution_options(synchronize_session=False))
    return int(result.rowcount or 0)


def record_pick(db: Session, *, user_id: uuid.UUID, language_code: str, source: str, reason_code: str,
                exercise_id: uuid.UUID | None, document_id: str | None, exercise_type: str | None, level_code: str | None,
                mastery_at_pick: float | None, candidate_count: int, seed: int) -> bool:
    """Ghi MỘT dòng cho một lần chọn và commit. Dòng cũ chưa làm của cùng người + cùng nguồn bị đánh dấu thay thế (A1).
    Lỗi → cảnh báo, trả False; không ném lỗi ra ngoài."""
    try:
        if not table_ready(db):
            return False
        with db.begin_nested():
            now = limits_module.utcnow()
            supersede_older(db, user_id=user_id, source=source, now=now)
            db.add(SelectionEvent(
                user_id=user_id, language_code=language_code, created_at=now, source=source,
                reason_code=reason_code, exercise_id=exercise_id, document_id=document_id, exercise_type=exercise_type,
                level_code=level_code, mastery_at_pick=None if mastery_at_pick is None else round(float(mastery_at_pick), 6),
                candidate_count=int(candidate_count), seed=int(seed) % 2_147_483_647))
        db.commit()
        return True
    except Exception as exc:  # A4: log hỏng không được làm hỏng việc chọn bài
        logger.warning("selection_log record_failed source=%s error=%s", source, type(exc).__name__)
        try:
            db.rollback()
        except Exception:  # pragma: no cover
            pass
        return False


def link_attempt(db: Session, attempt: ExerciseAttempt, submitted_at: datetime | None = None) -> bool:
    """A3 + B1: gắn bài nộp vào lần chọn CHƯA trả lời mới nhất của (CÙNG người dùng, cùng bài) trong 24 giờ.
    Tuần 17 (A2): ưu tiên dòng CHƯA bị thay thế; chỉ gắn vào dòng đã bị thay thế khi không còn dòng nào khác khớp
    (dòng đó giữ `superseded_at`: báo cáo vẫn tính nó là "được làm").

    Ghi `attempt_id`/`answered_at` vào sự kiện và `elapsed_ms`/`elapsed_capped` vào bài nộp. Không khớp → để null, không lỗi.
    KHÔNG commit (người gọi commit cùng bài nộp). Chạy trong SAVEPOINT: lỗi chỉ hoàn tác phần log.
    """
    now = submitted_at or limits_module.utcnow()
    try:
        if not table_ready(db):
            return False
        with db.begin_nested():
            db.flush()
            event = db.scalar(
                select(SelectionEvent)
                .where(SelectionEvent.user_id == attempt.user_id, SelectionEvent.exercise_id == attempt.exercise_id,
                       SelectionEvent.answered_at.is_(None), SelectionEvent.created_at >= now - MATCH_WINDOW,
                       SelectionEvent.created_at <= now)
                .order_by(SelectionEvent.superseded_at.is_not(None), SelectionEvent.created_at.desc())
                .limit(1).with_for_update(skip_locked=True))
            if event is None:
                return False
            event.attempt_id, event.answered_at = attempt.attempt_id, now
            attempt.elapsed_ms, attempt.elapsed_capped = elapsed_signal(event.created_at, now)
            db.flush()
        return True
    except Exception as exc:  # A4: log hỏng không được làm hỏng việc nộp bài
        logger.warning("selection_log link_failed error=%s", type(exc).__name__)
        return False
