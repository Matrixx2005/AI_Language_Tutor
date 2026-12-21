"""Tuần 15 (Phần A + B — sau đăng ký): ghi log quyết định chọn bài và gắn bài nộp vào quyết định đó.

Quy tắc an toàn (A4): ghi log KHÔNG BAO GIỜ được làm hỏng việc chọn bài hay nộp bài. Mọi thao tác chạy trong SAVEPOINT
riêng (`begin_nested`) và bọc try/except: lỗi chỉ ghi cảnh báo (không có nội dung người học), giao dịch chính vẫn dùng được.
Không lưu câu trả lời, văn bản người học, email hay tuổi.
"""
from __future__ import annotations

import hashlib
import json
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import and_, exists, or_, select, update
from sqlalchemy.orm import Session

from app.core import limits as limits_module
from app.core.config import get_settings
from app.models import Exercise, ExerciseAttempt, SelectionEvent, TopicMastery

logger = logging.getLogger("app.selection_log")

MATCH_WINDOW = timedelta(hours=24)  # A3: chỉ gắn với lần chọn trong 24 giờ qua
ELAPSED_CAP_MS = 600_000  # B1: 10 phút; lâu hơn thì lưu 600000 và đánh dấu bị cắt
SHOWN_SOURCES = ("daily_plan", "recommendation")  # Tuần 17 (B): nguồn "hiện ra" — gắn bài nộp theo bài học, không đo thời gian
PLAN_STEP_REASON = "plan_step"  # B3: DailyPlan không có mã lý do riêng → một mã chung, không bịa thêm
LESSON_ID_MAX = 80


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


@dataclass(frozen=True)
class ShownItem:
    """Một mục người học THẤY (một gợi ý bài, hoặc một bước bài tập của DailyPlan). Không có văn bản người học."""
    reason_code: str
    lesson_id: str | None = None
    exercise_id: uuid.UUID | None = None
    document_id: str | None = None
    exercise_type: str | None = None
    level_code: str | None = None
    mastery_at_pick: float | None = None


def payload_hash(items: list[ShownItem]) -> str:
    """B2 — hàm thuần: SHA-256 của danh sách (lesson_id, reason_code, exercise_id) ĐÃ CHUẨN HÓA (sắp xếp, JSON gọn).
    Cùng bộ gợi ý (dù thứ tự đổi) → cùng mã; đổi một bài hoặc một lý do → mã khác."""
    norm = sorted([i.lesson_id or "", i.reason_code, str(i.exercise_id or "")] for i in items)
    return hashlib.sha256(json.dumps(norm, separators=(",", ":"), ensure_ascii=True).encode("ascii")).hexdigest()


def record_shown(db: Session, *, user_id: uuid.UUID, language_code: str, source: str, items: list[ShownItem],
                 candidate_count: int, seed: int, valid_lessons: set[str] | frozenset[str], now: datetime | None = None) -> bool:
    """B2/B3: ghi các mục vừa hiện cho người học (mỗi mục một dòng, chung một `payload_hash`) rồi commit.

    - Không ghi nếu lần ghi GẦN NHẤT của (người này, nguồn này) TRONG NGÀY ĐỊA PHƯƠNG (settings.user_timezone) có cùng mã băm:
      tải lại trang không sinh dòng mới. Bộ gợi ý đổi → ghi bộ mới và đánh dấu bộ cũ chưa làm là bị thay thế (A1).
    - `lesson_id` phải có trong đồ thị bài học (≤ 80 ký tự); sai → bỏ CẢ lần ghi, cảnh báo, không lỗi.
    Trả True khi đã ghi. Lỗi → cảnh báo, False; không ném lỗi ra ngoài (B5). Lỗi trước lúc commit chỉ hoàn tác SAVEPOINT,
    không đụng phần việc khác chưa commit của phiên; chỉ khi chính `commit` hỏng mới rollback cả phiên."""
    committing = False
    try:
        if source not in SHOWN_SOURCES or not items or not table_ready(db):
            return False
        bad = [i for i in items if i.lesson_id is not None and (len(i.lesson_id) > LESSON_ID_MAX or i.lesson_id not in valid_lessons)]
        if bad:
            logger.warning("selection_log invalid_lesson source=%s count=%d", source, len(bad))
            return False
        digest = payload_hash(items)
        with db.begin_nested():
            now = now or limits_module.utcnow()
            day_start, _ = limits_module.local_day_bounds(now, get_settings().user_timezone)
            last = db.scalar(
                select(SelectionEvent.payload_hash)
                .where(SelectionEvent.user_id == user_id, SelectionEvent.source == source,
                       SelectionEvent.created_at >= day_start, SelectionEvent.created_at <= now)
                .order_by(SelectionEvent.created_at.desc()).limit(1))
            if last == digest:
                return False
            supersede_older(db, user_id=user_id, source=source, now=now)
            for i in items:
                db.add(SelectionEvent(
                    user_id=user_id, language_code=language_code, created_at=now, source=source, reason_code=i.reason_code,
                    lesson_id=i.lesson_id, payload_hash=digest, exercise_id=i.exercise_id, document_id=i.document_id,
                    exercise_type=i.exercise_type, level_code=i.level_code,
                    mastery_at_pick=None if i.mastery_at_pick is None else round(float(i.mastery_at_pick), 6),
                    candidate_count=int(candidate_count), seed=int(seed) % 2_147_483_647))
        committing = True
        db.commit()
        return True
    except Exception as exc:  # B5: log hỏng không được làm hỏng trang gợi ý / DailyPlan
        logger.warning("selection_log shown_failed source=%s error=%s", source, type(exc).__name__)
        if committing:
            try:
                db.rollback()
            except Exception:  # pragma: no cover
                pass
        return False


def record_plan_steps(db: Session, *, user_id: uuid.UUID, language_code: str, steps: list[dict], seed: int) -> bool:
    """B3: ghi các bước BÀI TẬP của DailyPlan vừa chốt (reason_code='plan_step'). Bước chính tả, từ mới và thẻ ôn từ vựng
    (`v-...`) không trỏ tới bài tập nào → bỏ qua. `lesson_id` chỉ đặt khi bài thuộc đồ thị bài học. Lỗi → False, không ném."""
    try:
        from app.learning.recommendations import load_lesson_graph

        ids: list[uuid.UUID] = []
        for st in steps:
            if st.get("kind") not in ("exercise", "review"):
                continue
            try:
                ids.append(uuid.UUID(str(st.get("ref_id"))))
            except ValueError:
                continue
        if not ids or not table_ready(db):
            return False
        graph = frozenset(n.lesson_id for n in load_lesson_graph())
        with db.begin_nested():  # câu đọc hỏng chỉ hoàn tác SAVEPOINT, giao dịch của trang vẫn dùng được
            exs = {e.exercise_id: e for e in db.scalars(select(Exercise).where(Exercise.exercise_id.in_(ids)))}
            docs = {e.document_id for e in exs.values()}
            mastery = dict(db.execute(select(TopicMastery.document_id, TopicMastery.mastery).where(
                TopicMastery.user_id == user_id, TopicMastery.language_code == language_code,
                TopicMastery.document_id.in_(docs))).all()) if docs else {}
        items = [ShownItem(reason_code=PLAN_STEP_REASON, lesson_id=e.document_id if e.document_id in graph else None,
                           exercise_id=e.exercise_id, document_id=e.document_id, exercise_type=e.exercise_type,
                           level_code=e.level_code, mastery_at_pick=mastery.get(e.document_id))
                 for e in (exs.get(i) for i in dict.fromkeys(ids)) if e is not None]
        return record_shown(db, user_id=user_id, language_code=language_code, source="daily_plan", items=items,
                            candidate_count=len(steps), seed=seed, valid_lessons=graph)
    except Exception as exc:  # B5
        logger.warning("selection_log plan_failed error=%s", type(exc).__name__)
        return False


def link_attempt(db: Session, attempt: ExerciseAttempt, submitted_at: datetime | None = None) -> bool:
    """A3 + B1: gắn bài nộp vào lần chọn CHƯA trả lời mới nhất của (CÙNG người dùng, cùng bài) trong 24 giờ.
    Tuần 17 (A2): ưu tiên dòng CHƯA bị thay thế; chỉ gắn vào dòng đã bị thay thế khi không còn dòng nào khác khớp
    (dòng đó giữ `superseded_at`: báo cáo vẫn tính nó là "được làm").
    Tuần 17 (B4): lần nộp ĐẦU (attempt_index = 1) còn được gắn thêm vào tối đa MỘT dòng `recommendation` và MỘT dòng
    `daily_plan` của cùng người trong 24 giờ, khớp theo bài tập hoặc theo bài học (`lesson_id` = `document_id` của bài).
    Mỗi dòng chỉ được gắn một lần (điều kiện `answered_at IS NULL`). Thời gian làm bài chỉ lấy từ dòng `exercises_next`.

    Ghi `attempt_id`/`answered_at` vào sự kiện và `elapsed_ms`/`elapsed_capped` vào bài nộp. Không khớp → để null, không lỗi.
    KHÔNG commit (người gọi commit cùng bài nộp). Chạy trong SAVEPOINT: lỗi chỉ hoàn tác phần log.
    """
    now = submitted_at or limits_module.utcnow()
    try:
        if not table_ready(db):
            return False
        linked = False
        with db.begin_nested():
            db.flush()
            base = (SelectionEvent.user_id == attempt.user_id, SelectionEvent.answered_at.is_(None),
                    SelectionEvent.created_at >= now - MATCH_WINDOW, SelectionEvent.created_at <= now)
            order = (SelectionEvent.superseded_at.is_not(None), SelectionEvent.created_at.desc())
            event = db.scalar(
                select(SelectionEvent)
                .where(*base, SelectionEvent.source == "exercises_next", SelectionEvent.exercise_id == attempt.exercise_id)
                .order_by(*order).limit(1).with_for_update(skip_locked=True))
            if event is not None:
                event.attempt_id, event.answered_at = attempt.attempt_id, now
                attempt.elapsed_ms, attempt.elapsed_capped = elapsed_signal(event.created_at, now)
                linked = True
            if int(attempt.attempt_index or 1) == 1:
                doc = db.scalar(select(Exercise.document_id).where(Exercise.exercise_id == attempt.exercise_id))
                same_lesson = (SelectionEvent.exercise_id == attempt.exercise_id) | (
                    SelectionEvent.exercise_id.is_(None) & (SelectionEvent.lesson_id == doc))
                for source in SHOWN_SOURCES:
                    shown = db.scalar(
                        select(SelectionEvent).where(*base, SelectionEvent.source == source, same_lesson)
                        .order_by(*order).limit(1).with_for_update(skip_locked=True))
                    if shown is not None:
                        shown.attempt_id, shown.answered_at = attempt.attempt_id, now
                        linked = True
            db.flush()
        return linked
    except Exception as exc:  # A4: log hỏng không được làm hỏng việc nộp bài
        logger.warning("selection_log link_failed error=%s", type(exc).__name__)
        return False
