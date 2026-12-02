# Nhật ký kiểm chứng — Tuần 11 (Giao diện "Khối xếp đồ chơi" & Chọn bạn đồng hành)

- **Ngày thực hiện:** 2026-12-02
- **Ngân sách LLM:** `0` lời gọi Gemini (không chạm corpus, prompt tutor, eval hay cấu hình đóng băng; `scripts/eval_freeze.py --check` → `KHỚP manifest`).
- **Gói npm (đã xin phép):** cài `@fontsource/baloo-2`, `@fontsource/nunito` (chỉ import độ đậm 600/700/800, 0 Google Fonts); gỡ `three`, `@react-three/fiber`, `@types/three` (`npm audit`: **0 vulnerabilities**).
- **Bundle trang đăng nhập (trước → sau gỡ 3D):**
  - Trước: `AuthPage 18,18 kB + LoginScene 189,18 kB + three 752,33 kB = 959,69 kB` (`259,87 kB` gzip).
  - Sau: `AuthPage-DsOn2KFw.js = 10,69 kB` (`4,23 kB` gzip) — giảm **98,9%**.
- **Kiểm thử tự động:**
  - Frontend: `node:test` **59/59 passed** (WCAG AA cho tokens mới + kiểm tĩnh 0 `three`/WebGL/Google Fonts), `vitest` **54/54 passed** (9/9 file, tăng từ 47/7 trước Tuần 11), `tsc --noEmit` & `npm run build` sạch.
  - Backend (`pytest backend/tests/test_buddy_week11.py` trên PostgreSQL thật): **4/4 passed** (mặc định, enum/extra/độ dài/PII, CSRF cookie, rate limit 20/giờ, cô lập người dùng).
  - Alembic migration `e6c1a9f04b12`: `upgrade → downgrade → upgrade` + `alembic check` (`No new upgrade operations detected.`) trên cả `ai_language_tutor_test` và `ai_language_tutor`.
  - 8 đột biến có chủ ý: **8/8 KILLED (ĐỎ)**, khôi phục nguyên bản khớp SHA-256, chạy lại XANH.
- **Chưa kiểm chứng (cần trình duyệt/thiết bị thật):** 360 px / 768 px / 1280 px, bàn phím Tab/Esc trực tiếp, `prefers-reduced-motion` thực tế, luồng đăng ký → chọn bạn → vào trang Học, in thử trang Học.
