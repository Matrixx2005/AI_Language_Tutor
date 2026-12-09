"""Tuần 7B — B4: thử tải nhẹ bằng httpx (không cài thêm công cụ), LLM GIẢ, DB TEST.

Script tự khởi động một backend riêng (uvicorn, 1 worker, cổng 8100) với biến môi trường ghi đè — KHÔNG sửa .env:
LLM_PROVIDER=fake, POSTGRES_DB=<DB test>. Tạo trước N tài khoản giả lập (is_synthetic) và 6 bài tập chấm bằng quy tắc trong DB test,
rồi mô phỏng 5/10/20 người dùng đồng thời; mỗi người lặp: lấy bài → nộp bài → dashboard → chat (hybrid, LLM giả) trong T giây.
Đo p50/p95/p99 theo endpoint, tỷ lệ lỗi, mã 429 và thời điểm 429 đầu tiên, RAM backend (tasklist) và Qdrant (docker stats).
--qdrant-down: dừng container Qdrant trước khi đo (kiểm tra hạ cấp RAG → llm_only), luôn khởi động lại ở cuối.

CẢNH BÁO: đo trên MÁY CÁ NHÂN (CPU, Windows), backend + PostgreSQL + Qdrant + BGE-M3 cùng một máy → KHÔNG đại diện máy chủ thật.

  python scripts/load_test.py --users 5,10,20 --seconds 30
  python scripts/load_test.py --users 10 --seconds 30 --qdrant-down
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

import eval_common as ec  # noqa: E402

PORT = 8100
BASE = f"http://127.0.0.1:{PORT}/api/v1"
PASSWORD = "load-test-mat-khau-1"
MARK = "load-test"
QDRANT_CONTAINER = "ai_language_tutor-qdrant-1"


def prepare(n_users: int) -> None:
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session

    from app.core.config import get_settings
    from app.core.languages import get_language_config
    from app.exercises.validators import content_hash
    from app.models import Exercise, User
    from app.schemas.auth import RegisterRequest
    from app.services.auth import register_user

    cfg = get_language_config("en")
    engine = create_engine(get_settings().database_url(test=True))
    with Session(engine) as db:
        for i in range(n_users):
            email = f"load{i:02d}@example.com"
            if db.scalar(select(User).where(User.email == email)) is None:
                register_user(db, RegisterRequest(email=email, password=PASSWORD, age_group="adult"))
                db.scalar(select(User).where(User.email == email)).is_synthetic = True
        for i, word in enumerate(("a", "an", "the", "is", "are", "am")):
            payload = {"sentence": f"Load test {i}: ___ ."}
            h = content_hash("en", "cloze", payload, cfg)
            if db.scalar(select(Exercise).where(Exercise.content_hash == h)) is None:
                db.add(Exercise(language_code="en", level_code="A1", exercise_type="cloze", document_id="gram-en-a1-articles-003", topic="t",
                                error_type="article", prompt_payload=payload, answer_key={"accepted": [word]}, explanation="e", content_hash=h,
                                validation_status="validated", generation_meta={"model_id": MARK}))
        db.commit()
    engine.dispose()


def cleanup(n_users: int) -> None:
    from sqlalchemy import create_engine, delete
    from sqlalchemy.orm import Session

    from app.core.config import get_settings
    from app.models import Exercise, ExerciseAttempt
    from seed_demo import cleanup as remove_user

    engine = create_engine(get_settings().database_url(test=True))
    with Session(engine) as db:
        for i in range(n_users):
            remove_user(db, f"load{i:02d}@example.com")
        ids = [e.exercise_id for e in db.query(Exercise).filter(Exercise.generation_meta["model_id"].astext == MARK)]
        if ids:
            db.execute(delete(ExerciseAttempt).where(ExerciseAttempt.exercise_id.in_(ids)))
            db.execute(delete(Exercise).where(Exercise.exercise_id.in_(ids)))
        db.commit()
    engine.dispose()


def start_backend() -> subprocess.Popen:
    from app.core.config import get_settings

    env = dict(os.environ, LLM_PROVIDER="fake", GEMINI_API_KEY="", POSTGRES_DB=get_settings().postgres_test_db, RAG_MODE="hybrid",
               PYTHONIOENCODING="utf-8", HF_HUB_OFFLINE="1")
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--app-dir", "backend", "--host", "127.0.0.1", "--port", str(PORT),
                             "--log-level", "warning"], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(120):
        try:
            if httpx.get(f"http://127.0.0.1:{PORT}/health", timeout=1).status_code == 200:
                return proc
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    proc.kill()
    raise SystemExit("Backend thử tải không khởi động được.")


def rss_mb(pid: int) -> float | None:
    """Working set (MB) của CẢ CÂY tiến trình: trên Windows `.venv\\Scripts\\python.exe` chỉ là trình khởi chạy, tiến trình
    Python thật (uvicorn) là tiến trình con — đo riêng PID gốc chỉ được ~4 MB (lỗi đo của lần chạy đầu)."""
    ps = ("$ids=@(" + str(pid) + "); $q=@(" + str(pid) + "); while($q.Count){$c=@(Get-CimInstance Win32_Process -Filter \"ParentProcessId=$($q[0])\" "
          "| Select-Object -ExpandProperty ProcessId); $q=@($q | Select-Object -Skip 1)+$c; $ids+=$c}; "
          "(Get-Process -Id $ids -ErrorAction SilentlyContinue | Measure-Object WorkingSet64 -Sum).Sum")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout.strip()
    return round(int(out) / 1024 / 1024, 1) if out.isdigit() else None


def qdrant_mem() -> str | None:
    out = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", QDRANT_CONTAINER], capture_output=True, text=True)
    return out.stdout.strip() or None


async def user_loop(client: httpx.AsyncClient, i: int, deadline: float, t0: float, rows: list[dict]) -> None:
    r = await client.post(f"{BASE}/auth/login", json={"email": f"load{i:02d}@example.com", "password": PASSWORD})
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    sid = (await client.post(f"{BASE}/chat/sessions", headers=h)).json()["session_id"]

    async def call(name: str, method: str, url: str, **kw):
        started = time.perf_counter()
        try:
            resp = await client.request(method, url, headers=h, **kw)
            status, body = resp.status_code, resp
        except httpx.HTTPError as exc:
            status, body = 0, None
            kw["error"] = type(exc).__name__
        rows.append({"endpoint": name, "status": status, "ms": (time.perf_counter() - started) * 1000, "t": time.perf_counter() - t0})
        return body

    while time.perf_counter() < deadline:
        nxt = await call("GET /exercises/next", "GET", f"{BASE}/exercises/next")
        if nxt is not None and nxt.status_code == 200:
            await call("POST /attempts", "POST", f"{BASE}/exercises/{nxt.json()['exercise_id']}/attempts", json={"answer": {"text": "an"}})
        await call("GET /dashboard", "GET", f"{BASE}/dashboard")
        chat = await call("POST chat (hybrid, fake)", "POST", f"{BASE}/chat/sessions/{sid}/messages",
                          json={"content": "Khi nào dùng a và an?", "rag_mode": "hybrid"})
        if chat is not None and chat.status_code == 200 and chat.json()["assistant_message"].get("rag_fallback"):
            rows[-1]["rag_fallback"] = True


def summarize(rows: list[dict], users: int, seconds: float) -> dict:
    out = {"users": users, "seconds": seconds, "requests": len(rows), "rps": round(len(rows) / seconds, 1), "by_endpoint": {}}
    for name in sorted({r["endpoint"] for r in rows}):
        rs = [r for r in rows if r["endpoint"] == name]
        ok = [r["ms"] for r in rs if 200 <= r["status"] < 300]
        first_429 = min((r["t"] for r in rs if r["status"] == 429), default=None)
        out["by_endpoint"][name] = {
            "n": len(rs), "ok": len(ok), "429": sum(r["status"] == 429 for r in rs),
            "errors_5xx_or_network": sum(r["status"] == 0 or r["status"] >= 500 for r in rs),
            "error_rate_non_429": round(sum(1 for r in rs if not (200 <= r["status"] < 300) and r["status"] != 429) / len(rs), 4),
            "p50_ms": round(ec.percentile(ok, 0.5) or 0, 1), "p95_ms": round(ec.percentile(ok, 0.95) or 0, 1), "p99_ms": round(ec.percentile(ok, 0.99) or 0, 1),
            "first_429_at_s": round(first_429, 1) if first_429 is not None else None,
            "rag_fallback": sum(1 for r in rs if r.get("rag_fallback")),
        }
    return out


async def run_level(users: int, seconds: float) -> list[dict]:
    rows: list[dict] = []
    t0 = time.perf_counter()
    async with httpx.AsyncClient(timeout=60) as client:
        await asyncio.gather(*(user_loop(client, i, t0 + seconds, t0, rows) for i in range(users)))
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--users", default="5,10,20")
    parser.add_argument("--seconds", type=float, default=30)
    parser.add_argument("--qdrant-down", action="store_true")
    args = parser.parse_args()
    levels = [int(x) for x in args.users.split(",")]
    n = max(levels)
    prepare(n)
    proc = start_backend()
    results = []
    try:
        # Khởi động nóng: nạp BGE-M3 + BM25 trước khi đo (không tính).
        asyncio.run(run_level(1, 5))
        if args.qdrant_down:
            subprocess.run(["docker", "stop", QDRANT_CONTAINER], capture_output=True)
        idle_rss = rss_mb(proc.pid)
        for users in levels:
            # Bộ giới hạn theo phút nằm trong bộ nhớ của backend; nghỉ 61 giây để mỗi mức bắt đầu "sạch".
            time.sleep(61)
            rows = asyncio.run(run_level(users, args.seconds))
            summary = summarize(rows, users, args.seconds)
            summary["backend_rss_mb_after"] = rss_mb(proc.pid)
            summary["qdrant_mem"] = qdrant_mem()
            results.append(summary)
            print(json.dumps({k: v for k, v in summary.items() if k != "by_endpoint"}, ensure_ascii=False))
            for name, s in summary["by_endpoint"].items():
                print(f"   {name:28s} n={s['n']:4d} ok={s['ok']:4d} 429={s['429']:3d} lỗi={s['errors_5xx_or_network']:3d} "
                      f"p50={s['p50_ms']}ms p95={s['p95_ms']}ms p99={s['p99_ms']}ms first429={s['first_429_at_s']} fallback={s['rag_fallback']}")
    finally:
        proc.terminate()
        proc.wait(timeout=30)
        if args.qdrant_down:
            subprocess.run(["docker", "start", QDRANT_CONTAINER], capture_output=True)
        cleanup(n)
    out = {"run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "llm": "fake", "qdrant_down": args.qdrant_down,
           "machine_note": "Máy cá nhân Windows, CPU; backend 1 worker + PostgreSQL + Qdrant (Docker) + BGE-M3 trên cùng máy. KHÔNG đại diện máy chủ.",
           "backend_rss_mb_idle_after_warmup": idle_rss, "levels": results}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = ROOT / "experiments" / f"load_{'qdrant_down_' if args.qdrant_down else ''}{stamp}.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Đã lưu {path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
