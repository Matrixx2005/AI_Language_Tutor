# Thiết kế kỹ thuật Tuần 10 — Bài hôm nay, Từ vựng, Chép chính tả & Gói bài ngắn (`WEEK10_DESIGN.md`)

> **Phạm vi:** Mở rộng **sau đăng ký Tuần 7**, tách hoàn toàn khỏi corpus đóng băng (`data/processed/grammar_lessons_v1.json`) và prompt đóng băng Tuần 7. Mọi dữ liệu mới nằm trong `data/extended/` và các bảng DB mới, mặc định gắn nhãn `chưa duyệt`.

---

## 1. Quyết định tái sử dụng vs tạo bảng mới (Bước 0)

| Thành phần | Quyết định | Lý do kỹ thuật |
|---|---|---|
| **Hàm lịch ôn Leitner (`app/learning/scheduler.py`)** | **Tái sử dụng 100%** | Hàm thuần `start_review`, `after_review`, `is_due_today`, `local_midnight_after` dùng chung cho cả bài tập và thẻ từ vựng (hộp 1–5, khoảng lặp `1, 2, 4, 8, 16` ngày theo `USER_TIMEZONE`). |
| **Tiến độ thẻ từ vựng (`vocab_progress`)** | **Tạo bảng mới** (không nhét vào `review_items`) | Bảng `review_items` có khóa ngoại `NOT NULL` trỏ tới `exercises.exercise_id` và `UniqueConstraint(user_id, exercise_id)`. Tách riêng `vocab_progress(user_id, language_code, word)` giữ nguyên ràng buộc chặt của `review_items`, không phá hợp đồng `/review/due` và hỗ trợ idempotency qua `last_submission_key`. |
| **Chép chính tả (`dictation_attempts`, `dictation_flags`)** | **Tạo bảng mới** | Lưu kết quả chấm tất định theo từ (không lưu âm thanh) và lượt "Báo câu lạ" (ẩn ngay với người báo, ẩn toàn hệ thống khi `count >= DICTATION_FLAG_HIDE_THRESHOLD`, mặc định 2). |
| **Gói bài ngắn (`story_pack_attempts`)** | **Tạo bảng mới** | Lưu điểm bài đố 3 câu của từng gói (`data/extended/packs/*.json`); câu sai chỉ gợi ý nút "Lưu lỗi", tuyệt đối không tự ghi `ErrorEvent`. |
| **Hoàn thành Bài hôm nay (`daily_plan_completions`)** | **Tạo bảng mới** | Ghi nhận hoàn thành theo ngày địa phương (`plan_date`) chỉ khi máy chủ xác nhận người học đã làm đủ số bước tối thiểu (chống cộng điểm giả). |
| **Giới hạn thẻ từ mới/ngày (`learner_profiles.vocab_daily_new_limit`)** | **Thêm cột** (`server_default=5`) | Cho phép khu vực phụ huynh tối giản trong Hồ sơ điều chỉnh số thẻ từ mới mỗi ngày (1–20) cho từng tài khoản. |

## 2. Quy ước kỹ thuật & giới hạn đã biết

- **Ánh xạ mức NGSL → A1/A2/B1 (A1):** hạng `1–800` → `A1`, `801–1800` → `A2`, `1801–2808` → `B1`. Đây là **ánh xạ tần suất xấp xỉ**, không phải chứng chỉ hay chuẩn CEFR chính thức.
- **Chấm chép chính tả tất định (A2):** không gọi LLM; chuẩn hóa NFC, chữ thường, bỏ dấu câu cuối, chuẩn hóa khoảng trắng và dấu nháy cong (`’`/`‘` → `'`), hỗ trợ quy tắc viết tắt tường minh (`I'm` ↔ `I am`, `don't` ↔ `do not`, `can't` ↔ `cannot`, `it's` ↔ `it is`, `we're` ↔ `we are`, `they're` ↔ `they are`, `she's` ↔ `she is`, `he's` ↔ `he is`, `you're` ↔ `you are`, `isn't` ↔ `is not`, `aren't` ↔ `are not`, `wasn't` ↔ `was not`, `weren't` ↔ `were not`, `didn't` ↔ `did not`, `won't` ↔ `will not`).
- **Giới hạn phía trình duyệt của Dictation:** trình duyệt cần văn bản tiếng Anh để phát âm bằng Web Speech API (`speechSynthesis`, ưu tiên `voice.localService`), do đó văn bản câu chỉ gửi kèm khi cần phát âm và nằm phía trình duyệt — đây là **bài tự học**, không phải bài thi chống gian lận. Không lưu âm thanh, không dùng micro.
- **Kế hoạch `DailyPlan` (A3):** hàm thuần tất định theo hạt giống ngày + `user_id`, tổng thời lượng luôn trong `[5, 10]` phút (tối đa 3 thẻ ôn + 3 chính tả + 3 từ mới + 1–2 bài luyện đúng lỗi), xen kẽ dạng bước, không trùng lặp, luôn hợp lệ với người mới chưa có sổ lỗi.
- **Quyền riêng tư (A5):** toàn bộ 5 bảng mới được xuất trong `GET /api/v1/account/export` và xóa sạch trong `POST /api/v1/account/delete` (không ảnh hưởng người dùng khác).
