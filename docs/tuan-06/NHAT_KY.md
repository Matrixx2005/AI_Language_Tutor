# Nhật ký kiểm tra — Tuần 6 — mô hình người học, ôn tập, dashboard

Tách nguyên văn từ `docs/ENVIRONMENT_CHECK.md` (bản trước khi sắp xếp lại `docs/` theo tuần).

## Tuần 6A — mô hình người học, ôn tập, `/next` v2, dashboard (2026-11-30)

### Claude đã chạy

- **Migration `a598fb38abe1`** (`llm_usage`, `topic_mastery`, `review_items`, `learner_profiles.daily_goal`, `users.is_synthetic`):
  - DB test: `upgrade head` → `check` (sạch) → `downgrade -1` → `upgrade head`.
  - DB chính (người dùng đồng ý sau khi test pass): `upgrade head`; `alembic current` = `a598fb38abe1 (head)` trên cả hai DB; `alembic check` "No new upgrade operations detected." trên cả hai DB.
- **Làm hỏng code có chủ đích — 8/8 đỏ**, khôi phục bằng bản sao, sha256 trước/sau trùng khớp (script ở scratchpad, không commit):

  | Đột biến | Test bắt được |
  |---|---|
  | Bỏ owner check `attempt_id` trong chat | `test_tutor_context::test_explain_attempt_rejects_other_users_and_pending` |
  | Mức thành thạo tăng khi làm sai | `test_learning_pure::test_mastery_hand_computed_examples` |
  | Lịch ôn theo UTC thay vì giờ địa phương | `test_learning_pure::test_scheduler_boxes_completion_and_lapses` |
  | `llm_usage` ghi sai purpose khi chấm | `test_learning_api::test_real_llm_calls_are_recorded_by_purpose_fake_is_not` |
  | Lộ `solution` khi bài còn pending | `test_learning_api::test_pending_attempt_never_exposes_solution` |
  | Bỏ kiểm tra email admin | `test_exercises::test_admin_review_requires_flag_and_listed_email` |
  | Cập nhật thành thạo ở mọi lần nộp (cày điểm) | `test_learning_api::test_wrong_answer_creates_review_mastery_first_attempt_only_and_dashboard` |
  | Tắt ưu tiên bài chấm bằng quy tắc (`prefer_rule=False`) | `test_learning_api::test_prefer_rule_graded_skips_llm_types_but_explicit_type_still_works` (2 ca) |

- **Kiểm tra cuối:**
  - `pytest` không mạng, không key (`GEMINI_API_KEY=""`, `LLM_PROVIDER=fake`, proxy chết): **628 passed, 8 skipped** (8 đều là smoke gọi dịch vụ thật, mặc định tắt) — số cuối, sau khi thêm test C0.5 và test ranh giới ngày 23:30.
  - Streamlit `AppTest`: 15/15 (thêm Dashboard, Ôn tập hôm nay: hiển thị số liệu, ẩn bài cần LLM ở chế độ công khai + Gemini, nộp → kết quả → bài tiếp theo, không sập khi backend tắt).
  - `npm test` 21/21; `npm run build` đạt.
  - `validate_dataset` (33 bản ghi), `validate_evaluation` (109 truy vấn RAG, 78 dev / 31 test), `validate_taxonomy_grading` (19 loại, 48 mục) đều đạt.
  - Quét secret (mẫu key Google/OpenAI/GitHub/khóa riêng) trên mọi file theo dõi + chưa theo dõi: không có. `.env` bị `.gitignore`. `.env.example` chỉ thêm tên biến (giá trị trống hoặc mặc định an toàn). Không có email cá nhân trong repo.
- **Gemini thật — 36 lời gọi** (ngân sách ≤ 80):
  - Sinh lại reorder trên DB chính: 25 sinh + 9 kiểm tra độc lập (`experiments/exercise_generation_20261130T123325Z.json`). Bảng `llm_usage` của DB chính ghi đúng `generation / ok / 34`.
  - Smoke `RUN_WEEK6_SMOKE=1` trên DB test: 2 lời gọi (chấm bài dịch → `grading/ok`; chat có `attempt_id` → `chat/ok`, nguồn đúng bài học `gram-en-a2-present-perfect-011`). Log chỉ có metadata (độ dài, token, số nguồn), không có nội dung người học.
- **Mô phỏng** (không gọi LLM): 2 lần chạy, 200 người/loại — `simulation_20261130T123206Z.json` (thiết kế ban đầu) và `simulation_20261130T124218Z.json` (`--weak-scope level`, thêm sau khi xem kết quả). Kết quả trái chiều, ghi đủ ở `experiments/README.md` mục 6.
- **Seed demo:** chỉ chạy trên **DB test** qua `test_seed_demo.py` (tạo → kiểm → dọn). **Không** ghi gì vào DB chính.

### Người dùng tự báo

- Chưa có báo cáo cho Tuần 6A.

### Chưa kiểm chứng

- Hai trang Streamlit mới trên trình duyệt thật (chỉ `AppTest` trong tiến trình).
- Tham số học (trọng số, bán rã, khoảng ôn, ngưỡng lên cấp) trên người học thật.
- 43 bài reorder mới: chưa người nào duyệt.
- Hành vi `EXERCISE_PREFER_RULE_GRADED=auto` khi thật sự gần hết hạn mức ngày với Gemini (chỉ có test với FakeLLM tính phí giả).
