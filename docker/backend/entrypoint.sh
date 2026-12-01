#!/bin/sh
set -eu

# Khóa migration bằng PostgreSQL advisory lock (tránh xung đột nếu có 2 container khởi động cùng lúc)
python - <<'PY'
import os, sys, time
sys.path.insert(0, "/app/backend")
from sqlalchemy import create_engine, text
from app.core.config import get_settings

url = get_settings().database_url(test=False)
engine = create_engine(url, connect_args={"connect_timeout": 5})
for attempt in range(20):
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT pg_advisory_lock(8421008)"))
            try:
                import subprocess
                subprocess.run(["alembic", "upgrade", "head"], cwd="/app/backend", check=True)
            finally:
                conn.execute(text("SELECT pg_advisory_unlock(8421008)"))
        break
    except Exception as exc:
        if attempt == 19:
            raise
        print(f"Đợi PostgreSQL ({attempt + 1}/20): {type(exc).__name__}", flush=True)
        time.sleep(2)
PY

exec uvicorn app.main:app --app-dir /app/backend --host 0.0.0.0 --port 8000 --workers 1
