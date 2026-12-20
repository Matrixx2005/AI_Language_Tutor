# Tuần 15 — Hiện trạng trước khi sửa (khảo sát, chưa đổi mã)

Nhãn: **sau đăng ký**. Không thuộc thí nghiệm đóng băng. Khảo sát ngày 2026-12-20 trên nhánh `feat/jev-buoc-7`, commit `16c61b8`.
Đầu chuỗi Alembic lúc khảo sát: `d5a2b8c4e617` (bảng `ai_labels`).

## (a) Bảng `exercise_attempts` có những cột nào

Nguồn: `backend/app/models/exercise.py:50-72`. Bảng có 13 cột:

| Cột | Ý nghĩa |
|---|---|
| `attempt_id`, `user_id`, `exercise_id`, `language_code` | khóa và chủ sở hữu |
| `answer` (JSONB) | câu trả lời đã che PII |
| `is_correct`, `score`, `graded_by`, `grading_status`, `feedback` (JSONB), `error_types` (JSONB) | kết quả chấm |
| `latency_ms` | **thời gian CHẤM phía máy chủ** (`time.perf_counter()` quanh bộ chấm, `services/exercises.py:271`), KHÔNG phải thời gian làm bài |
| `attempt_index` (1..3, Tuần 12) | lần nộp thứ mấy trong luồng thử lại |
| `created_at` | thời điểm nộp |

**Kết luận:**
- **Chưa có thời gian làm bài.** Cột `latency_ms` chỉ đo thời gian máy chấm, nên không dùng lại được cho việc này.
- **Chưa có cột số gợi ý.** Có thể suy ra từ `attempt_index`, xem mục (c).

## (b) Nơi chọn bài và gợi ý bài

| Nguồn | Chỗ gọi | Có mã lý do? | Tải lại trang có tính lại không? |
|---|---|---|---|
| `exercises_next` | `api/routes/exercises.py:54` gọi `learning.next_exercise_v2` (`services/learning.py:151`), hàm này gọi `selection.choose` | Có (`selection.REASONS`: review_due/weak_topic/new_topic/practice) | Mỗi lần gọi là một lần chọn thật |
| DailyPlan | `services/week10.py:630` (`recommend_lessons`) rồi `daily_plan.build_daily_plan`, chốt bằng `_pin_today_plan` (`week10.py:802`, bảng `daily_plan_snapshots`) | **Không.** Bước kế hoạch (`PlanStep`, `learning/daily_plan.py:36`) chỉ có `kind/ref_id/title`, không có mã lý do | Không, đã chốt theo ngày |
| `recommend_lessons` | `services/week12.py` (API gợi ý) và `services/reports.py:171` | Có (`VALID_REASON_CODES`) | **Có.** Tính lại ở mỗi lần xem trang |

**Kết luận cho A2:**
- **`exercises_next`:** ghi sạch được, một dòng cho mỗi lần chọn.
- **DailyPlan:** bước kế hoạch không có mã lý do. Muốn ghi thì phải tự đặt ra mã lý do cho từng bước, mà như vậy là "bịa".
- **`recommend_lessons`:** tính lại mỗi lần tải trang, nên ghi log sẽ nhân đôi. Muốn khử trùng lặp phải thêm khóa theo ngày, tức là thêm một quy tắc mới chưa có trong prompt.
- **Quyết định:** tuần này chỉ ghi `exercises_next` (đúng nhánh dự phòng mà prompt cho phép). Hai nguồn còn lại được ghi vào phần "chưa làm" của báo cáo.

## (c) Luồng nộp bài

Có hai đường tạo `ExerciseAttempt`. Kết quả lệnh `grep -rn "ExerciseAttempt(" app` cho đúng hai chỗ:

1. **`POST /exercises/{id}/attempts`**, chạy `services/exercises.py:256` `submit_attempt`.
   - Bài chấm bằng quy tắc: ghi attempt, gọi `_record_errors` (ghi `ErrorEvent`), rồi `learning.after_grade` (mastery chỉ ở lần đầu, kèm lịch Leitner), rồi commit.
   - Bài cần LLM: lưu `pending`, commit, rồi `_grade_pending_with_llm` chấm và cập nhật mastery.
2. **`POST /exercises/{id}/retry-attempt`**, chạy `services/week12.py:115` `submit_retry_attempt`.
   - Đây là luồng thử lại tối đa 3 lần nộp. `attempt_index` do trình duyệt gửi (1..3) và được kẹp lại ở `error_hints.evaluate_retry_step` (`learning/error_hints.py:109`).
   - `ErrorEvent` và mastery chỉ ghi ở lần chốt.

**Gợi ý (B2):**
- `evaluate_retry_step` cho gợi ý cấp 1 sau lần nộp sai thứ 1 và cấp 2 sau lần sai thứ 2. Vì vậy, khi người học nộp lần thứ `n`, mức gợi ý đã hiện là `min(n − 1, 2)`.
- Đường (1) luôn có `attempt_index = 1`, nên mức gợi ý là 0.
- Như vậy `attempt_index` **đủ** để suy ra mức gợi ý. Theo B2, tuần này **không thêm nguồn thứ hai** (không thêm cột `hint_level_shown`), mà dùng hàm thuần suy từ `attempt_index`.
- Giới hạn của cách suy: nếu câu gợi ý của loại lỗi đó chưa được duyệt thì cấp gợi ý vẫn tăng, nhưng chữ gợi ý hiện ra rỗng (`hint_vi = ""`). Lúc đó số suy ra là "cấp gợi ý đã tới", chưa chắc người học đã đọc được câu gợi ý.

## (d) Xóa tài khoản và xuất dữ liệu (R9)

- **Xóa:** `services/account.py:52` `delete_account` xóa theo thứ tự khóa ngoại trong một transaction. Bảng mới có khóa ngoại tới `exercise_attempts` nên phải xóa **trước** `exercise_attempts`.
- **Xuất:** `services/account.py:96` `export_account_data` trả JSON `ai-language-tutor-export-v1`. Cần thêm khóa mới `selection_events`.
- **Script xóa dữ liệu pilot:** `scripts/purge_pilot_data.py:50,60` gọi lại `delete_account`, nên chỉ cần sửa một chỗ.

## Những gì đã có sẵn và không làm lại

- Mã lý do chọn bài đã trả về cho trình duyệt (`reason.code`) nhưng **không được lưu** ở đâu. Đây là phần A cần thêm.
- `TopicMastery.attempts` đã có: số lần làm đầu tiên theo chủ đề. Phần C dùng lại cột này, không thêm cột mới.

## Xung đột với prompt và cách xử lý

- **`languages/en.yaml` đang bị đóng băng.** File này nằm trong danh sách băm (`scripts/eval_freeze.py:23`), nên thêm `mastery.confidence_k` vào đó sẽ làm `eval_freeze --check` lệch.
- **Cách xử lý:** làm như Tuần 12 đã làm với `en_week12_ext.yaml`. Đặt `confidence_k` và `min_topic_attempts` trong file riêng `languages/en_personalization.yaml`, rồi kiểm hợp lệ trong `core/languages.py`. Thiếu file thì dùng mặc định 3 và 3.
