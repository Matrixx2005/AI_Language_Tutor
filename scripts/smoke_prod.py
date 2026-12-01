"""Tuần 8 (B2'): kiểm tra nhanh bản triển khai (smoke_prod.py) — không sửa dữ liệu thật, không gọi Gemini.

Chạy:
  python scripts/smoke_prod.py --base-url http://127.0.0.1:8000
  python scripts/smoke_prod.py --base-url https://your-app.vercel.app
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request


def fetch(url: str) -> tuple[int, dict[str, str], str]:
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:  # noqa: S310
            headers = {k.lower(): v for k, v in resp.headers.items()}
            return resp.status, headers, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as err:
        headers = {k.lower(): v for k, v in err.headers.items()}
        return err.code, headers, err.read().decode("utf-8", errors="replace")


def run_checks(base_url: str) -> list[tuple[str, bool, str]]:
    base = base_url.rstrip("/")
    checks: list[tuple[str, bool, str]] = []

    st, hdrs, body = fetch(f"{base}/health")
    ok_health = st == 200 and '"ok"' in body
    checks.append(("GET /health == 200 ok", ok_health, f"status={st}"))

    has_sec = hdrs.get("x-content-type-options") == "nosniff" and hdrs.get("x-frame-options") == "DENY"
    checks.append(("Security headers (nosniff, DENY)", has_sec, f"nosniff={hdrs.get('x-content-type-options')}"))

    st2, _, body2 = fetch(f"{base}/api/v1/system/status")
    try:
        data = json.loads(body2)
    except Exception:
        data = {}
    ok_status = st2 == 200 and "database" in data and "invite_required" in data
    checks.append(("GET /api/v1/system/status (có invite_required)", ok_status, f"status={st2} db={data.get('database')} invite={data.get('invite_required')}"))

    st3, _, _ = fetch(f"{base}/api/v1/profile/me")
    checks.append(("GET /api/v1/profile/me chưa đăng nhập == 401", st3 == 401, f"status={st3}"))

    st4, _, _ = fetch(f"{base}/api/v1/account/export")
    checks.append(("GET /api/v1/account/export chưa đăng nhập == 401", st4 == 401, f"status={st4}"))
    return checks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    args = parser.parse_args(argv)
    checks = run_checks(args.base_url)
    failed = 0
    for name, ok, detail in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {name} ({detail})")
        if not ok:
            failed += 1
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
