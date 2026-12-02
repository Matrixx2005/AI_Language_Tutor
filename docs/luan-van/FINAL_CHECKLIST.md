# Checklist cuối trước khi nộp & bảo vệ đồ án (`FINAL_CHECKLIST.md`)

## 1. Mã nguồn & kiểm thử
- [x] `cd frontend && npm test` (node:test + vitest) qua toàn bộ.
- [x] `cd frontend && npm run build` sạch, không lỗi TypeScript; `dist/index.html` không `modulepreload` chunk `three`.
- [x] `pytest backend/tests/test_safety_week8.py backend/tests/test_week8_security.py` qua toàn bộ.
- [x] `python scripts/validate_dataset.py`, `validate_evaluation.py`, `validate_taxonomy_grading.py` — 0 lỗi.
- [ ] **Chủ dự án tự chạy khi bật Docker/Qdrant:** `python scripts/eval_freeze.py --check` (xác nhận khớp manifest đóng băng).
- [x] Quét secret toàn mã nguồn & lịch sử commit gần đây: 0 rò rỉ.
- [ ] **Chủ dự án tự chạy khi bật Docker:** `pytest` đầy đủ toàn bộ suite (bao gồm test DB) và `alembic check` trên cả DB chính + DB test.
- [ ] **Chủ dự án tự chạy:** kiểm tra `scripts/backup_restore.ps1` thật trên Docker và `scripts/smoke_prod.py` khi mở bản demo công khai.

## 2. Cấu hình & quyền riêng tư
- [ ] **Chủ dự án tự sửa `.env`:** đặt `LLM_MAX_OUTPUT_TOKENS=2048` (không để 1024).
- [ ] Trước bất kỳ pilot người thật nào: chuyển sang gói Gemini trả phí, đặt hạn mức chi phí, chỉ mời người lớn ≥ 18 tuổi.

## 3. Nghiên cứu & báo cáo
- [ ] **Chủ dự án chấm phiếu mù** `docs/tuan-07/HUMAN_RATING.csv` rồi chạy `python scripts/eval_answers.py --score-rating docs/tuan-07/HUMAN_RATING.csv` và điền số liệu vào `docs/luan-van/THESIS_DRAFT.md` (Chương 4.3).
- [ ] Điền danh mục tài liệu tham khảo theo `docs/luan-van/REFERENCES_TODO.md` (không tự bịa trích dẫn).
- [ ] Duyệt `docs/luan-van/SLIDES_OUTLINE.md` và chạy thử kịch bản demo 10 phút theo `docs/DEMO_SCRIPT.md`.
- [ ] Hoàn thành checklist trình duyệt thật (360 px, bàn phím ảo, DevTools không còn WebGL context sau đăng nhập, reduced-motion, trình quản lý mật khẩu) trong `docs/tuan-08/WEEK8_UI_ACCEPTANCE.md`.
- [ ] **Tuần 9 (chạy bổ sung sau đăng ký):** khi có ngân sách Gemini mới, chạy nốt 18 ca còn thiếu (`AT-S21…S30`, `VC-05…07`, `CP-05…07`, `TR-05…06`) so với bộ 80 ca đăng ký trước và ghi rõ nhãn **"chạy bổ sung sau đăng ký"**; duyệt ≥ 20 câu đầu (`docs/tuan-09/TUTOR_EVAL_REVIEW.md`), chấm tay 20 phản hồi (`docs/tuan-09/TUTOR_V2_HUMAN_RATING.csv`), duyệt 60 câu Tatoeba (`docs/tuan-09/EXTENDED_REVIEW.md`) và duyệt `error_taxonomy` (`languages/en.yaml`).
