# Nghiệm thu tổng hợp Tuần 8 — AI Language Tutor

Ngày lập: 2026-12-01.

| Hạng mục | Trạng thái | Bằng chứng |
|---|---|---|
| Thanh điều hướng dọc / tab đáy + Rùa Bảo 2D nhẹ | **ĐẠT** (trình duyệt **CHƯA KIỂM CHỨNG**) | `docs/WEEK8_UI_ACCEPTANCE.md` (Phần 1), commit `1d8abdd` |
| Trang Đăng nhập / Đăng ký có Rùa Bảo 3D nhẹ + `/privacy` | **ĐẠT** (trình duyệt **CHƯA KIỂM CHỨNG**) | `docs/WEEK8_UI_ACCEPTANCE.md` (Phần 2), commit `9c9b0ee`; chunk `three` tách riêng không preload |
| Tự xóa tài khoản (backend + React `/account/delete`) | **ĐẠT** (pytest DB cần chạy khi Docker bật) | Commit `a3c706c`, `AccountDeletePage.tsx`, `account_delete.test.tsx` (2/2 pass) |
| Lớp lọc đầu ra (R2) + che PII trước khi gửi LLM (R3) | **ĐẠT** | `backend/app/llm/safety.py`, `backend/app/services/chat.py`, `test_safety_week8.py` (9/9 pass), cập nhật `test_adversarial.py` G01 |
| Script xóa dữ liệu pilot 30 ngày (R9) | **ĐẠT** | `scripts/purge_pilot_data.py` (mặc định `--dry-run`), `test_safety_week8.py` |
| Khung báo cáo luận văn + 15 slide bảo vệ + kịch bản demo React | **ĐẠT** | `docs/THESIS_OUTLINE.md`, `docs/DEFENSE_SLIDES.md`, `docs/DEMO_SCRIPT.md` |
| Bộ kiểm thử frontend & build | **ĐẠT** | `node:test` **59/59**, `vitest` **47/47** (7 file), `npm run build` sạch |
| Validators dữ liệu (dataset, evaluation v1/v2, taxonomy/grading) | **ĐẠT** | 33 bài ngữ pháp, 30 placement, 109 truy vấn v2, 19 loại lỗi — 0 lỗi |
| Việc của chủ dự án (chỉ người làm được) | **CHỜ NGƯỜI DÙNG** | (1) Sửa `.env` `LLM_MAX_OUTPUT_TOKENS=2048`; (2) Chấm `docs/HUMAN_RATING.csv` rồi chạy `eval_answers.py --score-rating`; (3) Chạy `pytest` đầy đủ khi Docker bật; (4) Checklist trình duyệt Tuần 7–8; (5) Quyết định triển khai online (P2) & gói Gemini trả phí trước pilot |
