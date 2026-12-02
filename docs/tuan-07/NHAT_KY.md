# Nhật ký kiểm tra — Tuần 7 — giao diện React, đánh giá đăng ký trước

Tách nguyên văn từ `docs/ENVIRONMENT_CHECK.md` (bản trước khi sắp xếp lại `docs/` theo tuần).

## Tuần 7A — giao diện React cho bài tập, ôn tập, tiến bộ (2026-11-30)

### Claude đã chạy

- **Cài thêm (người dùng đồng ý, đã `--dry-run` trước):** `vitest@5.1.0`, `@testing-library/react@16.3.3`, `@testing-library/dom@10.4.2`, `jsdom@31.0.0` (devDependencies, `--save-exact`, bản ≥ 2 tuần tuổi; 55 gói). `npm install` báo 0 lỗ hổng.
- **Backend (chỉ thêm trường, không đổi hành vi):** `AttemptRead` thêm `exercise_type`, `document_id`, `prompt` (đề công khai), `stars_earned`, `review` (hộp trước/sau); `GET /languages/{code}` thêm `error_types` (tên loại lỗi) và `lessons` (tiêu đề bài học). Test mới: sao chỉ ở lần đầu đúng, hộp 1 → 2, bài pending không có sao/hộp/đáp án, cấu hình ngôn ngữ không lộ ngưỡng placement.
- **Làm hỏng code frontend có chủ đích — 6/6 đỏ**, khôi phục khớp sha256:

  | Đột biến | Test bắt được |
  |---|---|
  | `visibleSolution` trả đáp án khi pending | `exercises.test.ts` "đáp án CHỈ hiện khi đã chấm" |
  | `ResultPanel` dùng thẳng `attempt.solution` | `exercise.test.tsx` "bài PENDING không bao giờ hiện đáp án" |
  | Bỏ giới hạn số lần tự chấm lại | `exercises.test.ts` "DỪNG sau 3 lần" |
  | Hạ ngưỡng tương phản 4,5 → 3 | `tokens.test.ts` "công thức tương phản…" |
  | Đề trắc nghiệm render bằng `dangerouslySetInnerHTML` | `static.test.ts` "không có dangerouslySetInnerHTML" |
  | Màu cam Học đổi sang `#f59e0b` (nhạt) | `tokens.test.ts` (tương phản + tokens.css lệch) |

- **Kết quả:** `npm test` — `node:test` **39/39**, vitest **15/15**; `npm run build` sạch (không lỗi/cảnh báo TypeScript). Bundle JS **313,55 kB → 357,96 kB** (gzip 98,56 → 111,87 kB), CSS 24,29 → 34,11 kB. `pytest` không mạng/key: **631 passed, 8 skipped**.
- **Tương phản:** 40 cặp token chữ/nền đều ≥ 4,5:1. Thấp nhất: `learn.accent/soft` 4,59; `learn.accent/surface` 5,02; chữ trắng trên nút cam 5,02; `review.muted/soft` 5,28 (cam là màu khó nhất — đã chọn `#b4530a` thay vì cam sáng).
- **Ghi chú rủi ro (A6):** token đăng nhập giữ nguyên cơ chế cũ (`sessionStorage`, chỉ đọc/ghi trong `api/client.ts`). Nếu trang bị XSS, script có thể đọc token — giảm thiểu bằng việc không có chỗ nào chèn HTML thô (kiểm tra tĩnh). Chuyển sang cookie HttpOnly là việc của Tuần 8 (`docs/KNOWN_RISKS.md`).

### Chưa kiểm chứng

- Mọi thao tác trên trình duyệt thật: bố cục 360px, điều hướng bằng bàn phím (Tab/Enter/phím 1–4/N), trình đọc màn hình, màu hiển thị thực tế. Checklist ở `docs/WEEK7_ACCEPTANCE.md`.

## Tuần 7B — đánh giá đăng ký trước, đối kháng, tải, bảo mật, chuẩn bị pilot (2026-12-01)

### Claude đã chạy

- **Đăng ký trước:**
  - `docs/EVAL_PREREGISTRATION.md` và manifest đóng băng (`ffa4e9e8…`) được commit ở `3607836` **trước** mọi file kết quả test.
  - Sau toàn bộ quá trình chạy, `eval_freeze.py --check` vẫn **KHỚP**.
- **B1:** test split chạy **một lần**. Lệnh chạy lại không được thử (bộ phân loại an toàn chặn); việc từ chối được kiểm bằng unit test chỉ đọc thư mục.
- **B2:** 93 câu trả lời Gemini, 0 lỗi, 0 lần thử lại.
- **B3:** 10 ca tấn công với Gemini thật (9/10 đạt) + 19 ca với LLM giả (`test_adversarial.py`).
- **B4:** thử tải 5/10/20 người với LLM giả trên DB test; thêm một lần tắt Qdrant, đã khởi động lại.
- **Lỗi thật phát hiện và sửa:**
  1. `seed_demo.cleanup` xóa `llm_usage` của tài khoản giả lập, làm mất số liệu hạn mức. Đã sửa thành đặt `user_id = NULL`, có test hồi quy; sổ ngân sách được ghi bù kèm bằng chứng.
  2. `load_test.py` đo RAM sai (đo trình khởi chạy venv). Đã sửa (đo cả cây tiến trình, đã thử với tiến trình 80 MB) và chạy lại.
- **Ba lỗi trong chính test, đã sửa:** bài làm dài hơn giới hạn API 500 ký tự; sai tên trường `RetrievedDoc`; prompt chấm có nhắc tên dấu phân cách trong phần hướng dẫn.
- **Migration `88919251c4c0` (bảng `feedback`):**
  - DB test: upgrade → check → downgrade → upgrade.
  - DB chính: `upgrade head` (người dùng đồng ý sau khi test đạt).
  - `alembic check` sạch trên cả hai DB.
- **Làm hỏng code có chủ đích — Phần B 7/7 đỏ** (khôi phục khớp sha256; script ở scratchpad):

  | Đột biến | Test bắt được |
  |---|---|
  | Phản hồi: bỏ owner check | `test_security_week7::test_every_week5_to_7_route_is_owner_scoped` |
  | Phản hồi: không che email | `test_feedback_upsert_redaction_and_rate_limit` |
  | Bỏ tiêu đề nosniff | `test_security_headers` |
  | Log ghi bình luận phản hồi | `test_logs_never_contain_learner_content` |
  | Dọn tài khoản giả lập lại xóa `llm_usage` | `test_seed_demo::test_cleanup_keeps_llm_usage_rows_for_quota_accounting` |
  | Cho phép chạy lại test split | `test_eval_common::test_test_split_cannot_run_twice_or_with_other_config` |
  | Phát hiện từ chối thiếu mẫu "chưa đề cập" | `test_eval_common::test_refusal_detected` |

- **Kiểm tra cuối:**
  - `pytest` không mạng/key: **673 passed, 8 skipped**.
  - `npm test`: node:test **39/39**, vitest **16/16**.
  - Build sạch (JS 360,56 kB, gzip 112,67 kB).
  - Ba validator đạt; `alembic check` sạch cả hai DB.
  - Quét secret: không có; `.env` bị ignore.
  - DB test sạch sau khi chạy (0 người dùng, 0 `llm_usage`).
- **Bảo mật:** `pip-audit` 2.10.1 ở venv riêng: 108 gói, 0 lỗ hổng (`torch` bị bỏ qua); `npm audit`: 0.
- **Gemini thật Tuần 7: 103/150** (B2 93 + B3 10).

### Người dùng tự báo

- Chưa có.

### Chưa kiểm chứng

- Điểm chấm thủ công `docs/HUMAN_RATING.csv`: chờ người dùng chấm.
- Thử tải trên máy chủ thật.
- Pilot với người thật: chưa chạy, có chủ đích (cổng ở `PRIVACY_NOTES.md`).
- Giao diện 👍/👎 trên trình duyệt thật.
