"""Tuần 8 (vá 3): unit test cho scripts/smoke_prod.py bằng phản hồi giả (không mạng, không Docker)."""
import json

from scripts.smoke_prod import HttpResponse, parse_csrf_from_set_cookies, run_smoke


def _make_fake_transport(*, fail_dashboard: bool = False, missing_httponly: bool = False):
    calls: list[tuple[str, str]] = []

    def transport(method: str, url: str, headers: dict[str, str] | None, body):
        calls.append((method, url))
        if url.endswith("/health"):
            return HttpResponse(200, {"x-content-type-options": "nosniff", "x-frame-options": "DENY"}, [], '{"status":"ok"}')
        if url.endswith("/system/status"):
            return HttpResponse(200, {}, [], json.dumps({"database": "ok", "llm_provider": "fake", "invite_required": True}))
        if url.endswith("/auth/register"):
            assert body.get("invite_code") == "DEMO-2026"
            assert body.get("age_group") == "adult"
            return HttpResponse(201, {}, [], json.dumps({"user_id": "u1"}))
        if url.endswith("/auth/login"):
            sess = "alt_session=jwt123; Path=/; SameSite=Lax" + ("" if missing_httponly else "; HttpOnly")
            return HttpResponse(200, {}, [sess, "alt_csrf=csrf-abc; Path=/; SameSite=Lax"], '{"access_token":"jwt123"}')
        if url.endswith("/placement/attempts"):
            assert headers and headers.get("X-CSRF-Token") == "csrf-abc"
            return HttpResponse(201, {}, [], '{"attempt_id":"p1","questions":[{"question_id":"q1","options":["optA","optB"]}]}')
        if url.endswith("/placement/attempts/p1/submit"):
            assert body == {"answers": {"q1": "optA"}}
            return HttpResponse(200, {}, [], '{"ok":true}')
        if url.endswith("/placement/attempts/p1/apply"):
            return HttpResponse(200, {}, [], '{"ok":true}')
        if url.endswith("/exercises/next"):
            return HttpResponse(200, {}, [], '{"exercise_id":"ex1"}')
        if url.endswith("/exercises/ex1/attempts"):
            return HttpResponse(201, {}, [], '{"attempt_id":"att1"}')
        if url.endswith("/review/due"):
            return HttpResponse(200, {}, [], "[]")
        if url.endswith("/dashboard"):
            return HttpResponse(500 if fail_dashboard else 200, {}, [], "{}")
        if url.endswith("/chat/sessions"):
            return HttpResponse(201, {}, [], '{"session_id":"s1"}')
        if url.endswith("/chat/sessions/s1/messages"):
            return HttpResponse(200, {}, [], '{"assistant_message":{"content":"ok"}}')
        if url.endswith("/feedback"):
            return HttpResponse(200, {}, [], '{"feedback_id":"f1"}')
        if url.endswith("/account/delete"):
            assert headers and headers.get("X-CSRF-Token") == "csrf-abc"
            return HttpResponse(204, {}, [], "")
        raise AssertionError(f"Unexpected call: {method} {url}")

    return transport, calls


def test_smoke_prod_full_happy_path_and_cleanup():
    transport, calls = _make_fake_transport()
    results = run_smoke("https://demo.vercel.app", invite_code="DEMO-2026", transport=transport)
    assert all(ok for _, ok, _ in results), results
    assert any(u.endswith("/account/delete") for _, u in calls)


def test_smoke_prod_still_cleans_up_when_step_fails():
    transport, calls = _make_fake_transport(fail_dashboard=True)
    results = run_smoke("https://demo.vercel.app", invite_code="DEMO-2026", transport=transport)
    assert any(name == "GET /dashboard" and not ok for name, ok, _ in results)
    assert any(name.startswith("CLEANUP") and ok for name, ok, _ in results)
    assert any(u.endswith("/account/delete") for _, u in calls)


def test_smoke_prod_detects_missing_httponly_cookie():
    transport, _ = _make_fake_transport(missing_httponly=True)
    results = run_smoke("https://demo.vercel.app", invite_code="DEMO-2026", transport=transport)
    assert any("HttpOnly" in name and not ok for name, ok, _ in results)


def test_parse_csrf_from_set_cookies():
    ok, token = parse_csrf_from_set_cookies(["alt_session=abc; HttpOnly; Path=/", "alt_csrf=xyz; Path=/"])
    assert ok is True and token == "xyz"


def test_smoke_prod_fails_when_vercel_json_still_has_placeholder(tmp_path):
    from scripts.smoke_prod import VERCEL_PLACEHOLDER, check_vercel_rewrite_placeholder

    bad = tmp_path / "vercel.json"
    bad.write_text(f'{{"rewrites":[{{"destination":"https://{VERCEL_PLACEHOLDER}/api/:path*"}}]}}', encoding="utf-8")
    ok, detail = check_vercel_rewrite_placeholder(bad)
    assert ok is False and VERCEL_PLACEHOLDER in detail

    good = tmp_path / "vercel_ok.json"
    good.write_text('{"rewrites":[{"destination":"https://my-tutor.ngrok-free.app/api/:path*"}]}', encoding="utf-8")
    ok2, _ = check_vercel_rewrite_placeholder(good)
    assert ok2 is True
