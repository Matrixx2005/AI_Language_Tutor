"""Tuần 13 – Lượt 3 & Lượt 4 (G1): kiểm giáo viên ảo bằng LLM THẬT với kịch bản người học CỐ ĐỊNH.

  python scripts/check_teacher_gemini.py --db ai_language_tutor_mig_copy --dry-run
  python scripts/check_teacher_gemini.py --db ai_language_tutor_mig_copy --i-know-real-gemini

An toàn (fail-closed):
- MẶC ĐỊNH TỪ CHỐI mọi lần chạy: bắt buộc `--db` thuộc danh sách DB bản sao đã khai báo (`ALLOWED_COPY_DBS`) và KHÁC DB chính
  đọc từ cấu hình (`get_settings().postgres_db` lẫn `"ai_language_tutor"`), kiểm TRƯỚC KHI khởi tạo bất kỳ client LLM hay kết nối DB nào.
- Chạy thật bắt buộc đồng thời có cờ tường minh `--i-know-real-gemini` VÀ `LLM_PROVIDER=gemini`. Không có cờ nào (kể cả `--dry-run`)
  được phép tắt chốt chặn DB chính; `--dry-run` chỉ in kế hoạch khi `--db` đã là bản sao hợp lệ, không bao giờ gọi LLM.
- TRẦN CỨNG số lời gọi thật (`1..8`, mặc định 8) áp ở lớp bọc `BudgetLLM` cho cả lần chạy, kể cả lần sinh lại;
  cũng ở lớp này, nghỉ ≥ 13 giây trước mọi lời gọi thật (trừ lời gọi đầu), kể cả lần sinh lại.
- H4: mỗi lượt chạy thật được ghi nguyên văn vào docs/tuan-13/gemini_runs/teacher_<ngày giờ UTC>.jsonl (không khóa API, email,
  user_id thật); `--dry-run` không ghi file nào.
- Tạo tài khoản giả lập (`is_synthetic`), xóa sau khi chạy. Bật `TEACHER_ENABLED` chỉ trên bản sao cấu hình trong tiến trình.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
MAIN_DB = "ai_language_tutor"
ALLOWED_COPY_DBS: frozenset[str] = frozenset({"ai_language_tutor_mig_copy", "ai_language_tutor_test"})
MAX_BUDGET = 8
MIN_PAUSE_SECONDS = 13.0
RUNS_DIR = ROOT / "docs" / "tuan-13" / "gemini_runs"  # H4: nhật ký nguyên văn từng lần chạy thật (JSONL, không PII)

PLAN: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("adult", "asking_directions", ("Excuse me, where the library is?", "How many minute to walk there?",
                                    "Is it near of the park?", "OK, I go straight and turn left. Thank you!")),
    ("adult", "ordering_food", ("I want a apple juice and two noodle", "Yes, chicken noodles, please.",
                                "How much it cost?", "No dessert, thank you. Can I have the bill, please?")),
)
PERSONAL = re.compile(r"\b(your (full |real )?name|how old|address|phone|e-?mail|which school|where do you live|password)\b", re.I)


_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_KEY = re.compile(r"\b(?:AIza|AQ\.|sk-|ya29\.)[\w.-]{8,}")
_UUID = re.compile(r"\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b", re.I)


def short_ref(value) -> str:
    """Mã rút gọn một chiều (8 ký tự băm) thay cho user_id/session_id thật."""
    return hashlib.sha256(str(value).encode()).hexdigest()[:8]


def scrub(value):
    """Che mọi chuỗi giống email, khóa API hoặc UUID trước khi ghi nhật ký (đệ quy vào list/dict)."""
    if isinstance(value, str):
        return _UUID.sub("[id]", _KEY.sub("[key]", _EMAIL.sub("[email]", value)))
    if isinstance(value, dict):
        return {k: scrub(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [scrub(v) for v in value]
    return value


def utc_stamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class RunLog:
    """H4: ghi nguyên văn từng lượt của một lần chạy thật vào một file JSONL MỚI (chế độ "x": không bao giờ ghi đè).
    Hai lần chạy cùng giây → thêm hậu tố _2, _3… Ghi và flush từng dòng nên lần chạy dừng giữa chừng vẫn còn dữ liệu."""

    def __init__(self, directory: Path, now: datetime | None = None):
        directory.mkdir(parents=True, exist_ok=True)
        stamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%SZ")
        for n in range(1, 1000):
            path = directory / f"teacher_{stamp}{'' if n == 1 else f'_{n}'}.jsonl"
            try:
                self._file = path.open("x", encoding="utf-8", newline="\n")
            except FileExistsError:
                continue
            self.path = path
            return
        raise FileExistsError(f"không tạo được file nhật ký mới trong {directory}")

    def write(self, **record) -> None:
        self._file.write(json.dumps(scrub(record), ensure_ascii=False) + "\n")
        self._file.flush()

    def close(self) -> None:
        self._file.close()


class BudgetLLM:
    """Bọc LLMService: đếm lời gọi thật; quá `budget` → ném LLMQuotaExhaustedError, KHÔNG gửi tới nhà cung cấp.

    H3: nghỉ ≥ `pause` giây (≥ MIN_PAUSE_SECONDS) kể từ khi lời gọi TRƯỚC kết thúc, trước MỌI lời gọi thật — kể cả lần sinh lại
    trong cùng một lượt. Lời gọi đầu tiên không nghỉ. `clock`/`sleep` tiêm được để test không phải chờ thật.
    """

    consumes_quota = True

    def __init__(self, inner, budget: int, *, pause: float = MIN_PAUSE_SECONDS, clock=None, sleep=None):
        if pause < MIN_PAUSE_SECONDS:
            raise ValueError(f"pause phải ≥ {MIN_PAUSE_SECONDS:g} giây")
        if not 1 <= budget <= MAX_BUDGET:
            raise ValueError(f"budget phải nằm trong 1..{MAX_BUDGET}")
        self.inner, self.budget, self.used = inner, budget, 0
        self.pause = pause
        self._clock = clock or (lambda: time.monotonic())
        self._sleep = sleep or (lambda seconds: time.sleep(seconds))
        self._last_end: float | None = None

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def generate(self, request):
        from app.llm.errors import LLMQuotaExhaustedError

        if self.used >= self.budget:
            raise LLMQuotaExhaustedError("local budget reached")
        if self._last_end is not None:
            wait = self.pause - (self._clock() - self._last_end)
            if wait > 0:
                self._sleep(wait)
        self.used += 1
        try:
            return self.inner.generate(request)
        finally:
            self._last_end = self._clock()


def configured_main_db(settings=None) -> str:
    """Đọc tên DB chính thực tế từ `get_settings()` (không tự đọc `.env`)."""
    if settings is None:
        from app.core.config import get_settings

        settings = get_settings()
    return (getattr(settings, "postgres_db", "") or MAIN_DB).strip() or MAIN_DB


def is_main_db(db_name: str | None, *, main_db: str | None = None) -> bool:
    """Fail-closed: rỗng, trùng `MAIN_DB`, hoặc trùng `postgres_db` trong cấu hình đều coi là DB chính."""
    cleaned = (db_name or "").strip()
    if not cleaned:
        return True
    cfg_main = (main_db if main_db is not None else configured_main_db()).strip() or MAIN_DB
    return cleaned in {MAIN_DB, cfg_main}


def is_allowed_copy_db(db_name: str | None, *, main_db: str | None = None) -> bool:
    """Chỉ chấp nhận DB nằm trong danh sách bản sao đã khai báo VÀ chắc chắn khác DB chính."""
    cleaned = (db_name or "").strip()
    if is_main_db(cleaned, main_db=main_db):
        return False
    return cleaned in ALLOWED_COPY_DBS


def build_real_llm(settings, budget: int) -> BudgetLLM:
    """Khởi tạo client LLM thật bọc trần cứng `BudgetLLM` — chỉ được gọi SAU khi qua mọi chốt chặn."""
    from app.llm import build_llm_service

    return BudgetLLM(build_llm_service(settings), budget)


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
    parser.add_argument("--db", default=None, help="DB bản sao đã khai báo (KHÔNG được là DB chính)")
    parser.add_argument("--i-know-real-gemini", action="store_true",
                        help="Xác nhận tường minh rằng lần chạy này sẽ gọi Gemini thật trên DB bản sao")
    parser.add_argument("--budget", type=int, default=MAX_BUDGET, help=f"số lời gọi thật tối đa (1..{MAX_BUDGET})")
    parser.add_argument("--pause", type=float, default=MIN_PAUSE_SECONDS, help=f"số giây nghỉ giữa hai lời gọi thật, kể cả sinh lại (≥ {MIN_PAUSE_SECONDS:g})")
    parser.add_argument("--scenario", choices=["all", "asking_directions", "ordering_food"], default="all",
                        help="chạy toàn bộ kế hoạch hoặc chỉ 1 kịch bản cố định")
    parser.add_argument("--dry-run", action="store_true", help="chỉ in kế hoạch, không bao giờ khởi tạo hay gọi LLM")
    args = parser.parse_args(argv)

    from app.core.config import get_settings

    base = get_settings()
    main_db_name = configured_main_db(base)

    # Chốt chặn 1 (fail-closed, KHÔNG cờ nào kể cả --dry-run hay --i-know-real-gemini được bỏ qua):
    if not is_allowed_copy_db(args.db, main_db=main_db_name):
        print(
            f"TỪ CHỐI: --db={args.db!r} bị chặn. Phải dùng DB bản sao đã khai báo "
            f"{sorted(ALLOWED_COPY_DBS)} và khác DB chính {main_db_name!r}.",
            file=sys.stderr,
        )
        return 2
    if not 1 <= args.budget <= MAX_BUDGET or args.pause < MIN_PAUSE_SECONDS:
        print(f"TỪ CHỐI: --budget phải trong 1..{MAX_BUDGET} và --pause ≥ {MIN_PAUSE_SECONDS:g}.", file=sys.stderr)
        return 2

    selected_plan = tuple(p for p in PLAN if args.scenario == "all" or p[1] == args.scenario)
    target_db = (args.db or "").strip()
    print(f"Kế hoạch: {sum(len(p[2]) for p in selected_plan)} lượt, trần {args.budget} lời gọi thật, nghỉ {args.pause:g} giây, DB {target_db}")
    for age, scenario, lines in selected_plan:
        print(f"  {scenario} ({age}): {list(lines)}")
    if args.dry_run:
        return 0

    # Chốt chặn 2 (chạy thật): bắt buộc có --i-know-real-gemini VÀ provider là gemini TRƯỚC KHI khởi tạo client LLM.
    if not args.i_know_real_gemini:
        print("TỪ CHỐI: thiếu cờ --i-know-real-gemini. Không khởi tạo client LLM thật.", file=sys.stderr)
        return 2
    if base.llm_provider != "gemini":
        print("TỪ CHỐI: LLM_PROVIDER không phải gemini.", file=sys.stderr)
        return 2

    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session

    from app.models import LearnerProfile, User
    from app.schemas.auth import RegisterRequest
    from app.services import teacher as svc
    from app.services.account import delete_account
    from app.services.auth import register_user
    from app.teacher import logic

    settings = base.model_copy(update={
        "postgres_db": target_db,
        "teacher_enabled": True,
        "llm_max_retries": 0,
        "llm_fallback_model_ids": "",
        "personalized_context": False,
    })
    orig_get_settings = svc.get_settings
    llm = build_real_llm(settings, args.budget)
    llm.pause = args.pause
    print(f"Model: {settings.llm_model_id}")
    log = RunLog(RUNS_DIR)
    stats: list[tuple[str, int]] = []
    engine = create_engine(settings.database_url(), connect_args={"connect_timeout": 5})
    svc.get_settings = lambda: settings
    try:
        with Session(engine) as db:
            for k, (age, scenario, lines) in enumerate(selected_plan, 1):
                email = f"check-teacher-{k}-{uuid.uuid4().hex[:8]}@example.com"
                register_user(db, RegisterRequest(email=email, password=uuid.uuid4().hex, age_group=age))
                user = db.scalar(select(User).where(User.email == email))
                user.is_synthetic = True
                db.get(LearnerProfile, user.user_id).age_group = age
                db.commit()
                db.refresh(user)
                user_ref = user.user_id
                try:
                    s = svc.create_session(db, user, scenario, None)
                    print(f"\n===== {scenario} · {age} =====\n[GV mở đầu, 0 LLM] {s['turns'][0]['content']}")
                    history = [s["turns"][0]["content"]]
                    for i, line in enumerate(lines, 1):
                        before, started = llm.used, utc_stamp()

                        def record(*, reply, action, corrections, **more):
                            log.write(run=log.path.stem, scenario=scenario, age_group=age, user_ref=short_ref(user_ref),
                                      session_ref=short_ref(s["session_id"]), turn=i, learner=line, reply=reply, action=action,
                                      llm_calls=llm.used - before, corrections=corrections,
                                      explain_vi=[c.get("explain_vi", "") for c in corrections],
                                      model_id=settings.llm_model_id, started_at=started, finished_at=utc_stamp(), **more)

                        try:
                            r = svc.send_turn(db, llm, user, uuid.UUID(s["session_id"]), line, None)
                        except Exception as exc:  # noqa: BLE001 — in mã lỗi, chạy tiếp lượt sau
                            db.rollback()
                            code = getattr(exc, "code", type(exc).__name__)
                            record(reply=None, action="error", corrections=[], error_code=code)
                            print(f"  Lượt {i} HỌC VIÊN: {line!r}\n  Lượt {i} LỖI: {code}")
                            stats.append(("error", llm.used - before))
                            continue
                        calls = llm.used - before
                        stats.append((r["question_check"], calls))
                        record(reply=r["reply"], action=r["question_check"], corrections=r["corrections"],
                               structured=r["structured"], regen_reason=r.get("regen_reason"))
                        print(f"  Lượt {i} HỌC VIÊN: {line!r}\n  Lượt {i} GIÁO VIÊN: {r['reply']}")
                        for c in r["corrections"]:
                            print(f"     SỬA: {c['wrong']!r} -> {c['right']!r} [{c['code']}] · giải thích: {c.get('explain_vi')}")
                        regen_note = f" · regen_reason={r.get('regen_reason')}" if r.get("regen_reason") else ""
                        print(f"     action={r['question_check']} · lời gọi thật={calls} · structured={r['structured']}{regen_note}")
                        limit = logic.max_reply_words(age)
                        print(f"     tự chấm (máy): {self_check(r['reply'], logic.asked_questions(history), limit)}")
                        history.append(r["reply"])
                    svc.end_session(db, user, uuid.UUID(s["session_id"]))
                finally:
                    found = db.scalar(select(User).where(User.email == email))
                    if found is not None:
                        delete_account(db, found)
    finally:
        svc.get_settings = orig_get_settings
        engine.dispose()
        log.close()
    actions = {a: sum(1 for x, _ in stats if x == a) for a in sorted({x for x, _ in stats})}
    print(f"\nTổng lời gọi thật: {llm.used}/{args.budget} · action: {actions} · lời gọi/lượt: {[c for _, c in stats]}")
    print(f"Nhật ký JSONL: {log.path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
