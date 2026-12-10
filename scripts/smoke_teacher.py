"""Tuần 13 (B5) — smoke e2e Giáo viên ảo QUA HTTP THẬT với FakeLLM (0 lời gọi LLM thật).

  python scripts/smoke_teacher.py --db ai_language_tutor_mig_copy      # DB bản sao / DB test (đã migrate head)

Dựng uvicorn trong tiến trình (cổng ngẫu nhiên 127.0.0.1), thay LLM bằng FakeLLM có kịch bản, bật TEACHER_ENABLED
chỉ cho tiến trình này. Luồng: đăng ký tài khoản giả lập → tạo phiên → 5 lượt → kết thúc → kiểm ErrorEvent(source=teacher)
và gợi ý luyện (POST /practice/sets) → xóa tài khoản giả lập (trừ khi --keep). TỪ CHỐI chạy trên DB chính.
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import socket
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
MAIN_DB = "ai_language_tutor"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", required=True, help="tên DB đích (KHÔNG được là DB chính)")
    parser.add_argument("--keep", action="store_true", help="giữ lại tài khoản giả lập sau khi chạy")
    args = parser.parse_args()
    if args.db == MAIN_DB:
        print("TỪ CHỐI: không chạy smoke trên DB chính. Dùng DB test hoặc bản sao.", file=sys.stderr)
        return 2
    os.environ.update({"POSTGRES_DB": args.db, "LLM_PROVIDER": "fake", "TEACHER_ENABLED": "true", "RAG_MODE": "llm_only"})

    import httpx
    import uvicorn
    from sqlalchemy import func, select

    from app.api.deps import get_llm
    from app.core.config import get_settings
    from app.db.session import get_sessionmaker
    from app.llm.fake import FakeLLM, Reply
    from app.llm.service import LLMService
    from app.main import create_app
    from app.models import ErrorEvent, TeacherSession, User
    from app.services.account import delete_account

    get_settings.cache_clear()
    SessionLocal = get_sessionmaker()
    settings = get_settings()
    assert settings.postgres_db == args.db != MAIN_DB and settings.teacher_enabled and settings.llm_provider == "fake"

    def j(reply, corrections=()):
        return Reply(json.dumps({"reply": reply, "corrections": list(corrections)}))

    script = [
        j("You would like rice. What drink do you want?", [{"wrong": "I want rice", "right": "I would like rice", "code": "word_choice_literal"}]),
        j("An apple juice, nice! Do you want soup too?", [{"wrong": "a apple juice", "right": "an apple juice", "code": "article"}]),
        Reply('{"reply": "Yes, the soup is hot. What', truncated=True),  # JSON bị cắt dở → không được lộ ra
        j("Hot soup, yes! What size would you like?"),  # G5: lần sinh lại duy nhất cứu lượt JSON hỏng
        j("She likes noodles. Is your sister hungry now?", [{"wrong": "She like", "right": "She likes", "code": "subject_verb_agreement"},
                                                             {"wrong": "x", "right": "y", "code": "invented_code"}]),
        j("Here is the bill. Thank you! Anything else?", [{"wrong": "a apple", "right": "an apple", "code": "article"}]),
    ]
    fake = FakeLLM(script, default=j("OK. What else?"))
    app = create_app()
    app.dependency_overrides[get_llm] = lambda: LLMService(fake, model="fake-model", max_retries=0, sleep=lambda _: None)
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.1)
    base = f"http://127.0.0.1:{port}/api/v1"
    email = f"smoke-teacher-{secrets.token_hex(4)}@example.com"
    password = "smoke-" + secrets.token_hex(8)
    failures: list[str] = []

    def check(cond: bool, label: str) -> None:
        print(("  ĐẠT  " if cond else "  LỖI  ") + label)
        if not cond:
            failures.append(label)

    try:
        with httpx.Client(base_url=base, timeout=20) as http:
            print(f"Máy chủ: {base} · DB={args.db} · LLM=FakeLLM (kịch bản {len(script)} bước)")
            check(http.get("/system/status").json()["features"]["teacher"] is True, "GET /system/status features.teacher = true")
            assert http.post("/auth/register", json={"email": email, "password": password, "age_group": "adult"}).status_code == 201
            with SessionLocal() as db:
                db.scalar(select(User).where(User.email == email)).is_synthetic = True
                db.commit()
            token = http.post("/auth/login", json={"email": email, "password": password}).json()["access_token"]
            h = {"Authorization": f"Bearer {token}"}
            sc = http.get("/teacher/scenarios", headers=h).json()
            print(f"Kịch bản: {[s['scenario_id'] for s in sc['scenarios']]} · nhóm tuổi={sc['age_group']} · tối đa {sc['max_turns']} lượt")
            r = http.post("/teacher/sessions", headers=h, json={"scenario_id": "ordering_food"})
            check(r.status_code == 201, f"POST /teacher/sessions → {r.status_code}")
            s = r.json()
            print(f"  Giáo viên (mở đầu, 0 LLM): {s['turns'][0]['content']}")
            print(f"  Mục tiêu: {[g['label_vi'] for g in s['goals']]}")
            user_lines = ["I want rice please", "a apple juice and water", "yes soup", "My sister she like noodles",
                          "I want a apple, my email is me@example.com"]
            for i, line in enumerate(user_lines, 1):
                r = http.post(f"/teacher/sessions/{s['session_id']}/turn", headers=h, json={"content": line})
                body = r.json()
                print(f"  Lượt {i} [{r.status_code}] học viên: {line!r}")
                print(f"           giáo viên: {body.get('reply')!r} · sửa lỗi={[c['code'] for c in body.get('corrections', [])]} "
                      f"· {body.get('turn_count')}/{body.get('max_turns')} · pii_redacted={body.get('pii_redacted')}")
                check(r.status_code == 200 and "{" not in body["reply"] and '"reply"' not in body["reply"], f"lượt {i}: 200 và không lộ JSON thô")
            check(len(fake.calls) == 6, f"đúng 6 lời gọi LLM cho 5 lượt: lượt 3 JSON hỏng nên sinh lại 1 lần (thực tế {len(fake.calls)})")
            check("me@example.com" not in fake.calls[-1].request.messages[-1].content, "email bị che trước khi gửi LLM")
            end = http.post(f"/teacher/sessions/{s['session_id']}/end", headers=h).json()
            summ = end["summary"]
            print(f"Tóm tắt: lượt={summ['turns']}/{summ['max_turns']} · lỗi chính={[(e['code'], e['count']) for e in summ['top_errors']]} "
                  f"· mục tiêu={[(g['label_vi'], g['used_words']) for g in summ['goals']]}")
            check(end["status"] == "ended" and summ["turns"] == 5, "kết thúc: status=ended, 5 lượt")
            check([e["code"] for e in summ["top_errors"]] == ["article", "subject_verb_agreement", "word_choice_literal"],
                  "top lỗi tất định: article(2) > subject_verb_agreement(1) = word_choice_literal(1) xếp theo tên")
            check("invented_code" not in json.dumps(summ), "mã lỗi lạ bị bỏ")
            with SessionLocal() as db:
                uid = db.scalar(select(User.user_id).where(User.email == email))
                n = db.scalar(select(func.count()).select_from(ErrorEvent).where(ErrorEvent.user_id == uid, ErrorEvent.source == "teacher"))
                added = db.scalar(select(TeacherSession.error_events_added).where(TeacherSession.user_id == uid))
            print(f"ErrorEvent(source='teacher') trong DB: {n} · teacher_sessions.error_events_added={added}")
            check(n == 3 and added == 3, "ErrorEvent: 4 sửa lỗi hợp lệ nhưng chỉ cộng tối đa 3 lần/phiên")
            body = summ["top_errors"][0]["practice"]
            r = http.request(body["method"], body["path"].removeprefix("/api/v1"), headers=h, json=body["body"])
            got = r.json()
            print(f"Gợi ý luyện: {body['method']} {body['path']} {body['body']} → {r.status_code}, "
                  f"{len(got.get('exercises', []))} bài, target={got.get('target_error_type', got.get('target'))}")
            check(r.status_code == 201, "POST /practice/sets từ gợi ý tóm tắt → 201")
            r = http.post(f"/teacher/sessions/{s['session_id']}/turn", headers=h, json={"content": "more"})
            check(r.status_code == 409, f"gửi lượt sau khi kết thúc → 409 {r.json()['error']['code']}")
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        if not args.keep:
            with SessionLocal() as db:
                user = db.scalar(select(User).where(User.email == email))
                if user is not None:
                    delete_account(db, user)
                    print("Đã xóa tài khoản giả lập.")
    print("KẾT QUẢ: " + ("ĐẠT toàn bộ" if not failures else f"LỖI {len(failures)} mục: {failures}"))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
