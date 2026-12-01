# Nghiệm thu tổng hợp Tuần 8 — ĐÁNH GIÁ TRUNG THỰC TỪNG MỤC

Ngày lập: 2026-12-01.

Ý nghĩa trạng thái:
- **ĐẠT:** đã cài đặt và chạy kiểm chứng thành công, có bằng chứng cụ thể.
- **CHƯA ĐẠT:** chưa làm hoặc đã kiểm và không đạt.
- **CHƯA KIỂM CHỨNG:** đã viết mã/tài liệu nhưng chưa chạy kiểm chứng thật được trong môi trường hiện tại (thiếu Docker/PostgreSQL, trình duyệt thật, hoặc chưa gọi Gemini thật).

---

## Phần A — An toàn, bảo mật & quyền riêng tư

| Mục | Nội dung | Trạng thái | Bằng chứng / Ghi chú trung thực |
|---|---|---|---|
| **A1** | Giao diện thanh dọc + Rùa Bảo 2D/3D nhẹ + trang đăng nhập | **ĐẠT** (trình duyệt **CHƯA KIỂM CHỨNG**) | `docs/WEEK8_UI_ACCEPTANCE.md`; `node:test` 59/59, `vitest` 47/47, `npm run build` sạch; `three` tách chunk riêng không preload |
| **A2** | Chống cắt câu trả lời / sinh lại tối đa 1 lần khi bị cắt hoặc RAG thiếu trích dẫn | **ĐẠT** (DB/E2E **CHƯA KIỂM CHỨNG**) | `should_regenerate` trong `backend/app/llm/safety.py` + vòng lặp giới hạn trong `chat.py`; `test_week8_security.py` pass + đột biến #6 đỏ |
| **A3** | Sửa lỗi `redact_pii` (không che nhầm ngày/số thập phân/dãy đếm/giờ/điểm) & `filter_output` (chặn hướng dẫn nguy hiểm + canary, không chặn câu dạy tiếng Anh) + log + thông báo UI | **ĐẠT** | Test đỏ trước (13/40 fail) → sửa → `test_safety_week8.py` **40/40 pass**; `ChatPage.tsx` hiển thị thông báo gọn `pii_redacted`/`output_filtered`; đột biến #1, #2, #8 đỏ |
| **A4** | Cookie `HttpOnly` (`alt_session`) + CSRF Double-Submit (`alt_csrf` + `X-CSRF-Token`) + frontend bỏ `sessionStorage`, `/api/v1` tương đối, `credentials: 'include'` | **ĐẠT** (trình duyệt + rewrite Vercel→tunnel **CHƯA KIỂM CHỨNG**) | `backend/app/core/csrf.py`, `auth.py`, `deps.py`, `main.py`, `frontend/src/api/client.ts`, `vite.config.ts`; `test_week8_security.py`, `static.test.ts` (0 token trong storage), đột biến #3 đỏ |
| **A5** | Xóa tài khoản (`POST /account/delete` + React) + xuất dữ liệu (`GET /account/export`) + chính sách lưu giữ 30 ngày + script `purge_pilot_data.py` | **ĐẠT một phần** (test DB thật **CHƯA KIỂM CHỨNG** do thiếu Docker) | `account.py`, `AccountDeletePage.tsx`, `account_delete.test.tsx` (2/2 pass), `purge_pilot_data.py`, `PRIVACY_NOTES.md`; đột biến #4, #5 đỏ. Cần chủ dự án chạy `pytest backend/tests/test_account_delete.py` khi Docker bật |
| **A6** | Khóa đăng nhập theo cặp email+IP (`login-email-ip:{email}:{ip}` đồng bộ giữa `/auth/login` và `/account/delete`) + giới hạn tần suất `/placement` (`placement_per_minute`) | **ĐẠT** (test DB **CHƯA KIỂM CHỨNG**) | `auth.py`, `account.py`, `placement.py`, `limits.py`, `test_week8_security.py` |
| **A7** | Chạy lại 19 ca đối kháng giả + ≤ 10 ca đối kháng Gemini thật, so sánh trước/sau | **CHƯA KIỂM CHỨNG** | `test_adversarial.py` G01 & G03 đã cập nhật theo bộ lọc mới nhưng cần Docker/DB test để chạy; chưa gọi ≤ 10 ca Gemini thật (ngân sách Tuần 8: **0/40** trong `experiments/week8_llm_budget.json`) |

## Phần B' — Triển khai bản demo miễn phí

| Mục | Nội dung | Trạng thái | Bằng chứng / Ghi chú trung thực |
|---|---|---|---|
| **B1'** | `docker-compose.prod.yml` + `.env.production.example` + `.gitignore` chặn `.env.production` | **ĐẠT** (chưa khởi chạy Docker thật) | Đã tạo và kiểm tra cấu trúc |
| **B2'** | `frontend/vercel.json` (rewrite `/api/*`, `/health`, security headers) + `scripts/smoke_prod.py` | **ĐẠT** (chưa chạy trên Vercel thật) | Đã tạo; cần chủ dự án gắn domain tunnel thật |
| **B3'** | `scripts/start_public.ps1` / `stop_public.ps1` + chế độ mã mời (`INVITE_REQUIRED`, `INVITE_CODES`, `/system/status`, `RegisterRequest.invite_code`, nối `AuthPage`) | **ĐẠT** | `test_week8_security.py` + `auth.test.tsx` + đột biến #7 đỏ |
| **B4'–B5'** | Tài liệu triển khai miễn phí `docs/DEPLOY_FREE.md` + màn hình "Máy chủ demo đang tắt, thử lại sau" | **ĐẠT** (tắt tunnel thật **CHƯA KIỂM CHỨNG**) | `docs/DEPLOY_FREE.md`, `AuthPage.tsx`, `auth.test.tsx` |
| **B6'** | Sao lưu & khôi phục PostgreSQL (`scripts/backup_restore.ps1`) **thử thật** | **CHƯA KIỂM CHỨNG** | Script đã viết nhưng **chưa chạy thử thật** `pg_dump`/`psql` vì sandbox không có quyền truy cập Docker |
| **B7'** | `/health` + log JSON (`LOG_FORMAT=json`) | **ĐẠT** | `backend/app/api/health.py`, `backend/app/core/log_config.py` |

## Phần C — Báo cáo, slide & bàn giao

| Mục | Nội dung | Trạng thái | Bằng chứng / Ghi chú trung thực |
|---|---|---|---|
| **C1** | `docs/THESIS_DRAFT.md` đầy đủ 5 chương + `[CẦN TRÍCH DẪN: …]` + `docs/REFERENCES_TODO.md` | **ĐẠT** (còn chờ điểm chấm mù `HUMAN_RATING.csv`) | Đã viết đầy đủ 5 chương với số liệu thật từ `EVALUATION_REPORT.md`, 11 mục trong `REFERENCES_TODO.md` |
| **C2** | `docs/SLIDES_OUTLINE.md` (15 slide + kịch bản nói 10 phút + 10 câu hỏi hội đồng) | **ĐẠT** | Đã tạo hoàn chỉnh |
| **C3** | Thử chạy `README.md` từ bản sao sạch (clone thư mục tạm) | **CHƯA KIỂM CHỨNG** | Chưa chạy được bản sao sạch đầy đủ vì sandbox không có Docker và không có mạng để cài venv/npm mới |
| **C4** | `LICENSE` + `docs/THIRD_PARTY_NOTICES.md` + cập nhật `PROJECT_MASTER_PLAN.md` | **ĐẠT** | Đã tạo MIT + lưu ý CC BY 4.0 cho dataset |
| **C5** | `docs/FINAL_CHECKLIST.md` | **ĐẠT** | Đã tạo |

## Phần D — Cổng chất lượng cuối

| Tiêu chí | Trạng thái | Bằng chứng |
|---|---|---|
| `pytest` (phần không cần Docker) | **ĐẠT** (`test_safety_week8.py` + `test_week8_security.py`: **44/44 pass**) | Toàn bộ suite cần PostgreSQL/Docker **CHƯA CHẠY** trong sandbox |
| `npm test` + `npm run build` | **ĐẠT** | `node:test` **59/59**, `vitest` **47/47** (7 file), `tsc -b && vite build` sạch |
| `alembic check` | **CHƯA KIỂM CHỨNG** | Cần PostgreSQL/Docker đang chạy (không có migration mới nào trong Tuần 8) |
| `scripts/eval_freeze.py --check` | **CHƯA KIỂM CHỨNG** | Lệnh cần kết nối Qdrant `127.0.0.1:6333` (bị chặn `[WinError 10013]` trong sandbox); chủ dự án tự chạy khi Docker/Qdrant bật |
| Quét secret (mã nguồn + 12 commit gần nhất) | **ĐẠT** | 0 khớp pattern API key/secret |
| Đột biến có chủ đích (≥ 8 chỗ) | **ĐẠT** | **8/8 đột biến đỏ**, khôi phục nguyên bản khớp SHA-256 |
| `pip-audit` / `npm audit` | **CHƯA KIỂM CHỨNG** trong phiên này | `npm install` gần nhất báo **0 vulnerabilities** (168 gói); chưa chạy lại `pip-audit` (không đổi `requirements.txt`) |
| Ngân sách Gemini thật Tuần 8 (≤ 40) | **ĐẠT** | **0/40** (`experiments/week8_llm_budget.json`) |
