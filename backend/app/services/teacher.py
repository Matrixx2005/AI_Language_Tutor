"""Tuần 13 (B2 — sau đăng ký, sản phẩm, KHÔNG thuộc thí nghiệm): giáo viên ảo, hội thoại nhiều lượt bản chữ.

Cờ TEACHER_ENABLED (mặc định false) → tắt thì mọi endpoint trả 404 `teacher_disabled` ("Tính năng chưa mở").
Mỗi lượt: chủ phiên (404) → phiên còn mở (409) → độ dài (422) → hết lượt (409) → đồng thời/tần suất/ngưỡng hệ thống
→ che PII đầu vào → lưu tin → gọi LLM → parser nghiêm → filter_output → ép đúng 1 câu hỏi cuối lượt, không lặp
(Lượt 3: tối đa 1 lần sinh lại, purpose `rewrite`; vẫn không đạt → câu hỏi soạn sẵn; TỐI ĐA 2 lời gọi/lượt, không tóm tắt bằng LLM).
Log chỉ ghi metadata (độ dài, cờ, số sửa lỗi) — không ghi nội dung.
"""
from __future__ import annotations

import json
import logging
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import limits as limits_module
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.languages import get_language_config
from app.core.limits import AppLimits, llm_cooldown_seconds, local_day_bounds, log_rejection, rate_limit_error, seconds_until_local_midnight
from app.core.prompts import render_prompt
from app.i18n import TEACHER_ENGLISH, llm_note
from app.llm.errors import LLMError
from app.llm.safety import filter_output, make_session_canary, redact_pii, redact_pii_checked
from app.llm.types import ChatMessage, LLMRequest
from app.llm.usage import TrackedLLM, llm_calls_between
from app.models import TeacherSession, TeacherTurn, User
from app.services import learning
from app.teacher import logic
from app.learning.error_hints import get_visible_error_hint
from app.teacher.scenarios import BY_ID, FREE_TOPIC, available_scenarios, get_scenario, guide_for, remaining_steps

def _visible_hint_l2(code: str) -> str:
    hint = get_visible_error_hint(code)
    return hint.hint_l2_vi if hint else ""


logger = logging.getLogger("app.teacher")
SERVICE_BUSY_MESSAGE = "Hệ thống đang bận. Vui lòng thử lại sau ít phút."
FAKE_MODEL_PREFIX = "fake:"


# ---------- tiện ích ----------

def ensure_enabled(settings=None) -> None:
    settings = settings or get_settings()
    if not settings.teacher_enabled:
        raise AppError(404, "teacher_disabled", "Tính năng giáo viên ảo chưa mở.")


def _age(user: User) -> str:
    age = getattr(user.profile, "age_group", None) if user.profile else None
    return age if age in ("child", "teen", "adult") else "adult"


def _level(user: User) -> str:
    return (user.profile.current_level_code if user.profile else None) or "A1"


def _lang(user: User) -> str:
    return (user.profile.language_code if user.profile else None) or "en"


def _scenario_of(row: TeacherSession):
    return FREE_TOPIC if row.scenario_id == FREE_TOPIC.scenario_id else BY_ID.get(row.scenario_id)


def _own_session(db: Session, user: User, session_id: uuid.UUID) -> TeacherSession:
    row = db.get(TeacherSession, session_id)
    if row is None or row.user_id != user.user_id:  # không lộ phiên của người khác có tồn tại hay không
        raise AppError(404, "teacher_session_not_found", "Không tìm thấy phiên hội thoại.")
    return row


def _turns(db: Session, session_id: uuid.UUID) -> list[TeacherTurn]:
    return list(db.scalars(select(TeacherTurn).where(TeacherTurn.session_id == session_id)
                           .order_by(TeacherTurn.turn_index, TeacherTurn.created_at)))


def _summary_for(db: Session, row: TeacherSession) -> dict:
    turns = _turns(db, row.session_id)
    user_texts = [t.content for t in turns if t.role == "user" and t.status == "ok"]
    corrections = [c for t in turns if t.role == "teacher" and t.status == "ok" for c in (t.corrections or [])]
    return logic.build_summary(turn_count=row.turn_count, max_turn=logic.max_turns(row.age_group), user_texts=user_texts,
                               corrections=corrections, goals=list(row.goals or []), status=row.status)


def _close(db: Session, row: TeacherSession, status: str, now) -> None:
    row.status = status
    row.ended_at = now
    row.summary = _summary_for(db, row)


def expire_stale(db: Session, user: User, now=None) -> int:
    """Phiên bỏ dở quá 30 phút (không có lượt mới) → tự đóng `expired` kèm tóm tắt tất định."""
    now = now or limits_module.utcnow()
    stale = list(db.scalars(select(TeacherSession).where(
        TeacherSession.user_id == user.user_id, TeacherSession.status == "open",
        TeacherSession.last_activity_at < now - logic.IDLE_TIMEOUT)))
    for row in stale:
        _close(db, row, "expired", now)
    if stale:
        db.commit()
        logger.info("teacher expired user=%s n=%d", str(user.user_id)[:8], len(stale))
    return len(stale)


def session_state(db: Session, row: TeacherSession) -> dict:
    scenario = _scenario_of(row)
    turns = [t for t in _turns(db, row.session_id) if t.status == "ok"]
    limit = logic.max_turns(row.age_group)
    return {
        "session_id": str(row.session_id), "scenario_id": row.scenario_id,
        "scenario_title_vi": scenario.title_vi if scenario else row.scenario_id,
        "status": row.status, "goals": row.goals or [], "turn_count": row.turn_count, "max_turns": limit,
        "locked": row.status != "open" or row.turn_count >= limit,
        "turns": [{"role": t.role, "content": t.content, "corrections": t.corrections or []} for t in turns],
        "summary": row.summary,
    }


# ---------- giới hạn ----------

def _hit_minute(limits: AppLimits | None, user: User) -> None:
    if limits is None:
        return
    decision = limits.teacher_minute.hit(str(user.user_id))
    if not decision.allowed:
        log_rejection("teacher_minute", user_id=user.user_id, retry_after=decision.retry_after)
        raise rate_limit_error(429, "teacher_rate_limited", "Bạn đang gửi hơi nhanh. Đợi một chút nhé.", decision.retry_after)


def _enforce_llm_limits(db: Session, user: User, limits: AppLimits | None, settings, consumes_quota: bool) -> None:
    """Ngưỡng toàn hệ thống và tạm khóa sau 429 thật — giống chat, chỉ áp dụng khi gọi LLM thật."""
    if limits is None or not consumes_quota:
        return
    cooldown = limits.llm_cooldown.remaining()
    if cooldown > 0:
        log_rejection("llm_cooldown", user_id=user.user_id, retry_after=cooldown)
        raise rate_limit_error(429, "service_busy", SERVICE_BUSY_MESSAGE, cooldown)
    now = limits_module.utcnow()
    start, end = local_day_bounds(now, settings.user_timezone)
    if settings.llm_global_per_day and llm_calls_between(db, start, end) >= settings.llm_global_per_day:
        wait = seconds_until_local_midnight(now, settings.user_timezone)
        log_rejection("llm_global_day", user_id=user.user_id, retry_after=wait)
        raise rate_limit_error(429, "service_busy", SERVICE_BUSY_MESSAGE, wait)
    global_minute = limits.llm_global_minute.hit("llm")
    if not global_minute.allowed:
        log_rejection("llm_global_minute", user_id=user.user_id, retry_after=global_minute.retry_after)
        raise rate_limit_error(429, "service_busy", SERVICE_BUSY_MESSAGE, global_minute.retry_after)


def sessions_today(db: Session, user: User, settings, now=None) -> int:
    start, end = local_day_bounds(now or limits_module.utcnow(), settings.user_timezone)
    return db.scalar(select(func.count()).select_from(TeacherSession).where(
        TeacherSession.user_id == user.user_id, TeacherSession.created_at >= start, TeacherSession.created_at < end)) or 0


# ---------- API nghiệp vụ ----------

def list_scenarios(db: Session, user: User) -> dict:
    settings = get_settings()
    ensure_enabled(settings)
    age, level = _age(user), _level(user)
    items = [{"scenario_id": s.scenario_id, "title_vi": s.title_vi, "emoji": s.emoji, "levels": list(s.levels),
              "suitable": s.suitable_for(level), "goals": [g.to_dict() for g in s.goals[:logic.MAX_GOALS]]}
             for s in available_scenarios(free_topic_enabled=settings.teacher_free_topic, age_group=age)]
    return {"scenarios": items, "age_group": age, "level_code": level,
            "max_turns": logic.max_turns(age), "max_sessions_per_day": logic.max_sessions_per_day(age),
            "sessions_today": sessions_today(db, user, settings), "max_message_chars": logic.MAX_MESSAGE_CHARS}


def create_session(db: Session, user: User, scenario_id: str, limits: AppLimits | None = None) -> dict:
    settings = get_settings()
    ensure_enabled(settings)
    age, level, lang = _age(user), _level(user), _lang(user)
    scenario = get_scenario(scenario_id, free_topic_enabled=settings.teacher_free_topic, age_group=age)
    if scenario is None:
        raise AppError(404, "teacher_scenario_not_found", "Không có kịch bản này.")
    now = limits_module.utcnow()
    expire_stale(db, user, now)
    _hit_minute(limits, user)
    cap = logic.max_sessions_per_day(age)
    if sessions_today(db, user, settings, now) >= cap:
        wait = seconds_until_local_midnight(now, settings.user_timezone)
        log_rejection("teacher_day", user_id=user.user_id, retry_after=wait)
        raise rate_limit_error(429, "teacher_daily_limit", f"Hôm nay bạn đã luyện đủ {cap} phiên rồi. Mai mình nói tiếp nhé!", wait)
    top_errors: tuple[str, ...] = ()
    if settings.personalized_context:  # cờ A bật → mục tiêu lấy từ thẻ ngữ cảnh (nhãn "gợi ý")
        top_errors = learning.context_card_for(db, user, lang, now).top_errors
    names = {t.id: t.name_vi for t in get_language_config(lang).error_taxonomy}
    goals = logic.choose_goals(scenario, top_errors, names)
    row = TeacherSession(user_id=user.user_id, language_code=lang, scenario_id=scenario.scenario_id, level_code=level,
                         age_group=age, goals=[g.to_dict() for g in goals], status="open", turn_count=0, error_events_added=0)
    db.add(row)
    db.flush()
    opening = scenario.opening_child_en if age == "child" else scenario.opening_en
    db.add(TeacherTurn(session_id=row.session_id, turn_index=0, role="teacher", content=opening, corrections=[]))
    db.commit()
    db.refresh(row)
    logger.info("teacher session_created user=%s scenario=%s age=%s goals_from_card=%s",
                str(user.user_id)[:8], scenario.scenario_id, age, bool(top_errors))
    return session_state(db, row)


def get_session(db: Session, user: User, session_id: uuid.UUID) -> dict:
    ensure_enabled()
    row = _own_session(db, user, session_id)
    expire_stale(db, user)
    db.refresh(row)
    return session_state(db, row)


def _format_allowed_error_codes(config) -> str:
    return ", ".join(f"{t.id} ({t.name_vi})" for t in config.error_taxonomy)


def _system_prompt(row: TeacherSession, scenario, config, asked: list[str] | None = None,
                   covered: dict[str, str] | None = None) -> str:
    name = "teacher_child_v1" if row.age_group == "child" else "teacher_v1"
    roles, _ = guide_for(scenario.scenario_id)
    # Bỏ bước thuộc ô đã nói: nếu vẫn liệt kê "drink", prompt tự mâu thuẫn với khối "Already told by the learner".
    steps = remaining_steps(scenario.scenario_id, covered or {})
    asked_text = " | ".join(asked or []) or "none yet"
    goals = "; ".join(g.get("label_vi", "") + (f" [{', '.join(g['words'])}]" if g.get("words") else "") for g in (row.goals or []))
    return render_prompt(row.language_code, name, level_code=row.level_code, scenario_title=scenario.title_vi,
                         scenario_brief=scenario.brief_en, goals=goals or "keep the conversation going",
                         allowed_words=", ".join(scenario.words_for(row.level_code)),
                         max_words=str(logic.max_reply_words(row.age_group)),
                         allowed_error_codes=_format_allowed_error_codes(config),
                         roles=roles, steps=" -> ".join(steps), asked_questions=asked_text)


def _history(turns: list[TeacherTurn]) -> list[ChatMessage]:
    """Cặp (người học, giáo viên) đã thành công; 6 lượt gần nhất nguyên văn. Lời giáo viên gửi lại dạng JSON đúng lược đồ."""
    ok = [t for t in turns if t.status == "ok"]
    pairs: list[tuple[str, str]] = []
    for t in ok:
        if t.role == "user":
            pairs.append(("user", t.content))
        else:
            pairs.append(("assistant", json.dumps({"reply": t.content, "corrections": t.corrections or []}, ensure_ascii=False)))
    kept = logic.recent_history(pairs)
    while kept and kept[0][0] != "user":  # một số nhà cung cấp yêu cầu tin đầu là của người dùng
        kept = kept[1:]
    return [ChatMessage(role, content) for role, content in kept]


def send_turn(db: Session, llm, user: User, session_id: uuid.UUID, content: str, limits: AppLimits | None = None) -> dict:
    settings = get_settings()
    ensure_enabled(settings)
    row = _own_session(db, user, session_id)
    now = limits_module.utcnow()
    if row.status == "open" and logic.is_idle_expired(row.last_activity_at, now):
        _close(db, row, "expired", now)
        db.commit()
    if row.status != "open":
        raise AppError(409, "teacher_session_closed", "Phiên này đã kết thúc. Hãy bắt đầu phiên mới nhé.")
    if len(content or "") > logic.MAX_MESSAGE_CHARS:
        raise AppError(422, "message_too_long", f"Tin nhắn dài tối đa {logic.MAX_MESSAGE_CHARS} ký tự.")
    limit = logic.max_turns(row.age_group)
    if row.turn_count >= limit:
        raise AppError(409, "teacher_turn_limit", f"Phiên này đã đủ {limit} lượt. Bấm Kết thúc để xem tóm tắt nhé.")
    scenario = _scenario_of(row)
    if scenario is None:
        raise AppError(409, "teacher_session_closed", "Kịch bản của phiên này không còn.")

    consumes_quota = getattr(llm, "consumes_quota", True)
    key = f"teacher:{user.user_id}"
    if limits is not None and not limits.chat_in_flight.acquire(key, 1):
        raise AppError(409, "teacher_busy", "Giáo viên đang trả lời tin trước. Đợi chút nhé.")
    try:
        _hit_minute(limits, user)
        _enforce_llm_limits(db, user, limits, settings, consumes_quota)
        return _process_turn(db, llm, user, row, scenario, content, limits, settings, consumes_quota)
    finally:
        if limits is not None:
            limits.chat_in_flight.release(key)


def _parse_and_filter(result, codes, age_group: str, canary: str):
    parsed = logic.parse_teacher_output(result.text, codes, truncated=result.truncated, age_group=age_group)
    reply, blocked = filter_output(parsed.reply, canary=canary)
    return parsed, reply, blocked


def _process_turn(db, llm, user, row, scenario, content, limits, settings, consumes_quota) -> dict:
    lang = row.language_code
    config = get_language_config(lang)
    codes = config.error_type_ids
    turns = _turns(db, row.session_id)
    history = _history(turns)
    asked = logic.asked_questions([t.content for t in turns if t.role == "teacher" and t.status == "ok"])
    effective = (content or "").strip() or logic.SILENCE_TOKEN
    safe_content, pii_redacted = redact_pii_checked(effective)  # che PII TRƯỚC khi lưu và trước khi gửi LLM
    # H5: ô thông tin người học đã nói — tính lại từ các lượt đã lưu + tin hiện tại, không thêm cột DB.
    covered = logic.covered_slots([*(t.content for t in turns if t.role == "user" and t.status == "ok"), safe_content],
                                  scenario.scenario_id)
    system_prompt = _system_prompt(row, scenario, config, asked, covered) + logic.told_block(covered) + llm_note(TEACHER_ENGLISH)
    canary = make_session_canary(row.session_id)
    system_prompt += f"\n<!-- internal:{canary} -->"
    next_index = max((t.turn_index for t in turns), default=0) + 1
    session_id, user_id = row.session_id, user.user_id
    user_row = TeacherTurn(session_id=session_id, turn_index=next_index, role="user", content=safe_content)
    db.add(user_row)
    db.commit()  # lưu tin người học TRƯỚC khi gọi LLM; không giữ transaction trong lúc chờ

    tracked = TrackedLLM(llm, db, purpose="chat", user_id=user_id, language_code=lang)
    request = LLMRequest(system_prompt=system_prompt, messages=(*history, ChatMessage("user", safe_content)))
    try:
        result = tracked.generate(request)  # lời gọi chính; sinh lại (nếu cần) tối đa 1 lần bên dưới
    except LLMError as error:
        cooldown = llm_cooldown_seconds(error.code, error.retry_after, settings.llm_quota_cooldown_seconds)
        if limits is not None and cooldown is not None:
            limits.llm_cooldown.block(cooldown)
        user_row.status = "error"
        db.add(TeacherTurn(session_id=session_id, turn_index=next_index, role="teacher", content="", status="error",
                           model_id=None))
        db.commit()
        logger.warning("teacher llm_error session=%s code=%s", session_id, error.code)
        from app.services.chat import llm_error_to_app_error

        raise llm_error_to_app_error(error) from None

    max_words = logic.max_reply_words(row.age_group)
    parsed, reply, blocked = _parse_and_filter(result, codes, row.age_group, canary)
    check_asked = logic.asked_for_check(asked, effective)
    # Lượt bí được phép hỏi lại câu gần nhất (theo prompt), kể cả khi câu đó thuộc ô đã nói.
    check_covered = {} if logic.is_stuck_message(effective) else covered
    check = logic.enforce_single_final_question(reply, check_asked, max_words=max_words, covered=check_covered,
                                                scenario_id=scenario.scenario_id)
    regen_category = logic.classify_regen_reason(structured=parsed.structured, check_action=check.action)
    questions_before, regen_reason, llm_calls = check.questions_before, regen_category, 1
    if regen_category:
        # Sinh lại ĐÚNG 1 lần cho JSON hỏng, sai quy tắc câu hỏi, hoặc cả hai (trần cứng 2 lời gọi/lượt).
        q_problem = check.reason if check.action == logic.ACTION_NEEDS_REGEN else ""
        regen_error_code = ""
        try:
            _enforce_llm_limits(db, user, limits, settings, consumes_quota)
            llm_calls = 2
            regen = TrackedLLM(llm, db, purpose="rewrite", user_id=user_id, language_code=lang)  # CHECK purpose: không migration
            extra = logic.regen_instruction(q_problem, asked, json_broken=(not parsed.structured)) + llm_note(" Write explain_vi in English, not Vietnamese.")
            result2 = regen.generate(LLMRequest(system_prompt=system_prompt + extra, messages=request.messages))
            # corrections/explain_vi lấy từ lời gọi được dùng SAU CÙNG (lần sinh lại) — không cộng dồn hai lần.
            result, (parsed, reply, blocked) = result2, _parse_and_filter(result2, codes, row.age_group, canary)
            check = logic.enforce_single_final_question(reply, check_asked, max_words=max_words, covered=check_covered,
                                                        scenario_id=scenario.scenario_id)
        except LLMError as error:
            regen_error_code = error.code
            cooldown = llm_cooldown_seconds(error.code, error.retry_after, settings.llm_quota_cooldown_seconds)
            if limits is not None and cooldown is not None:
                limits.llm_cooldown.block(cooldown)
            logger.warning("teacher regen_llm_error session=%s code=%s", session_id, error.code)
        except AppError as error:  # ngưỡng hệ thống/tạm khóa → không gọi lần 2
            regen_error_code = error.code
            logger.warning("teacher regen_skipped session=%s code=%s", session_id, error.code)
        if (not parsed.structured) or check.action not in (logic.ACTION_OK, logic.ACTION_TRIMMED):
            question = logic.fallback_question(scenario.scenario_id, row.turn_count + 1, asked, row.age_group, covered)
            check = logic.EnforceResult(logic.fallback_reply(reply, question, max_words, check_covered, scenario.scenario_id), logic.ACTION_FALLBACK,
                                        check.reason or regen_category, check.questions_before, 1)
        else:  # lần sinh lại đạt (structured=True và câu hỏi ok/trimmed) → ghi nhận là "regen"
            check = logic.EnforceResult(check.reply, "regen", regen_category, check.questions_before, 1)
        # G6: log có cấu trúc cho mỗi lần sinh lại (session rút gọn 8 ký tự, lý do, kết quả; KHÔNG ghi nội dung hội thoại)
        logger.info("teacher_regen session=%s reason=%s detail=%s outcome=%s llm_calls=%d err=%s",
                    str(session_id)[:8], regen_category, q_problem or "-", check.action, llm_calls, regen_error_code or "-")
    reply = check.reply
    # Lượt 7: người học hỏi (giá, đường đi, món có gì) mà chưa được trả lời → chèn câu soạn sẵn, KHÔNG tốn lời gọi LLM.
    unanswered = "" if blocked else logic.unanswered_question(safe_content, reply, scenario.scenario_id)
    if unanswered:
        reply = logic.add_prepared_answer(reply, unanswered, scenario.scenario_id, max_words)
    corrections = [] if blocked else [
        {"wrong": redact_pii(c.wrong), "right": redact_pii(c.right), "code": c.code,
         # LLM không giải thích HOẶC viết không dấu → dùng gợi ý có sẵn theo mã lỗi, CHỈ khi gợi ý đó đã duyệt; không thì để trống
         "explain_vi": logic.usable_explain_vi(redact_pii(c.explain_vi)) or _visible_hint_l2(c.code)}
        for c in parsed.corrections]
    fake_prefix = "" if consumes_quota else FAKE_MODEL_PREFIX
    db.add(TeacherTurn(session_id=session_id, turn_index=next_index, role="teacher", content=reply, corrections=corrections,
                       model_id=f"{fake_prefix}{result.model}"[:100]))
    row.turn_count += 1
    row.last_activity_at = limits_module.utcnow()
    added = 0
    for c in corrections:  # ErrorEvent trọng số nhỏ (chat_analysis_error_weight), tối đa 3 lần mỗi phiên
        if row.error_events_added >= logic.MAX_ERROR_EVENTS_PER_SESSION:
            break
        topics = next((t.topics for t in config.error_taxonomy if t.id == c["code"]), ())
        doc = next((d for d in topics if d in learning._lessons(lang)), None)
        learning.save_error_from_chat_analysis(db, user, error_type=c["code"], document_id=doc, language_code=lang,
                                               source="teacher", commit=False)
        row.error_events_added += 1
        added += 1
    db.commit()
    limit = logic.max_turns(row.age_group)
    logger.info("teacher turn session=%s idx=%d message_chars=%d reply_chars=%d structured=%s corrections=%d dropped=%d "
                "error_events=%d pii_redacted=%s output_filtered=%s truncated=%s question_check=%s reason=%s "
                "questions_before=%d questions_after=%d llm_calls=%d answer_added=%s",
                session_id, next_index, len(content or ""), len(reply), parsed.structured, len(corrections), parsed.dropped,
                added, pii_redacted, blocked is not None, result.truncated, check.action, check.reason or regen_reason or "-",
                questions_before, check.questions_after, llm_calls, unanswered or "-")
    return {"reply": reply, "corrections": corrections, "turn_count": row.turn_count, "max_turns": limit,
            "locked": row.turn_count >= limit, "pii_redacted": pii_redacted, "structured": parsed.structured,
            "question_check": check.action, "regen_reason": regen_category or None}


def end_session(db: Session, user: User, session_id: uuid.UUID) -> dict:
    ensure_enabled()
    row = _own_session(db, user, session_id)
    if row.status == "open":
        _close(db, row, "ended", limits_module.utcnow())
        db.commit()
        logger.info("teacher ended session=%s turns=%d", row.session_id, row.turn_count)
    elif row.summary is None:
        row.summary = _summary_for(db, row)
        db.commit()
    return session_state(db, row)
