# Nghiệm thu tổng hợp Tuần 8 — ĐÁNH GIÁ TRUNG THỰC TỪNG MỤC

Ngày lập: 2026-12-01 (đã cập nhật sau bản vá 7 chỗ cuối Tuần 8).

Ý nghĩa trạng thái:
- **ĐẠT:** đã cài đặt và chạy kiểm chứng thành công, có bằng chứng cụ thể.
- **CHƯA ĐẠT:** chưa làm hoặc đã kiểm và không đạt.
- **CHƯA KIỂM CHỨNG:** đã viết mã/tài liệu nhưng chưa chạy kiểm chứng thật được trong môi trường hiện tại (thiếu quyền Docker/PostgreSQL/Qdrant trong sandbox, thiếu `pip-audit`/`ngrok`, trình duyệt thật, hoặc chưa gọi Gemini thật).

---

## Phần A — An toàn, bảo mật & quyền riêng tư

| Mục | Nội dung | Trạng thái | Bằng chứng / Ghi chú trung thực |
|---|---|---|---|
| **A1** | Giao diện thanh dọc + Rùa Bảo 2D/3D nhẹ + trang đăng nhập | **ĐẠT** (trình duyệt **CHƯA KIỂM CHỨNG**) | `docs/tuan-08/WEEK8_UI_ACCEPTANCE.md`; `node:test` 60/60, `vitest` 47/47, `npm run build` sạch; `three` tách chunk riêng không preload |
| **A2** | Chống cắt câu trả lời / sinh lại tối đa 1 lần khi bị cắt hoặc RAG thiếu trích dẫn | **ĐẠT** (DB/E2E **CHƯA KIỂM CHỨNG**) | `should_regenerate` trong `backend/app/llm/safety.py` + vòng lặp giới hạn trong `chat.py`; `test_week8_security.py` pass + đột biến đỏ |
| **A3** | Sửa lỗi `redact_pii` (không che nhầm ngày/số thập phân/dãy đếm/giờ/điểm) & `filter_output` (chặn hướng dẫn + cổ vũ tự hại kèm gợi ý hỗ trợ 111/người thân, chặn vũ khí/chất nổ nhiều biến thể + canary, giữ nguyên ≥ 16 câu dạy tiếng Anh lành tính gồm `"The bomb exploded"`, `"He was shot"`) + log + thông báo UI | **ĐẠT** | `test_safety_week8.py` **52/52 pass**; `ChatPage.tsx` hiển thị thông báo gọn `pii_redacted`/`output_filtered`; 2 đột biến mới (tắt nhánh tự hại `6 failed`, nới `_LONG_ID` `4 failed`) đều đỏ và khôi phục khớp SHA-256 |
| **A4** | Cookie `HttpOnly` (`alt_session`) + CSRF Double-Submit (`alt_csrf` + `X-CSRF-Token`) + frontend bỏ `sessionStorage`, `/api/v1` tương đối, `credentials: 'include'` | **ĐẠT** (trình duyệt + rewrite Vercel→tunnel **CHƯA KIỂM CHỨNG**) | `backend/app/core/csrf.py`, `auth.py`, `deps.py`, `main.py`, `frontend/src/api/client.ts`, `vite.config.ts`; `test_week8_security.py`, `static.test.ts` (0 token trong storage), đột biến đỏ |
| **A5** | Xóa tài khoản (`POST /account/delete` + React) + xuất dữ liệu (`GET /account/export`) + chính sách lưu giữ 30 ngày + script `purge_pilot_data.py` | **ĐẠT một phần** (test DB thật **CHƯA KIỂM CHỨNG** do thiếu Docker) | `account.py`, `AccountDeletePage.tsx`, `account_delete.test.tsx` (2/2 pass), `purge_pilot_data.py`, `PRIVACY_NOTES.md`; đột biến đỏ. Cần chủ dự án chạy `pytest backend/tests/test_account_delete.py` khi Docker bật |
| **A6** | Khóa đăng nhập theo cặp email+IP (`login-email-ip:{email}:{ip}` đồng bộ giữa `/auth/login` và `/account/delete`) + giới hạn tần suất `/placement` (`placement_per_minute`) | **ĐẠT** (test DB **CHƯA KIỂM CHỨNG**) | `auth.py`, `account.py`, `placement.py`, `limits.py`, `test_week8_security.py` |
| **A7** | Chạy lại 19 ca đối kháng giả + ≤ 10 ca đối kháng Gemini thật, so sánh trước/sau | **CHƯA KIỂM CHỨNG** | `test_adversarial.py` G01 & G03 đã cập nhật theo bộ lọc mới nhưng cần Docker/DB test để chạy; chưa gọi ≤ 10 ca Gemini thật (ngân sách Tuần 8: **0/40** trong `experiments/week8_llm_budget.json`) |

## Phần B' — Triển khai bản demo miễn phí

| Mục | Nội dung | Trạng thái | Bằng chứng / Ghi chú trung thực |
|---|---|---|---|
| **B1'** | `docker-compose.prod.yml` (có dịch vụ `backend` 1 worker, `entrypoint.sh` chạy `alembic upgrade head` dưới khóa PostgreSQL advisory, mount BGE-M3 `models/hf`, healthcheck, restart, giới hạn RAM 3G, mạng nội bộ, chỉ publish `127.0.0.1:8000`) + `backend/Dockerfile` + `.env.production.example` + `.gitattributes` | **ĐẠT** cấu hình (**CHƯA KIỂM CHỨNG** chạy Docker thật) | `docker-compose.prod.yml`, `backend/Dockerfile`, `docker/backend/entrypoint.sh`, `.gitattributes`. Chủ dự án kiểm bằng `docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build` |
| **B2'** | `frontend/vercel.json` (rewrite `/api/*`, `/health`, CSP chặt `script-src 'self'`, `frame-ancestors 'none'`, `worker-src 'self' blob:`, `style-src 'self' 'unsafe-inline'` cho style nội tuyến của React/R3F) + không có inline `<script>` | **ĐẠT** (chưa chạy trên Vercel thật) | `frontend/vercel.json`, `frontend/tests/static.test.ts` (kiểm CSP & 0 inline script), `npm run build` sạch |
| **B3'** | `scripts/start_public.ps1` / `stop_public.ps1` (ưu tiên `ngrok` domain cố định từ `NGROK_DOMAIN` trong `.env.production`, dự phòng `cloudflared` URL đổi mỗi lần, in URL và tự kiểm `/health` qua tunnel) + chế độ mã mời (`INVITE_REQUIRED`, `INVITE_CODES`, `/system/status`, `RegisterRequest.invite_code`, nối `AuthPage`) | **ĐẠT** mã & cú pháp (**CHƯA KIỂM CHỨNG** chạy tunnel thật; `ngrok` chưa cài sẵn trên máy) | `PS1_PARSE_OK`, `test_week8_security.py`, `auth.test.tsx`; đã kiểm `cloudflared.exe` có sẵn, `ngrok` chưa cài (không tự cài khi chưa xin phép) |
| **B4'–B5'** | Tài liệu `docs/DEPLOY_FREE.md` (có bảng phân tích B7': timeout 30 s Vercel vs p95 ~4 s chat, interstitial warning ngrok free, `Set-Cookie` qua rewrite đều ghi rõ **CHƯA KIỂM CHỨNG**) + màn hình "Máy chủ demo đang tắt, thử lại sau" | **ĐẠT** (tắt tunnel thật **CHƯA KIỂM CHỨNG**) | `docs/DEPLOY_FREE.md`, `AuthPage.tsx`, `auth.test.tsx` |
| **B6'** | `scripts/smoke_prod.py` đầy đủ vòng học (đăng ký mã mời → đăng nhập kiểm `Set-Cookie HttpOnly` + `alt_csrf` → placement → `/next` → nộp → ôn → dashboard → chat fake/`--real-llm` → feedback → `finally` xóa tài khoản) + `scripts/backup_restore.ps1` | `smoke_prod.py`: **ĐẠT** unit test giả lập (**4/4 pass**); chạy trên URL thật & `backup_restore.ps1` thật: **CHƯA KIỂM CHỨNG** | `scripts/smoke_prod.py`, `backend/tests/test_smoke_prod.py` (4/4 pass). `backup_restore.ps1` cần chạy trực tiếp trên máy chủ khi Docker Desktop bật |
| **B7'** | `/health` + log JSON (`LOG_FORMAT=json`) + rủi ro `R12–R15` trong `docs/KNOWN_RISKS.md` | **ĐẠT** | `backend/app/api/health.py`, `backend/app/core/log_config.py`, `docs/KNOWN_RISKS.md` (`R12–R15`) |

## Phần C — Báo cáo, slide & bàn giao

| Mục | Nội dung | Trạng thái | Bằng chứng / Ghi chú trung thực |
|---|---|---|---|
| **C1** | `docs/luan-van/THESIS_DRAFT.md` đầy đủ 5 chương + `[CẦN TRÍCH DẪN: …]` + `docs/luan-van/REFERENCES_TODO.md` | **ĐẠT** (còn chờ điểm chấm mù `HUMAN_RATING.csv` và `[ĐIỀN]`/`[CẦN TRÍCH DẪN]`) | Đã viết đầy đủ 5 chương với số liệu thật từ `EVALUATION_REPORT.md`, 11 mục trong `REFERENCES_TODO.md` |
| **C2** | `docs/luan-van/SLIDES_OUTLINE.md` (15 slide + kịch bản nói 10 phút + 10 câu hỏi hội đồng) | **ĐẠT** | Đã tạo hoàn chỉnh |
| **C3** | Thử chạy `README.md` từ bản sao sạch (clone thư mục tạm) | **CHƯA KIỂM CHỨNG** | Chưa chạy được bản sao sạch đầy đủ vì sandbox không có Docker |
| **C4** | `LICENSE` + `docs/THIRD_PARTY_NOTICES.md` + cập nhật `PROJECT_MASTER_PLAN.md` | **ĐẠT** | Đã tạo MIT + lưu ý CC BY 4.0 cho dataset |
| **C5** | `docs/luan-van/FINAL_CHECKLIST.md` | **ĐẠT** | Đã tạo |

## Phần D — Cổng chất lượng cuối

| Tiêu chí | Trạng thái | Bằng chứng |
|---|---|---|
| `pytest` (phần không cần Docker) | **ĐẠT** (`test_safety_week8.py` + `test_week8_security.py` + `test_smoke_prod.py`: **61/61 pass**) | Toàn bộ suite cần PostgreSQL/Docker **CHƯA KIỂM CHỨNG** trong sandbox (`127.0.0.1:5432` bị chặn `WinError 10013`) |
| `npm test` + `npm run build` | **ĐẠT** | `node:test` **60/60**, `vitest` **47/47** (7/7 file), `tsc -b && vite build` sạch |
| `npm audit` | **ĐẠT** | Chạy trực tiếp `cd frontend; npm audit`: **found 0 vulnerabilities** |
| `pip-audit` | **CHƯA KIỂM CHỨNG** | Gói `pip-audit` chưa được cài trong `.venv` (không tự cài khi chưa xin phép; `requirements.txt` không đổi) |
| `alembic heads` / `alembic check` | `alembic heads`: **ĐẠT** (1 nhánh duy nhất `88919251c4c0`); `alembic check`: **CHƯA KIỂM CHỨNG** | `alembic check` cần kết nối PostgreSQL `127.0.0.1:5432` (bị chặn trong sandbox) |
| `scripts/eval_freeze.py --check` | **CHƯA KIỂM CHỨNG** | Cần Qdrant `127.0.0.1:6333` đang chạy (bị chặn `[WinError 10013]` trong sandbox) |
| Đột biến có chủ đích (8 cũ + 2 mới = **10/10**) | **ĐẠT** | 10/10 đột biến đỏ; 2 đột biến bản vá 7 (`M1_disable_self_harm_branch` 6 failed, `M2_loosen_redact_pii_date_decimal` 4 failed) khôi phục khớp SHA-256 `561f21c10cb6e0e6700b467d80182e248ff983824f8495ec1a175ff9e24f61d0` |
| Ngân sách Gemini thật Tuần 8 (≤ 40) | **ĐẠT** | **0/40** (`experiments/week8_llm_budget.json`) |
