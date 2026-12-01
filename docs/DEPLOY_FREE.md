# Hướng dẫn triển khai bản demo miễn phí (Tuần 8 — B1'–B7')

Kiến trúc 0 đồng cho đồ án:
- **Frontend tĩnh:** Vercel (Hobby miễn phí) phục vụ `frontend/dist` và cấu hình rewrite `/api/*`, `/health` trong [`frontend/vercel.json`](../frontend/vercel.json) về Cloudflare Tunnel. Nhờ rewrite cùng nguồn, trình duyệt giữ được cookie `HttpOnly` (`alt_session`) + `alt_csrf` mà không gặp lỗi third-party cookie.
- **Backend + DB + Qdrant:** chạy trên máy cá nhân (hoặc VPS ≥ 4 GB RAM, vì BGE-M3 chiếm ~2,1 GB RAM) với **1 worker** (`--workers 1`) bằng [`docker-compose.prod.yml`](../docker-compose.prod.yml) và [`scripts/start_public.ps1`](../scripts/start_public.ps1).
- **Bảo vệ:** bật `INVITE_REQUIRED=true`, đặt `INVITE_CODES=...`, `COOKIE_SECURE=true`, `LOG_FORMAT=json`, `TRUSTED_PROXY_COUNT=1`.

## Các bước triển khai

1. **Chuẩn bị `.env.production`** (không commit):
   ```powershell
   Copy-Item .env.production.example .env.production
   ```
   Điền `POSTGRES_PASSWORD`, `JWT_SECRET` (≥ 48 ký tự), `INVITE_CODES`, `CORS_ORIGINS` (tên miền Vercel), và `GEMINI_API_KEY` (chỉ khi bật `-RealLlm`).

2. **Chạy migration và nạp dữ liệu:**
   ```powershell
   cd backend
   alembic upgrade head
   cd ..
   python scripts/load_placement.py --target main
   python scripts/index_corpus.py
   ```

3. **Khởi động dịch vụ công khai:**
   ```powershell
   .\scripts\start_public.ps1               # mặc định LLM_PROVIDER=fake (an toàn)
   .\scripts\start_public.ps1 -RealLlm      # dùng Gemini thật
   ```
   Sao chép tên miền `https://….trycloudflare.com` vào `frontend/vercel.json`, push/deploy lên Vercel.

4. **Kiểm tra nhanh (smoke test):**
   ```powershell
   python scripts/smoke_prod.py --base-url https://your-app.vercel.app
   ```

5. **Sao lưu và khôi phục dữ liệu (B6'):**
   ```powershell
   .\scripts\backup_restore.ps1 -Action backup -File backups\tutor.sql
   .\scripts\backup_restore.ps1 -Action restore -File backups\tutor.sql -TargetDb ai_language_tutor_test
   ```
   > **Trạng thái kiểm chứng:** script đã viết; bước chạy thử thật trên Docker `pg_dump`/`psql` cần chạy trực tiếp trên máy chủ khi Docker Desktop đang bật (**CHƯA KIỂM CHỨNG** trong sandbox không có quyền Docker).

6. **Tắt máy chủ demo:**
   ```powershell
   .\scripts\stop_public.ps1 -Docker
   ```
   Khi tunnel tắt, người dùng mở trang đăng nhập sẽ thấy màn hình thân thiện **"Máy chủ demo đang tắt, thử lại sau"** kèm nút **"Thử lại"** (kiểm tra `/health`), không bị trắng trang.
