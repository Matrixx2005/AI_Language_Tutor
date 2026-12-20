"""Lint Python (sau đăng ký): ruff với ruff.toml ở gốc dự án phải sạch. Thiếu ruff (chưa cài requirements-dev) → bỏ qua."""
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.skipif(importlib.util.find_spec("ruff") is None, reason="chưa cài ruff (pip install -r backend/requirements-dev.txt)")
def test_ruff_is_clean():
    result = subprocess.run([sys.executable, "-m", "ruff", "check", "--no-cache", "backend", "scripts", "streamlit_app"],
                            cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 0, result.stdout[-3000:]
