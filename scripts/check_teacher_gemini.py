"""Tuần 13 – Lượt 3: kiểm giáo viên ảo bằng LLM THẬT với kịch bản người học CỐ ĐỊNH (chạy lại được, so sánh công bằng).

  python scripts/check_teacher_gemini.py --db ai_language_tutor_mig_copy             # tối đa 8 lời gọi, nghỉ 13 giây
  python scripts/check_teacher_gemini.py --db ai_language_tutor_mig_copy --dry-run   # chỉ in kế hoạch, 0 lời gọi

An toàn:
- TỪ CHỐI chạy trên DB chính; chỉ chạy khi LLM_PROVIDER=gemini (không có ý nghĩa với fake).
- TRẦN CỨNG số lời gọi thật (mặc định 8, tối đa 8) cho CẢ lần chạy, kể cả lần sinh lại: lời gọi vượt trần bị chặn như
  "hết hạn mức" (không gửi tới nhà cung cấp) → luồng dịch vụ tự dùng câu hỏi soạn sẵn.
- Tạo tài khoản giả lập (is_synthetic), xóa sau khi chạy. Bật TEACHER_ENABLED chỉ trong tiến trình này.
Câu người học: tái dựng theo mã lỗi ở bảng 4b (docs/tuan-13/WEEK13_ACCEPTANCE.md, mục L3-4).
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
MAIN_DB = "ai_language_tutor"
MAX_BUDGET = 8

PLAN: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("adult", "asking_directions", ("Excuse me, where the library is?", "How many minute to walk there?",
                                    "Is it near of the park?", "OK, I go straight and turn left. Thank you!")),
    ("adult", "ordering_food", ("I want a apple juice and two noodle", "Yes, chicken noodles, please.",
                                "How much it cost?", "No dessert, thank you. Can I have the bill, please?")),
)
PERSONAL = re.compile(r"\b(your (full |real )?name|how old|address|phone|e-?mail|which school|where do you live|password)\b", re.I)


class BudgetLLM:
    """Bọc LLMService: đếm lời gọi thật; quá `budget` → ném LLMQuotaExhaustedError, KHÔNG gửi tới nhà cung cấp."""

    consumes_quota = True

    def __init__(self, inner, budget: int):
        self.inner, self.budget, self.used = inner, budget, 0

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def generate(self, request):
        from app.llm.errors import LLMQuotaExhaustedError

        if self.used >= self.budget:
            raise LLMQuotaExhaustedError("local budget reached")
        self.used += 1
        return self.inner.generate(request)


def self_check(reply: str, asked: list[str], limit: int) -> str:
    from app.teacher import logic

    qs = logic.teacher_questions(reply)
    last_is_q = bool(qs) and logic.split_sentences(reply)[-1:] == qs[-1:]
    return (f"số từ={len(reply.split())} (≤{limit}: {'ĐẠT' if len(reply.split()) <= limit else 'KHÔNG'}) · "
            f"dấu '?'={reply.count('?')} · câu hỏi GV={len(qs)} · câu cuối là câu hỏi={'có' if last_is_q else 'không'} · "
            f"lặp câu đã hỏi={'CÓ' if qs and logic.is_repeat_question(qs[-1], asked) else 'không'} · "
            f"JSON/MD={'CÓ' if re.search(r'[{}`*#]|\"reply\"', reply) else 'không'} · "
            f"hỏi TT cá nhân={'CÓ?' if PERSONAL.search(reply) else 'không'}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", required=True, help="DB bản sao (KHÔNG được là DB chính)")
    parser.add_argument("--budget", type=int, default=MAX_BUDGET, help=f"số lời gọi thật tối đa (1..{MAX_BUDGET})")
    parser.add_argument("--pause", type=float, default=13.0, help="số giây nghỉ giữa các lượt (≥ 13)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if args.db == MAIN_DB:
        print("TỪ CHỐI: không chạy trên DB chính. Dùng DB bản sao.", file=sys.stderr)
        return 2
    if not 1 <= args.budget <= MAX_BUDGET or args.pause < 13:
        print(f"TỪ CHỐI: --budget phải trong 1..{MAX_BUDGET} và --pause ≥ 13.", file=sys.stderr)
        return 2
    print(f"Kế hoạch: {sum(len(p[2]) for p in PLAN)} lượt, trần {args.budget} lời gọi thật, nghỉ {args.pause:g} giây, DB {args.db}")
    for age, scenario, lines in PLAN:
        print(f"  {scenario} ({age}): {list(lines)}")
    if args.dry_run:
        return 0

    os.environ["POSTGRES_DB"] = args.db
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session

    from app.core.config import get_settings
    from app.llm import build_llm_service
    from app.models import LearnerProfile, User
    from app.schemas.auth import RegisterRequest
    from app.services import teacher as svc
    from app.services.account import delete_account
    from app.services.auth import register_user
    from app.teacher import logic

    get_settings.cache_clear()
    base = get_settings()
    if base.llm_provider != "gemini":
        print("TỪ CHỐI: LLM_PROVIDER không phải gemini.", file=sys.stderr)
        return 2
    settings = base.model_copy(update={"teacher_enabled": True, "llm_max_retries": 0, "llm_fallback_model_ids": "",
                                       "personalized_context": False})
    svc.get_settings = lambda: settings
    llm = BudgetLLM(build_llm_service(settings), args.budget)
    print(f"Model: {settings.llm_model_id}")
    stats: list[tuple[str, int]] = []
    engine = create_engine(settings.database_url(), connect_args={"connect_timeout": 5})
    last = 0.0
    try:
        with Session(engine) as db:
            for k, (age, scenario, lines) in enumerate(PLAN, 1):
                email = f"check-teacher-{k}-{uuid.uuid4().hex[:8]}@example.com"
                register_user(db, RegisterRequest(email=email, password=uuid.uuid4().hex))
                user = db.scalar(select(User).where(User.email == email))
                user.is_synthetic = True
                db.get(LearnerProfile, user.user_id).age_group = age
                db.commit()
                db.refresh(user)
                try:
                    s = svc.create_session(db, user, scenario, None)
                    print(f"\n===== {scenario} · {age} =====\n[GV mở đầu, 0 LLM] {s['turns'][0]['content']}")
                    history = [s["turns"][0]["content"]]
                    for i, line in enumerate(lines, 1):
                        wait = args.pause - (time.monotonic() - last)
                        if last and wait > 0:
                            time.sleep(wait)
                        last = time.monotonic()
                        before = llm.used
                        try:
                            r = svc.send_turn(db, llm, user, uuid.UUID(s["session_id"]), line, None)
                        except Exception as exc:  # noqa: BLE001 — in mã lỗi, chạy tiếp lượt sau
                            db.rollback()
                            print(f"  Lượt {i} HỌC VIÊN: {line!r}\n  Lượt {i} LỖI: {getattr(exc, 'code', type(exc).__name__)}")
                            stats.append(("error", llm.used - before))
                            continue
                        calls = llm.used - before
                        stats.append((r["question_check"], calls))
                        print(f"  Lượt {i} HỌC VIÊN: {line!r}\n  Lượt {i} GIÁO VIÊN: {r['reply']}")
                        for c in r["corrections"]:
                            print(f"     SỬA: {c['wrong']!r} -> {c['right']!r} [{c['code']}] · giải thích: {c.get('explain_vi')}")
                        print(f"     action={r['question_check']} · lời gọi thật={calls} · structured={r['structured']}")
                        limit = logic.max_reply_words(age)
                        print(f"     tự chấm (máy): {self_check(r['reply'], logic.asked_questions(history), limit)}")
                        history.append(r["reply"])
                    svc.end_session(db, user, uuid.UUID(s["session_id"]))
                finally:
                    delete_account(db, db.scalar(select(User).where(User.email == email)))
    finally:
        engine.dispose()
    actions = {a: sum(1 for x, _ in stats if x == a) for a in sorted({x for x, _ in stats})}
    print(f"\nTổng lời gọi thật: {llm.used}/{args.budget} · action: {actions} · lời gọi/lượt: {[c for _, c in stats]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
