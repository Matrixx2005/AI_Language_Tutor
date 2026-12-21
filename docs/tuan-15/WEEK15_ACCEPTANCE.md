# Tuần 15: Nghiệm thu (log quyết định, tín hiệu làm bài, độ chắc chắn của mastery)

Nhãn: **sau đăng ký, tham số chưa hiệu chỉnh**. Không thuộc thí nghiệm đóng băng Tuần 7. Số lời gọi Gemini và Jev trong tuần: **0**. Mọi test dùng `LLM_PROVIDER=fake` và DB test `ai_language_tutor_test`.
Ngày: 2026-12-21. Nhánh `feat/jev-buoc-7`, chỉ commit, không push.

## Bảng nghiệm thu

| Mục | Yêu cầu | Kết quả | Bằng chứng |
|---|---|---|---|
| Khảo sát | `HIEN_TRANG.md` có số thật | ĐẠT | `docs/tuan-15/HIEN_TRANG.md` |
| A1 | Bảng `selection_events` + migration có downgrade | ĐẠT | `backend/alembic/versions/2026_12_21_1200-e1b7c3f9a204_selection_events.py`. Chạy upgrade → downgrade → upgrade trên DB test, `alembic check` báo "No new upgrade operations detected". Test `test_selection_migration.py` |
| A2 | Mỗi lần `/exercises/next` ghi đúng 1 dòng | ĐẠT (chỉ nguồn `exercises_next`) | `test_each_next_call_writes_exactly_one_event` |
| A2 | Ghi cho DailyPlan và `recommend_lessons` | **CHƯA ĐẠT** (cố ý) | Bước DailyPlan không có mã lý do. `recommend_lessons` tính lại mỗi lần tải trang nên sẽ nhân đôi dòng (`HIEN_TRANG.md` mục b) |
| A3 | Nộp bài thì gắn `attempt_id` và `answered_at`, không gắn nhầm người khác, cửa sổ 24 giờ | ĐẠT | `test_submit_links_attempt_to_latest_unanswered_event`, `test_submit_never_links_to_another_users_event`, `test_event_older_than_24h_is_not_linked`, `test_retry_flow_links_only_first_submission` |
| A4 | Log hỏng không làm hỏng chọn bài hay nộp bài | ĐẠT | SAVEPOINT + try/except. Test `test_logging_failure_does_not_break_next`, `test_db_error_inside_log_keeps_session_usable` (lỗi CHECK thật của DB), `test_link_failure_does_not_break_submit` |
| A5 | Xóa tài khoản, xuất dữ liệu, `PRIVACY_NOTES` | ĐẠT | `test_account_delete_removes_selection_events`, `test_export_contains_only_own_selection_events`. `docs/PRIVACY_NOTES.md` mục 2 và 4 |
| A6 | Script xuất CSV ẩn danh + tóm tắt theo `reason_code`, có nhãn | ĐẠT | `scripts/export_selection_log.py`. Test `test_export_selection_log.py` (không có `user_id`, email hay muối trong CSV). Đã chạy trên DB test: 0 sự kiện (DB test luôn trống sau test) |
| B1 | `elapsed_ms` do máy chủ tính, cắt ở 10 phút, null khi không khớp, không tin trình duyệt | ĐẠT | Migration `f2c8d4a6b315`. Test `test_attempt_signals.py` (7 test). Trình duyệt gửi `elapsed_ms` thì bị trả 422 (`extra=forbid`) |
| B2 | Mức gợi ý | ĐẠT, có **lệch** | Không thêm cột `hint_level_shown`, vì `attempt_index` đủ để suy ra (prompt B2 cho phép). Dùng hàm thuần `hint_level_shown = min(attempt_index − 1, 2)` |
| B3 | Không dùng để đổi mastery; ghi rủi ro nhiễu | ĐẠT | Không có chỗ nào đọc `elapsed_ms` ngoài script xuất. `docs/KNOWN_RISKS.md` mục Tuần 15 |
| B4 | Trung vị `elapsed_ms` theo dạng bài, tỉ lệ dùng gợi ý | ĐẠT | `summarize()` trong script, test `test_summarize_is_descriptive_and_labelled` |
| C1 | `confidence(attempts, k)`, `k` lấy từ cấu hình và được kiểm hợp lệ | ĐẠT, có **lệch** | `k` nằm ở `languages/en_personalization.yaml` chứ không phải `en.yaml`, vì `en.yaml` thuộc phần đóng băng. Test 0 lần, 1 lần, nhiều lần, `k` không hợp lệ, file cấu hình sai |
| C2 | `level_up_suggestion` cần `min_topic_attempts` | ĐẠT | `test_level_up_needs_enough_attempts_per_topic`. **Không test cũ nào phải sửa**: `test_level_up_suggestion_thresholds` dùng 3 lần mỗi chủ đề nên vẫn đạt điều kiện mới |
| C3 | API có `mastery_confidence`; giao diện "Đang làm quen" khi attempts < 3 | ĐẠT (test) / **CHƯA KIỂM CHỨNG** (trình duyệt thật) | `test_dashboard_reports_confidence_and_getting_familiar`. Vitest `mastery_familiar.test.tsx` (4 test, gồm kiểm từ cấm) |
| D | Đề xuất độ khó, không sửa `selection.choose` | ĐẠT | `docs/tuan-15/DE_XUAT_DO_KHO.md` |
| Không đổi | `mastery.update`, `decayed`, `scheduler.py` | ĐẠT | `git diff 16c61b8 -- backend/app/learning/scheduler.py` rỗng. Hai hàm `update`/`decayed` không đổi dòng nào. Test tay cũ vẫn xanh |
| Đóng băng | Hash đóng băng | ĐẠT | `python scripts/eval_freeze.py --check` báo "KHỚP manifest" |

## Số test và build (chạy thật)

- **pytest đầy đủ** (`LLM_PROVIDER=fake`, DB test): **1848 đạt, 9 bỏ qua, 0 hỏng** (332,82 giây). Số test bỏ qua (9) giống lần chạy đầy đủ trước Tuần 15; chưa xem lý do bỏ qua của từng test.
- **Frontend `node --test`:** 117/117 đạt.
- **Vitest:** 31 file, 210/210 đạt.
- **`tsc -b` + `vite build`:** không lỗi. Gói chính `index` 153,92 kB, `vendor` 261,57 kB.
- **`ruff check backend`:** All checks passed.
- **Lời gọi Gemini/Jev:** 0.

## Mutation: 9 lần cố ý làm hỏng, khôi phục bằng `cmp`

| Mutation | Tệp | Test đỏ | Khôi phục |
|---|---|---|---|
| Bỏ try/except khi ghi log (A4) | `services/selection_log.py` | 1 failed | `cmp` giống |
| Ghi log hai lần mỗi lần chọn | `services/learning.py` | 1 failed | giống |
| Gắn `attempt_id` sai người dùng | `services/selection_log.py` | 1 failed | giống |
| Bỏ cửa sổ 24 giờ | `services/selection_log.py` | 1 failed | giống |
| Bỏ giới hạn 10 phút | `services/selection_log.py` | 2 failed | giống |
| Tin thời gian do trình duyệt gửi | `schemas/exercise.py` | 1 failed | giống |
| Không xóa `selection_events` khi xóa tài khoản | `services/account.py` | 1 failed | giống |
| Bỏ `min_topic_attempts` (C2) | `learning/mastery.py` | 1 failed | giống |
| Đảo công thức `confidence` | `learning/mastery.py` | 2 failed | giống |

Tổng: 9/9 mutation làm test đỏ; 9/9 khôi phục giống hệt. Sau đó `git status` không còn thay đổi nào trong mã.

## Sai lệch so với prompt

1. **A2:** chỉ ghi nguồn `exercises_next`. DailyPlan và `recommendation` chưa ghi (đúng nhánh dự phòng mà prompt cho phép).
2. **B1/B2:** không thêm cột `hint_level_shown`, mà suy từ `attempt_index`. Cách suy có giới hạn: câu gợi ý chưa duyệt thì giao diện không hiện chữ, nhưng cấp vẫn tăng.
3. **C1:** tham số mới ở `languages/en_personalization.yaml`, không ở `en.yaml` (đóng băng).
4. **Commit:** A2–A5 gộp trong một commit (`848634b`) vì chung một file test. Các phần còn lại mỗi phần một commit.
5. **`candidate_count`** là số ứng viên **trước** khi lọc theo `topic` và `type` của yêu cầu.

## Sự cố trong tuần

**Sự cố 1: nộp bài bị lỗi trên DB chính.**
- Nguyên nhân: máy chủ chạy mã mới (có cột `elapsed_*`) trên DB chính còn ở `d5a2b8c4e617`, nên báo `UndefinedColumn`.
- Đã tái hiện trên DB test.
- Đã sửa bằng `alembic upgrade head` trên DB chính, sau khi chủ dự án đồng ý. DB chính giờ ở `f2c8d4a6b315`.

**Sự cố 2: 5 test đọc log bị đỏ khi chạy cả bộ.**
- Nguyên nhân: test migration gọi alembic kèm `alembic.ini`, làm `logging.fileConfig` tắt logger của app.
- Đã sửa ở commit `8870465`, test không nạp ini nữa.

## CHƯA KIỂM CHỨNG

- Nhãn "Đang làm quen" trên **trình duyệt thật** (sáng/tối, điện thoại).
- Nộp bài trên DB chính **sau** khi nâng cấp. Mới có test trên DB test cùng cấu trúc; chủ dự án cần thử lại "Bài hôm nay".
- Log chọn bài với **người học thật**: chưa có dữ liệu nào.
