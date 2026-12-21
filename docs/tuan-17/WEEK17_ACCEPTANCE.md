# Tuần 17 — Nghiệm thu: cá nhân hóa, log sạch hơn

**Nhãn:** sau đăng ký. Tham số chưa hiệu chỉnh.
**DB dùng để kiểm:** DB test `ai_language_tutor_test`. DB chính **chưa** nâng lên `b8d4f2a6c519`.
**Gemini/Jev:** 0 lời gọi (`LLM_PROVIDER=fake`).

Cách đọc bảng:
- **ĐẠT**: có test hoặc lệnh đã chạy thật và cho kết quả đúng.
- **CHƯA ĐẠT**: đã làm nhưng chưa đúng yêu cầu.
- **CHƯA KIỂM CHỨNG**: chưa chạy thật ở môi trường cần kiểm.

Ký hiệu tệp test viết tắt: `sup` = `backend/tests/test_selection_supersede.py`, `shown` = `test_selection_shown.py`, `rep` = `test_personalization_report.py`, `exp` = `test_export_selection_log.py`, `mig` = `test_selection_migration.py`.

## Chốt chặn và sửa lệch

| Mục | Trạng thái | Bằng chứng |
|---|---|---|
| Chốt chặn phiên bản DB: production từ chối khởi động khi DB lệch head | ĐẠT | `test_startup_guards_week9.py` (6 test). `check_schema_revision` chạy thật trả `ok` cho DB test và DB chính (lúc DB chính còn ở head cũ `a7e3c9d1f428`). Commit `3f2ec1d` |
| Test không động vào DB chính; DB test chưa ở head thì pytest dừng | ĐẠT | `conftest.py`. Đã hạ DB test 1 bậc rồi chạy pytest: dừng với câu "DB test chưa ở đầu chuỗi migration…", sau đó nâng lại head |
| Sửa lệch tỉ lệ làm ở gợi ý/DailyPlan (`done_rate_all`) | ĐẠT | `rep::test_shown_sources_report_full_denominator_so_ignored_replaced_items_count`, `rep::test_group_numbers_exclude_superseded_from_denominator`. 5 mutation Mục 2 đều đỏ. Commit `ba817b5`, `223cad6` |

## A. Chống nhân đôi khi tải lại trang

| Mục | Trạng thái | Bằng chứng |
|---|---|---|
| A1. Lần chọn mới đánh dấu `superseded_at` (cùng người, cùng nguồn, chưa trả lời, trong 24 giờ, bài chưa được nộp) | ĐẠT | `sup::test_five_reloads_leave_one_live_row_and_done_rate_is_honest`, `sup::test_other_users_rows_are_never_marked`, `sup::test_answered_and_already_submitted_rows_are_not_marked`, `sup::test_only_same_source_and_last_24h_are_marked` |
| A2. Gắn bài nộp ưu tiên dòng chưa bị thay thế; dùng dòng đã bị thay thế khi đó là dòng khớp duy nhất | ĐẠT | `sup::test_link_prefers_live_row_but_uses_superseded_row_if_it_is_the_only_match` |
| A3. Script xuất có cột `superseded`, dòng "% bị thay thế", mẫu số bỏ bản sao | ĐẠT | `exp::test_done_rate_excludes_superseded_unanswered_rows`. Trên DB test: 5 lần tải lại cho `superseded_share` = 0,8 và tỉ lệ được làm 1,0 (trước đây là 1/5) |
| A4. Bất biến: lỗi log không làm hỏng chọn bài | ĐẠT | `sup::test_supersede_failure_does_not_break_pick` và các test Tuần 15 trong `test_selection_log.py` vẫn đạt |

## B. Log gợi ý bài học và DailyPlan

| Mục | Trạng thái | Bằng chứng |
|---|---|---|
| B1. Cột `lesson_id` (≤ 80, phải có trong đồ thị) và `payload_hash`; migration `b8d4f2a6c519` | ĐẠT | `mig::test_week17_columns_round_trip`, `shown::test_lesson_outside_graph_is_rejected`. Upgrade → downgrade → upgrade và `alembic check` chạy thật trên DB test (xem mục cuối) |
| B2. Gợi ý: ghi khi hiện, chống trùng bằng SHA-256 trong ngày địa phương | ĐẠT | `shown::test_reloading_recommendations_logs_one_batch` (5 lần tải → 1 bộ), `shown::test_changed_recommendations_write_new_batch_and_supersede_old`, `shown::test_hash_is_order_insensitive_and_changes_with_content`, `shown::test_dedupe_is_per_local_day_in_bangkok`, `shown::test_utc_midnight_is_not_a_new_day_in_bangkok` |
| B3. DailyPlan: `reason_code='plan_step'`, ghi 1 lần/ngày | ĐẠT | `shown::test_daily_plan_logged_once_with_plan_step` (3 lần tải → 1 lần ghi) |
| B4. Gắn bài nộp vào dòng gợi ý/DailyPlan, mỗi dòng chỉ gắn một lần, không gắn nhầm người | ĐẠT | `shown::test_attempt_links_to_next_row_and_recommendation_row`, `shown::test_recommendation_row_is_linked_once_and_never_to_other_user` (dòng người khác tạo SAU), `shown::test_retry_attempt_does_not_link_shown_rows` |
| B5. SAVEPOINT + try/except | ĐẠT | `shown::test_logging_errors_do_not_break_pages`, `shown::test_sql_error_inside_shown_log_keeps_session_usable` |
| B6. Quyền riêng tư, xuất, xóa | ĐẠT | `shown::test_export_and_delete_cover_shown_rows`: xuất có `lesson_id` và `superseded_at`, không có `payload_hash` và `seed`; xóa tài khoản xóa hết dòng của mình, giữ dòng người khác. Tài liệu: `docs/PRIVACY_NOTES.md` |

## C. Báo cáo chỉ đọc

| Mục | Trạng thái | Bằng chứng |
|---|---|---|
| C1. Theo nguồn × lý do; nhóm < 5 người in "quá ít, không đọc" | ĐẠT | `rep::test_small_groups_are_masked_and_numbers_hidden`, `rep::test_group_numbers_exclude_superseded_from_denominator` |
| C2. Mastery trước/sau (≥ 3 lần làm), phân bố confidence, có nhãn | ĐẠT | `rep::test_mastery_and_confidence_are_masked_below_five_users`, `rep::test_collect_and_render_are_anonymous` |
| C3. Ẩn danh, READ ONLY, mặc định DB test | ĐẠT | `rep::test_collect_and_render_are_anonymous` (không có email/`user_id` trong bản in), `rep::test_main_reads_test_db_in_read_only_mode`. Chạy thật `python scripts/personalization_report.py`: in "DB: ai_language_tutor_test (chỉ đọc)" |
| C (trên dữ liệu thật) | CHƯA KIỂM CHỨNG | DB chính chưa nâng cấp và chưa có người dùng thật sinh log mới |

## D. Kế hoạch hiệu chỉnh

| Mục | Trạng thái | Bằng chứng |
|---|---|---|
| D. `docs/tuan-17/KE_HOACH_HIEU_CHINH.md` (chỉ đề xuất, không đổi số) | ĐẠT (đã viết, **chờ duyệt**) | `git diff 3f2ec1d -- backend/app/learning/mastery.py backend/app/learning/scheduler.py backend/app/learning/selection.py languages/en.yaml languages/en_personalization.yaml` cho kết quả rỗng |

## Sai lệch so với prompt (nói thẳng)

1. **DailyPlan không có mã lý do.** Mọi bước dùng chung `reason_code='plan_step'`; không bịa mã khác cho "Luyện lỗi" và "Bài luyện".
2. **`candidate_count` của DailyPlan là số bước của kế hoạch**, không phải số bài ứng viên.
3. **Bước chính tả, từ mới và thẻ ôn từ vựng (`v-…`) không được ghi**, vì không trỏ tới bài tập nào.
4. **Chống trùng gợi ý so với lần ghi GẦN NHẤT trong ngày**, không so với mọi lần trong ngày. Vì vậy A → B → A ghi lại A.
5. **`mastery_at_pick` ở dòng gợi ý và DailyPlan là số đang lưu (chưa tính quên)**, khác với `exercises_next`.
6. **Phần B và B4 tách hai commit nhờ dựng bản trung gian.** Bản trung gian đã chạy test (29 đạt) trước khi commit.
7. **Bộ test có hai chỗ yếu, bắt được nhờ mutation, đã sửa:**
   - Test "gắn nhầm người" ban đầu tạo dòng của người khác TRƯỚC, nên không bắt lỗi. Commit `b3ae5e7`.
   - Test cột "làm(tất cả)" bị lời lưu ý cuối bảng che mất. Commit `223cad6`.

## Mutation

Bộ mutation có 21 lần, gồm 16 lần cho Phần A/B/C và 5 lần cho lỗi lệch tỉ lệ.

- **Lượt đầu:** 20/21 làm test đỏ. Mutation "bỏ tiêu đề cột làm(tất cả)" vẫn xanh.
- **Sửa:** cho test kiểm đúng dòng tiêu đề (commit `223cad6`).
- **Chạy lại 5 mutation Mục 2:** 5/5 đỏ.
- **Khôi phục:** bằng `cmp`, 21/21 giống hệt. `git status` sạch sau mỗi lượt.

## Kiểm tra cổng cuối

Số thật, chạy ngày 2026-12-22:

| Lệnh | Kết quả |
|---|---|
| `pytest` (đầy đủ, `LLM_PROVIDER=fake`, DB test) | 1901 đạt, 9 bỏ qua, 0 lỗi (218,98 s) |
| `npm test` (node:test) | 117/117 |
| Vitest | 31 tệp, 210/210 |
| `tsc -b` | exit 0 |
| `vite build` | index 153.92 kB, vendor 261.57 kB |
| `ruff check backend` | All checks passed |
| `scripts/eval_freeze.py --check` | KHỚP manifest |
| `alembic check` (DB test) | No new upgrade operations detected |
| upgrade → downgrade → upgrade `b8d4f2a6c519` (DB test) | a7e3c9d1f428 ⇄ b8d4f2a6c519 hai vòng, cuối cùng ở `b8d4f2a6c519 (head)` |

## CHƯA KIỂM CHỨNG

- Nhãn "Đang làm quen" trên trình duyệt thật.
- "Bài hôm nay" và trang Học trên DB chính sau khi nâng cấp lên `b8d4f2a6c519`.
- Báo cáo trên dữ liệu người dùng thật.
