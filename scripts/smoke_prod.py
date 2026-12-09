"""Tuần 8 (B6'): smoke test đầy đủ vòng học qua BASE_URL (localhost / tunnel / Vercel rewrite).

Luồng kiểm tra:
  /health → /system/status → đăng ký (kèm mã mời nếu có) → đăng nhập (kiểm Set-Cookie HttpOnly + alt_csrf) →
  placement (start/submit/apply) → /exercises/next → nộp bài → /review/due → /dashboard →
  chat (mặc định bỏ qua nếu backend đang dùng Gemini thật, trừ khi truyền --real-llm) →
  /feedback → ALWAYS dọn dẹp bằng POST /api/v1/account/delete (kể cả khi lỗi giữa chừng).

Ví dụ:
  python scripts/smoke_prod.py --base-url https://your-app.vercel.app --invite-code DEMO-2026
  python scripts/smoke_prod.py --base-url http://127.0.0.1:8000 --real-llm
"""
from __future__ import annotations

import argparse
import http.cookiejar
import json
import secrets
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

VERCEL_PLACEHOLDER = "REPLACE_WITH_YOUR_TUNNEL_DOMAIN"


def check_vercel_rewrite_placeholder(vercel_json_path: Path) -> tuple[bool, str]:
    """Tuần 9 (vá sau 3): báo FAIL nếu frontend/vercel.json vẫn còn placeholder tunnel."""
    if not vercel_json_path.is_file():
        return False, f"Không tìm thấy {vercel_json_path}"
    raw = vercel_json_path.read_text(encoding="utf-8")
    if VERCEL_PLACEHOLDER in raw:
        return False, f"Còn placeholder {VERCEL_PLACEHOLDER} trong {vercel_json_path.name} — hãy thay bằng tên miền tunnel thật!"
    return True, "vercel.json không còn placeholder"


@dataclass
class HttpResponse:
    status: int
    headers: dict[str, str]
    set_cookies: list[str] = field(default_factory=list)
    body: str = ""

    def json(self) -> Any:
        try:
            return json.loads(self.body)
        except Exception:
            return {}


class UrllibTransport:
    """HTTP client giữ cookie tự động qua CookieJar và đọc đủ mọi dòng Set-Cookie."""

    def __init__(self, timeout: float = 20.0) -> None:
        self.timeout = timeout
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def request(self, method: str, url: str, headers: dict[str, str] | None = None, json_body: Any = None) -> HttpResponse:
        hdrs = {"Accept": "application/json", **(headers or {})}
        data = None
        if json_body is not None:
            data = json.dumps(json_body).encode("utf-8")
            hdrs["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=hdrs, method=method.upper())
        try:
            with self.opener.open(req, timeout=self.timeout) as resp:  # noqa: S310
                raw_cookies = resp.headers.get_all("Set-Cookie") or []
                lower_hdrs = {k.lower(): v for k, v in resp.headers.items()}
                return HttpResponse(resp.status, lower_hdrs, raw_cookies, resp.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as err:
            raw_cookies = err.headers.get_all("Set-Cookie") or []
            lower_hdrs = {k.lower(): v for k, v in err.headers.items()}
            return HttpResponse(err.code, lower_hdrs, raw_cookies, err.read().decode("utf-8", errors="replace"))


def parse_csrf_from_set_cookies(set_cookies: list[str]) -> tuple[bool, str | None]:
    """Kiểm tra có `alt_session` với cờ `HttpOnly` và trích giá trị `alt_csrf`."""
    has_httponly_session = False
    csrf_token: str | None = None
    for header in set_cookies:
        lower = header.lower()
        if lower.startswith("alt_session=") and "httponly" in lower:
            has_httponly_session = True
        if lower.startswith("alt_csrf="):
            first = header.split(";", 1)[0]
            csrf_token = first.split("=", 1)[1].strip()
    return has_httponly_session, csrf_token


def run_smoke(
    base_url: str,
    *,
    invite_code: str | None = None,
    real_llm: bool = False,
    vercel_json_path: Path | None = None,
    transport: Callable[[str, str, dict[str, str] | None, Any], HttpResponse] | None = None,
) -> list[tuple[str, bool, str]]:
    base = base_url.rstrip("/")
    api = f"{base}/api/v1"
    if transport is None:
        client = UrllibTransport()
        send = client.request
    else:
        send = transport

    results: list[tuple[str, bool, str]] = []

    def record(name: str, ok: bool, detail: str) -> bool:
        results.append((name, ok, detail))
        return ok

    # 0) Kiểm tra vercel.json không còn placeholder nếu được yêu cầu
    if vercel_json_path is not None:
        v_ok, v_detail = check_vercel_rewrite_placeholder(vercel_json_path)
        record("Vercel rewrite config (no placeholder)", v_ok, v_detail)

    # 1) /health + security headers
    r_health = send("GET", f"{base}/health", None, None)
    record("GET /health == 200 ok", r_health.status == 200 and '"ok"' in r_health.body, f"status={r_health.status}")
    has_sec = r_health.headers.get("x-content-type-options") == "nosniff" and r_health.headers.get("x-frame-options") == "DENY"
    record("Security headers (nosniff, DENY)", has_sec, f"nosniff={r_health.headers.get('x-content-type-options')}")

    # 2) /system/status
    r_status = send("GET", f"{api}/system/status", None, None)
    status_data = r_status.json()
    llm_provider = status_data.get("llm_provider", "fake")
    record("GET /system/status", r_status.status == 200 and "database" in status_data, f"status={r_status.status} llm={llm_provider}")

    # 3) Đăng ký tài khoản smoke tạm (kèm mã mời nếu có)
    email = f"smoke-{secrets.token_hex(6)}@example.com"
    password = f"Smoke!{secrets.token_hex(8)}"
    reg_body: dict[str, Any] = {"email": email, "password": password, "age_group": "adult"}
    if invite_code:
        reg_body["invite_code"] = invite_code

    r_reg = send("POST", f"{api}/auth/register", None, reg_body)
    if not record("POST /auth/register == 201", r_reg.status == 201, f"status={r_reg.status}"):
        return results

    csrf_headers: dict[str, str] = {}
    logged_in = False
    try:
        # 4) Đăng nhập & kiểm Set-Cookie HttpOnly + alt_csrf
        r_login = send("POST", f"{api}/auth/login", None, {"email": email, "password": password})
        has_httponly, csrf_token = parse_csrf_from_set_cookies(r_login.set_cookies)
        ok_login = r_login.status == 200 and has_httponly and bool(csrf_token)
        if not record("POST /auth/login + Set-Cookie HttpOnly & alt_csrf", ok_login, f"status={r_login.status} httponly={has_httponly} csrf={bool(csrf_token)}"):
            return results
        logged_in = True
        csrf_headers = {"X-CSRF-Token": csrf_token or ""}

        # 5) Placement: start → submit → apply
        r_pstart = send("POST", f"{api}/placement/attempts", csrf_headers, None)
        p_id = r_pstart.json().get("attempt_id")
        if record("POST /placement/attempts", r_pstart.status in (200, 201) and bool(p_id), f"status={r_pstart.status}"):
            full_answers = {
                q["question_id"]: q["options"][0]
                for q in (r_pstart.json().get("questions") or [])
                if q.get("question_id") and q.get("options")
            }
            r_psub = send("POST", f"{api}/placement/attempts/{p_id}/submit", csrf_headers, {"answers": full_answers})
            record("POST /placement/attempts/{id}/submit", r_psub.status == 200, f"status={r_psub.status}")
            r_papp = send("POST", f"{api}/placement/attempts/{p_id}/apply", csrf_headers, None)
            record("POST /placement/attempts/{id}/apply", r_papp.status == 200, f"status={r_papp.status}")

        # 6) Exercises: /next → submit
        r_next = send("GET", f"{api}/exercises/next", None, None)
        ex_id = r_next.json().get("exercise_id")
        attempt_id = None
        if record("GET /exercises/next", r_next.status == 200 and bool(ex_id), f"status={r_next.status}"):
            r_att = send("POST", f"{api}/exercises/{ex_id}/attempts", csrf_headers, {"answer": {"text": "test"}})
            attempt_id = r_att.json().get("attempt_id")
            record("POST /exercises/{id}/attempts", r_att.status in (200, 201) and bool(attempt_id), f"status={r_att.status}")

        # 7) Review + Dashboard
        r_rev = send("GET", f"{api}/review/due", None, None)
        record("GET /review/due", r_rev.status == 200, f"status={r_rev.status}")
        r_dash = send("GET", f"{api}/dashboard", None, None)
        record("GET /dashboard", r_dash.status == 200, f"status={r_dash.status}")

        # 8) Chat (mặc định chỉ gửi khi fake hoặc --real-llm để không tốn hạn mức Gemini vô ý)
        if llm_provider == "fake" or real_llm:
            r_sess = send("POST", f"{api}/chat/sessions", csrf_headers, None)
            sid = r_sess.json().get("session_id")
            if record("POST /chat/sessions", r_sess.status == 201 and bool(sid), f"status={r_sess.status}"):
                r_msg = send("POST", f"{api}/chat/sessions/{sid}/messages", csrf_headers, {"content": "Khi nào dùng a và an?"})
                record("POST /chat/sessions/{id}/messages", r_msg.status == 200, f"status={r_msg.status}")
        else:
            record("Chat (bỏ qua vì llm=gemini và không truyền --real-llm)", True, "skipped")

        # 9) Feedback
        if attempt_id:
            r_fb = send(
                "POST",
                f"{api}/feedback",
                csrf_headers,
                {"target_type": "exercise_attempt", "target_id": attempt_id, "rating": "up", "comment": "smoke test"},
            )
            record("POST /feedback", r_fb.status == 200, f"status={r_fb.status}")
    finally:
        # 10) LUÔN dọn dẹp tài khoản smoke kể cả khi lỗi giữa chừng
        if logged_in:
            r_del = send("POST", f"{api}/account/delete", csrf_headers, {"password": password})
            record("CLEANUP POST /account/delete == 204", r_del.status == 204, f"status={r_del.status}")

    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--invite-code", default=None)
    parser.add_argument("--real-llm", action="store_true", help="Cho phép gửi 1 tin chat kể cả khi backend dùng Gemini thật.")
    parser.add_argument("--check-vercel-json", action="store_true", help="Báo FAIL nếu frontend/vercel.json vẫn còn placeholder tunnel.")
    args = parser.parse_args(argv)
    vercel_path = (
        Path(__file__).resolve().parents[1] / "frontend" / "vercel.json"
        if args.check_vercel_json or ("vercel.app" in args.base_url)
        else None
    )
    checks = run_smoke(args.base_url, invite_code=args.invite_code, real_llm=args.real_llm, vercel_json_path=vercel_path)
    failed = 0
    for name, ok, detail in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {name} ({detail})")
        if not ok:
            failed += 1
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
