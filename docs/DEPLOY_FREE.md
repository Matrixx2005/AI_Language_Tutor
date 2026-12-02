# Hướng dẫn triển khai bản demo miễn phí (Tuần 8 — B1'–B7')

Kiến trúc 0 đồng cho đồ án:
- **Frontend tĩnh:** Vercel (Hobby miễn phí, phi thương mại) phục vụ `frontend/dist` và cấu hình rewrite `/api/*`, `/health` trong [`frontend/vercel.json`](../frontend/vercel.json) về tunnel backend. Nhờ rewrite cùng nguồn, trình duyệt giữ được cookie `HttpOnly` (`alt_session`) + `alt_csrf` mà không gặp lỗi third-party cookie.
- **Backend + DB + Qdrant:** chạy trên máy cá nhân (hoặc VPS ≥ 4 GB RAM, vì BGE-M3 chiếm ~2,1 GB RAM) với **1 worker** (`--workers 1`) bằng [`docker-compose.prod.yml`](../docker-compose.prod.yml) và [`scripts/start_public.ps1`](../scripts/start_public.ps1).
  - **Ràng buộc bắt buộc (A6/R6):** **giới hạn tốc độ nằm trong bộ nhớ 1 tiến trình** (`app.state.limits`). Nếu chạy `WEB_CONCURRENCY > 1` hoặc `--workers > 1`, backend sẽ ghi cảnh báo rõ ràng và ở `ENVIRONMENT=production` sẽ **từ chối khởi động** trừ khi đặt tường minh `ALLOW_MULTI_WORKER=true`.
- **Tunnel công khai (chỉ cổng `127.0.0.1:8000`, KHÔNG tunnel 5432/6333):**
  - **Ưu tiên:** `ngrok` gói miễn phí với **tên miền dev cố định** (`NGROK_DOMAIN` trong `.env.production`) — không phải sửa `frontend/vercel.json` và redeploy Vercel mỗi lần khởi động lại.
  - **Dự phòng:** Cloudflare Quick Tunnel (`cloudflared tunnel --url http://127.0.0.1:8000`) — không cần tài khoản nhưng **URL `https://*.trycloudflare.com` đổi mỗi lần chạy**, cần cập nhật lại `frontend/vercel.json` và redeploy.
- **Bảo vệ:** bật `INVITE_REQUIRED=true`, đặt `INVITE_CODES=...`, `COOKIE_SECURE=true`, `LOG_FORMAT=json`, `TRUSTED_PROXY_COUNT=1`.

## Các bước triển khai

1. **Chuẩn bị `.env.production`** (không commit):
   ```powershell
   Copy-Item .env.production.example .env.production
   ```
   Điền `POSTGRES_PASSWORD`, `JWT_SECRET` (≥ 48 ký tự), `INVITE_CODES` (hỗ trợ `MA:SO_LUOT`, ví dụ `DEMO2026:10`), `CORS_ORIGINS` (tên miền Vercel), `NGROK_DOMAIN` (nếu dùng ngrok cố định), `LLM_GLOBAL_PER_DAY` (bắt buộc `> 0`, ví dụ `180`, nếu dùng `LLM_PROVIDER=gemini` — backend production và `start_public.ps1` sẽ **từ chối chạy** nếu bằng `0`), và `GEMINI_API_KEY` (chỉ khi bật `-RealLlm`).
   - **Kiểm tra trước khi deploy Vercel:** bắt buộc thay `REPLACE_WITH_YOUR_TUNNEL_DOMAIN` trong `frontend/vercel.json` bằng tên miền tunnel thật (`scripts/smoke_prod.py --check-vercel-json` sẽ báo **FAIL** nếu còn placeholder).
   - **Cookie-only ở production:** khi `ENVIRONMENT=production`, `/api/v1/auth/login` chỉ đặt cookie `HttpOnly` (`alt_session`) + `alt_csrf` và **không** trả `access_token` trong JSON body (chỉ giữ `access_token` cho dev/Swagger).

2. **Chạy migration và nạp dữ liệu:**
   ```powershell
   cd backend
   alembic upgrade head
   cd ..
   python scripts/load_placement.py --target main
   python scripts/index_corpus.py
   ```
   *(Nếu chạy cả backend bằng Docker qua `docker compose -f docker-compose.prod.yml --env-file .env.production up -d`, [`docker/backend/entrypoint.sh`](../docker/backend/entrypoint.sh) tự chạy `alembic upgrade head` dưới khóa PostgreSQL advisory trước khi khởi động `uvicorn --workers 1`.)*

3. **Khởi động dịch vụ công khai:**
   ```powershell
   .\scripts\start_public.ps1               # mặc định LLM_PROVIDER=fake (an toàn), ưu tiên ngrok
   .\scripts\start_public.ps1 -RealLlm      # dùng Gemini thật
   .\scripts\start_public.ps1 -Tunnel cloudflared   # ép dùng dự phòng Cloudflare Quick Tunnel
   ```
   Script sẽ in URL công khai và tự kiểm `/health` qua tunnel. Điền URL đó vào `frontend/vercel.json` rồi deploy lên Vercel (với ngrok domain cố định chỉ cần làm 1 lần).

4. **Kiểm tra nhanh (smoke test B6'):**
   ```powershell
   python scripts/smoke_prod.py --base-url https://your-app.vercel.app --invite-code <MA_MOI>
   # Thêm --real-llm nếu muốn kiểm tra cả nhánh gọi Gemini thật
   ```
   Script tự dọn dẹp tài khoản thử nghiệm qua `POST /account/delete` trong khối `finally` (kể cả khi lỗi giữa chừng).

5. **Sao lưu và khôi phục dữ liệu (B6'):**
   ```powershell
   .\scripts\backup_restore.ps1 -Action backup -File backups\tutor.sql
   .\scripts\backup_restore.ps1 -Action restore -File backups\tutor.sql -TargetDb ai_language_tutor_test
   ```
   > **Trạng thái kiểm chứng:** script đã viết; bước chạy thử thật trên Docker `pg_dump`/`psql` và đối chiếu số dòng (`users`, `exercises`, `exercise_attempts`) cần chạy trên máy chủ khi Docker Desktop đang bật (**CHƯA KIỂM CHỨNG** trong sandbox).

6. **Tắt máy chủ demo:**
   ```powershell
   .\scripts\stop_public.ps1 -Docker
   ```
   Khi tunnel tắt, người dùng mở trang đăng nhập sẽ thấy màn hình thân thiện **"Máy chủ demo đang tắt, thử lại sau"** kèm nút **"Thử lại"** (kiểm tra `/health`), không bị trắng trang.

## Đánh giá giới hạn hạ tầng miễn phí (B7')

| Hạng mục | Phân tích kỹ thuật | Trạng thái kiểm chứng |
|---|---|---|
| **Giới hạn 30 s của Vercel Hobby rewrite** so với độ trễ chat | p95 chat thực tế của dự án ở mức **~4 s** (khi BGE-M3 đã ấm), nằm rất xa ngưỡng 30 s. Tuy nhiên lần tải lạnh BGE-M3 đầu tiên mất ~10–15 s, nên cần đợi `/health` trả `200` trước khi chia sẻ link demo. | Phân tích từ benchmark cục bộ; chưa đo qua Vercel thật (**CHƯA KIỂM CHỨNG** trên mạng công khai). |
| **Trang cảnh báo (interstitial warning) của ngrok free** | Ngrok free có thể chèn trang HTML cảnh báo cho request có `User-Agent` trình duyệt trừ khi kèm header `ngrok-skip-browser-warning`. Khi Vercel rewrite chuyển tiếp `User-Agent` của trình duyệt sang ngrok, API JSON có nguy cơ nhận HTML thay vì JSON. Nếu gặp lỗi này khi thử thật, chuyển sang dự phòng `cloudflared` (`-Tunnel cloudflared`) hoặc kiểm tra cấu hình proxy. | **CHƯA KIỂM CHỨNG** (chưa triển khai Vercel → ngrok thật). |
| **Truyền `Set-Cookie` (`HttpOnly` + `alt_csrf`) qua rewrite** | Vì frontend gọi `/api/*` cùng origin với Vercel và rewrite sang tunnel, trình duyệt xem cookie là first-party (`SameSite=Lax`, `Secure=true`). Cần xác nhận thực tế Vercel giữ nguyên cả 2 header `Set-Cookie` (`alt_session` và `alt_csrf`) bằng `scripts/smoke_prod.py --base-url https://<app>.vercel.app`. | **CHƯA KIỂM CHỨNG** (chờ deploy thật). |
