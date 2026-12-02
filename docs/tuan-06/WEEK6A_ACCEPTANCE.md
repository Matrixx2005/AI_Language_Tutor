# Nghiệm thu Tuần 6 — Phần A

Ngày lập: 2026-11-30. Công thức: `docs/PERSONALIZATION.md`. Số đo: `experiments/README.md` (mục 6–7). Nhật ký: `docs/ENVIRONMENT_CHECK.md` (mục "Tuần 6A"). Kịch bản demo: `docs/DEMO_SCRIPT.md`.

Đối tượng: người học A1–B1 nói chung (không làm C9).

Ý nghĩa trạng thái:
- **ĐẠT**: Claude đã chạy và có bằng chứng.
- **CHƯA ĐẠT**: đã kiểm và không đạt.
- **CHƯA KIỂM CHỨNG**: chưa có bằng chứng.

## Tóm tắt

**9/9 tiêu chí ĐẠT về mặt kỹ thuật**, kèm 4 lưu ý quan trọng:
1. **Mô phỏng cho kết quả trái chiều.** Với thiết kế ban đầu, v2 **thua** random về năng lực cuối kỳ trên chủ đề yếu (0,448 so với 0,528). Với phân tích độ nhạy thêm sau (chủ đề yếu ở cấp hiện tại), v2 **thắng** (0,691 so với 0,527). Không có kết luận về hiệu quả học thật.
2. **Mọi tham số học là tạm thời**, chưa hiệu chỉnh trên người học thật (bảng cuối).
3. Có **thay đổi thiết kế sau khi xem mô phỏng** (ngưỡng yếu 0,3, tránh chủ đề vừa làm, cờ `--weak-scope`) — đã ghi minh bạch.
4. Thao tác trên **trình duyệt** với 2 trang Streamlit mới: **CHƯA KIỂM CHỨNG** (chỉ `AppTest`).

| # | Tiêu chí | Trạng thái | Bằng chứng |
| --- | --- | --- | --- |
| 1 | **C0 — đóng nợ Tuần 5**: `llm_usage` + hạn mức ngày đếm từ bảng; `solution` chỉ khi đã chấm; admin theo email, người duyệt từ tài khoản; reorder ≥ 25 bài validated; ưu tiên bài chấm bằng quy tắc; thống kê lần làm đầu | **ĐẠT** | Migration `a598fb38abe1` (cả hai DB). `TrackedLLM`/`BudgetedLLM` ghi `llm_usage`; FakeLLM không ghi; hạn mức ngày chặn cả chat lẫn chấm bài, kiểm **trước** khi tạo bài pending (test). Trang Hệ thống hiện "Lời gọi LLM thật hôm nay". Test quét đệ quy: bài pending không có `solution` ở API, lịch sử, dashboard; gia sư trả 409. Admin: cờ + email (test; gửi `reviewer` → 422). **Reorder: 10/32 → 53/77 validated; vòng mới 43/45 (96%)**. `EXERCISE_PREFER_RULE_GRADED` có test hàm thuần + test API (`true` và `auto` > 70%). `/errors/summary` chỉ tính lần làm đầu (test) |
| 2 | **C1 — mức thành thạo + đề xuất lên cấp** (chỉ đề xuất, người dùng xác nhận) | **ĐẠT** | `app/learning/mastery.py`; ví dụ tính tay trong `PERSONALIZATION.md` có test (0,3 → 0,405; 0,3 → 0,21; quên 0,8 → 0,5; 0,255 → 0,404). Chỉ cập nhật lần nộp đầu (test + đột biến). `POST /learning/level-up` → 409 khi chưa đủ điều kiện (test) |
| 3 | **C2 — ôn tập Leitner**, `/review/due` (giới hạn ngày), `/review/summary` | **ĐẠT** | `scheduler.py`: hộp 1–5, 00:00 giờ địa phương, hoàn tất ở hộp 5, sai → hộp 1 + lapses (test, kể cả ranh giới 23:30 giờ VN; đột biến UTC → đỏ). E2E: sai → thẻ → đến hạn → ôn đúng → hộp 2 |
| 4 | **C3 — `/next` v2 có `reason`** + mô phỏng ≥ 3 loại × ≥ 200 người, 3 chính sách, bootstrap, cảnh báo giả định | **ĐẠT** (kết quả trái chiều) | 4 lý do (`review_due`/`weak_topic`/`new_topic`/`practice`), câu tiếng Việt, tất định theo seed (test). Mô phỏng 3 × 200, 3 chính sách, CI bootstrap 95%, giả định ghi trong file JSON — `experiments/README.md` mục 6 |
| 5 | **C4 — `/dashboard`** + Streamlit trang 12 (Dashboard), 13 (Ôn tập hôm nay) | **ĐẠT** (trình duyệt **CHƯA KIỂM CHỨNG**) | Streak, mục tiêu ngày, hoạt động 14 ngày, độ chính xác + sao theo lần làm đầu, thành thạo, lỗi hay gặp, đề xuất lên cấp; dữ liệu chỉ của chính người dùng (test). `AppTest`: hiển thị số liệu; chế độ công khai + Gemini ẩn bài cần LLM; nộp → kết quả → bài tiếp theo; không sập khi backend tắt |
| 6 | **C5 — ngữ cảnh người học trong prompt gia sư** (`LEARNER_CONTEXT_IN_TUTOR`) + `attempt_id` trong chat | **ĐẠT** | Khối ≤ 400 ký tự, chỉ dữ liệu của người hỏi, tắt được (test). `attempt_id`: người khác → 404, pending → 409 (test + đột biến), nguồn = bài học của bài tập. **Smoke Gemini thật:** chat có `attempt_id` → 200, nguồn đúng `gram-en-a2-present-perfect-011`, `llm_usage` ghi `chat/ok` |
| 7 | **C6 — `scripts/seed_demo.py`**: dữ liệu giả lập gắn nhãn, không hardcode tài khoản, dọn được | **ĐẠT** | Email/mật khẩu từ biến môi trường; mặc định DB test; `users.is_synthetic = true`; in cảnh báo "DỮ LIỆU GIẢ LẬP"; `--cleanup` từ chối tài khoản thật (3 test). **Chưa chạy trên DB chính** (theo lựa chọn "Chỉ DB test") |
| 8 | **C7 — `test_e2e_week6.py` + `docs/DEMO_SCRIPT.md`** | **ĐẠT** | E2E qua HTTP: placement → áp dụng A2 → `/next` có lý do → đúng/sai (quy tắc + LLM giả) → lịch ôn → ôn → dashboard khớp → hỏi gia sư theo `attempt_id` → pending không lộ đáp án. Kịch bản demo 10 phút có ghi chú dữ liệu giả lập |
| 9 | **C8 — trung thực + cổng chất lượng**: làm hỏng ≥ 6 chỗ; test không mạng/key; không secret; ngân sách Gemini | **ĐẠT** | **8/8 đột biến đỏ**, khôi phục khớp sha256. `pytest` **628 passed, 8 skipped**; `npm test` 21/21; build đạt; validator đạt; `alembic check` sạch cả hai DB; quét secret sạch. **Gemini 36/80** |

## Số lời gọi Gemini thật (Tuần 6A)

| Việc | Ngân sách | Thực tế | Bằng chứng |
| --- | --- | --- | --- |
| Sinh lại dạng reorder | ≤ 25 | 25 | `exercise_generation_20261130T123325Z.json`; `llm_usage` DB chính |
| Kiểm tra độc lập bài reorder | (từ dự phòng 40) | 9 | Cùng file; tổng `generation/ok/34` trong `llm_usage` |
| Smoke | ≤ 15 | 2 | `RUN_WEEK6_SMOKE=1`: 1 chấm bài + 1 chat |
| **Tổng** | **≤ 80** | **36** | |

Mô phỏng và mọi test mặc định **không** gọi LLM thật.

## Tham số TẠM THỜI (chưa hiệu chỉnh trên người học thật)

| Tham số | Giá trị | Ở đâu |
| --- | --- | --- |
| Thành thạo khởi tạo / khi sai ở placement | 0,3 / 0,2 | `languages/en.yaml` → `learning.mastery` |
| Trọng số cập nhật | mcq 0,15; cloze 0,2; reorder 0,2; error_correction 0,25; translate 0,3 | như trên |
| Bán rã quên / sàn | 30 ngày / 0,2 | như trên |
| Ngưỡng chủ đề yếu | 0,3 (chọn **sau** mô phỏng) | như trên |
| Lên cấp | ≥ 6 chủ đề ≥ 0,75 và ≥ 15 bài ở cấp hiện tại | `learning.level_up` |
| Khoảng ôn Leitner | 1 / 2 / 4 / 8 / 16 ngày | `learning.review` |
| Sao | mcq/cloze/reorder 1; error_correction 2; translate 3 | `learning.stars` |
| Giới hạn ôn mỗi ngày | 15 | `REVIEW_DAILY_CAP` |
| Ngưỡng tự ưu tiên bài chấm bằng quy tắc | 70% hạn mức ngày | `selection.prefer_rule_graded` |
| Mục tiêu ngày mặc định | 10 bài | `learner_profiles.daily_goal` |
| Ngữ cảnh gia sư | ≤ 400 ký tự; "chưa vững" < 0,5 | `services/learning.py` |

## Người dùng cần làm

1. Duyệt 43 bài reorder mới (trang Streamlit "Duyệt bài tập": đặt `EXERCISE_ADMIN_ENABLED=true` **và** `EXERCISE_ADMIN_EMAILS=<email của bạn>` trong `.env`).
2. Mở thử trang **Dashboard** và **Ôn tập hôm nay** trên trình duyệt; báo lại nếu có lỗi hiển thị.
3. Quyết định có seed tài khoản demo vào DB chính trước buổi trình bày hay không (`seed_demo.py --target main`, dữ liệu giả lập).
4. Phần B (giao diện React) và Tuần 7 chỉ bắt đầu khi bạn yêu cầu.
