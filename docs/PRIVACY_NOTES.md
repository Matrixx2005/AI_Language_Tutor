# Ghi chú quyền riêng tư (Tuần 7B)

> ## ⛔ CỔNG BẮT BUỘC TRƯỚC PILOT
> Ứng dụng đang dùng **Gemini API gói miễn phí**.
>
> Theo điều khoản của Google cho dịch vụ không trả phí, nội dung gửi tới API **có thể được dùng để cải thiện sản phẩm và có thể được người xem xét**. Điều khoản có thể thay đổi: **chủ dự án phải đọc lại bản hiện hành** tại trang điều khoản Gemini API trước khi quyết định.
>
> Vì vậy:
> 1. **Không dùng với trẻ em**.
> 2. **Không chạy pilot với người thật** cho đến khi chuyển sang **gói trả phí** (hoặc nhà cung cấp có cam kết không dùng dữ liệu để huấn luyện), và cập nhật tài liệu này.
> 3. Đọc lại điều khoản về **độ tuổi người dùng** của API.
>
> Claude **không** bật chế độ nào cho người dùng thật.

## 1. Dữ liệu gửi tới Gemini (chỉ khi `LLM_PROVIDER=gemini`)

| Tính năng | Nội dung gửi đi | Không gửi |
|---|---|---|
| Chat gia sư | Prompt hệ thống (quy tắc gia sư, trình độ), tối đa 3 đoạn bài học được truy xuất, câu hỏi hiện tại và tối đa `CHAT_HISTORY_TURNS` (10) lượt hỏi–đáp gần nhất của **cuộc trò chuyện đó** | Email, tên hiển thị, mật khẩu, mục tiêu học tập, cuộc trò chuyện khác |
| Ngữ cảnh người học (`LEARNER_CONTEXT_IN_TUTOR`, mặc định bật) | Trình độ; tối đa 3 tên chủ đề chưa vững; tối đa 3 **tên** loại lỗi trong 7 ngày | Câu trả lời gốc của các bài khác |
| Hỏi về bài làm (`attempt_id`) | Đề bài, câu trả lời của người học cho **bài đó**, đáp án, giải thích (mỗi trường ≤ 300 ký tự) | — |
| Chấm bài dịch / sửa lỗi gần đúng | Đề, rubric/đáp án tham chiếu, câu trả lời của người học (≤ 400 ký tự) | Thông tin tài khoản |
| Viết lại truy vấn (`RAG_QUERY_REWRITE`, mặc định **tắt**) | Câu hỏi | — |
| Sinh bài tập (script ngoài app) | Nội dung bài học của corpus | Không có dữ liệu người học |

**Gửi tới TypeSafe AI (Jev), chỉ khi có `TYPESAFE_API_KEY`:** câu hỏi hiện tại ở "Giải thích", "So sánh", "Kiểm tra câu của mình" (đã che PII), kèm tên và đoạn đầu các bài học. Chỉ với tài khoản **người lớn**; trẻ em và thiếu niên không gửi vì chưa rõ quy định về tuổi. Không gửi lịch sử chat, trình độ hay thông tin tài khoản. TypeSafe nói không dùng dữ liệu khách hàng để huấn luyện (docs.typesafe.ai/models, xem 2026-12-17); chủ dự án cần tự đọc điều khoản và thời gian lưu trước khi cho người dùng thật dùng.

**Jev chấm sơ bộ câu dịch (`JEV_PREGRADE_ENABLED`, mặc định tắt, sau đăng ký):** khi bật, gửi thêm đề tiếng Việt và câu dịch của người học (đã che PII lúc nộp) cho bài `translate_vi_en`. Chỉ áp dụng với tài khoản **người lớn**; trẻ em, thiếu niên và tài khoản chưa có hồ sơ không gửi. Không gửi đáp án tham chiếu, lịch sử hay thông tin tài khoản; không ghi log nội dung.

**Jev gợi ý nhãn — bước 7, pha 1 (sau đăng ký), chỉ chạy bằng script khi chủ dự án cho phép (`--i-know-real-jev`):**
- Hướng 1 (`scripts/jev_tag_exercises.py`): chỉ gửi đề và đáp án của bài tập. Không có dữ liệu người học.
- Hướng 2 (`scripts/jev_label_errors.py`): gửi đề, câu trả lời **sai** của người học và **đáp án tham chiếu**, kèm danh mục lỗi. Câu trả lời đã được che PII lúc nộp và được che thêm một lần trước khi gửi. Chỉ tài khoản **người lớn**; trẻ em và thiếu niên không bao giờ được gửi. Không gửi user_id, email, nhóm tuổi hay attempt_id; không ghi log nội dung.
- Kết quả chỉ nằm trong bảng `ai_labels` với trạng thái `unreviewed`. API người học không đọc bảng này. Xóa tài khoản thì nhãn gắn với bài làm của người đó cũng bị xóa.

Lưu ý: người học có thể **tự gõ** thông tin cá nhân vào câu hỏi. Prompt dặn mô hình không hỏi và không lặp lại thông tin cá nhân, nhưng hệ thống **chưa lọc** câu hỏi trước khi gửi (xem `docs/KNOWN_RISKS.md`, R3).

## 2. Dữ liệu lưu trong PostgreSQL

| Bảng | Dữ liệu | Ghi chú |
|---|---|---|
| `users` | Email, mật khẩu đã băm | `is_synthetic` cho tài khoản demo/thử tải |
| `learner_profiles` | Tên hiển thị, trình độ, mục tiêu học tập, mục tiêu ngày | — |
| `chat_sessions` / `chat_messages` | Toàn văn câu hỏi và câu trả lời | Chưa có thời hạn xóa tự động |
| `exercise_attempts` / `error_events` | Câu trả lời bài tập, loại lỗi | — |
| `topic_mastery` / `review_items` | Mức thành thạo, lịch ôn | — |
| `selection_events` (Tuần 15 + 17, sau đăng ký) | Mỗi lần máy chọn bài, hiện gợi ý bài học, hoặc xếp bài vào DailyPlan: nguồn, mã lý do, mã bài/chủ đề/dạng/cấp, `lesson_id` (mã bài học trong đồ thị), mastery lúc chọn, số ứng viên, seed, `superseded_at` (bị lần chọn mới thay thế), `payload_hash` (SHA-256 của bộ gợi ý, chống ghi trùng), `attempt_id` và thời điểm trả lời | **Không** lưu câu trả lời hay văn bản người học gõ. Xuất dữ liệu có `lesson_id` và `superseded_at`, **không** có `seed` và `payload_hash`. Xóa tài khoản xóa hết |
| `exercise_attempts.elapsed_ms` / `elapsed_capped` (Tuần 15) | Thời gian làm bài do **máy chủ** tính (lúc nộp − lúc chọn), tối đa 10 phút | Không nhận số thời gian từ trình duyệt |
| `feedback` (Tuần 7B) | 👍/👎, bình luận ≤ 300 ký tự (email và dãy số dài **bị che trước khi lưu**), chế độ RAG/dạng bài | Không lưu nội dung câu trả lời được đánh giá (chỉ tham chiếu id) |
| `llm_usage` | Thời điểm, mục đích, model, số token, `user_id` | **Không** lưu nội dung |

**Log:** chỉ lưu metadata như độ dài, số token, mã lỗi, `user_id` rút gọn. Có test bảo đảm log **không** chứa nội dung người học, bình luận phản hồi hay email (`backend/tests/test_security_week7.py`).

## 3. Quyền truy cập

Mọi dữ liệu học tập chỉ chủ tài khoản xem được. Truy cập dữ liệu của người khác trả 404, có test cho mọi route Tuần 5–7.

Trang duyệt bài cần cờ `EXERCISE_ADMIN_ENABLED` **và** email nằm trong `EXERCISE_ADMIN_EMAILS`.

## 4. Việc đã bổ sung ở Tuần 8 và việc còn thiếu trước khi triển khai công khai

- **Đã hoàn thành (Tuần 8):**
  - Tự xóa tài khoản và toàn bộ dữ liệu học tập (`POST /api/v1/account/delete` + trang `/account/delete`, giữ `llm_usage` với `user_id = NULL`).
  - Script xóa dữ liệu pilot theo thời hạn 30 ngày (`scripts/purge_pilot_data.py`, mặc định `--dry-run`).
  - Che email và số điện thoại trong câu hỏi chat trước khi gửi tới LLM (`app/llm/safety.py`).
  - Trang tĩnh chính sách riêng tư tiếng Việt ngay trong ứng dụng (`/privacy`).
- **Còn lại nếu triển khai online công khai (P2):**
  - Cookie `HttpOnly` + CSRF thay cho `sessionStorage`.
  - HTTPS (HSTS) ở reverse proxy.
  - Chuyển sang gói Gemini trả phí (cổng bắt buộc trước pilot).
- **Bổ sung Tuần 10 (An toàn trẻ em & âm thanh):**
  - **Không thu âm, không xin quyền micro**: chế độ Chép chính tả chỉ phát âm thanh một chiều qua `window.speechSynthesis` của trình duyệt (ưu tiên giọng cục bộ `voice.localService === true`), không lưu tệp âm thanh nào trên máy chủ.
  - **Xuất & xóa đầy đủ**: toàn bộ 5 bảng mới của Tuần 10 (`vocab_progress`, `dictation_attempts`, `dictation_flags`, `story_pack_attempts`, `daily_plan_completions`) đều được đưa vào `GET /api/v1/account/export` và xóa sạch khi người dùng gọi `POST /api/v1/account/delete`.
- **Bổ sung Tuần 12 (Nhóm tuổi & che PII khi làm bài):**
  - **Nhóm tuổi tự chọn (`learner_profiles.age_group`: `child | teen | adult`, mặc định `adult`)**: chỉ dùng để điều chỉnh giọng điệu gia sư AI (`prompts/en/tutor_child.md` cho `child`). **Không hỏi, không lưu ngày sinh/tuổi cụ thể**; được đưa vào `GET /api/v1/account/export` và xóa theo tài khoản. Tên bạn đồng hành (`buddy_name`) không bao giờ được chèn vào prompt LLM.
  - **Che PII trong câu trả lời bài tập**: `redact_answer_pii` tự động che email, số điện thoại, số định danh trước khi lưu `exercise_attempts.answer` vào cơ sở dữ liệu.
- **Bổ sung Tuần 13 (sau đăng ký — thẻ ngữ cảnh + giáo viên ảo, mặc định TẮT):**
  - **Thẻ ngữ cảnh (`PERSONALIZED_CONTEXT`)** chỉ chứa trình độ, nhóm tuổi, tối đa 3 mã lỗi, tối đa 2 tên bài yếu, số từ đang ôn và tóm tắt phiên dạng có cấu trúc (mã kịch bản + số lượt). **Không** có tên, email, văn bản người học gõ. Khi bật, thẻ THAY khối hồ sơ C5 (không gửi hai đoạn mô tả người học). Log chỉ ghi `used=True/False`, không ghi nội dung thẻ.
  - **Giáo viên ảo (`TEACHER_ENABLED`)**: câu người học được **che PII (email, SĐT, dãy số định danh) trước khi lưu và trước khi gửi LLM**; bảng mới `teacher_sessions`, `teacher_turns` chỉ lưu bản đã che. Mỗi lượt gửi LLM tối đa 6 lượt gần nhất của chính phiên đó + system prompt (kịch bản, mục tiêu, danh sách từ) — không gửi hồ sơ, tên hay email. Prompt cấm hỏi thông tin cá nhân; lần thử thật, khi bị hỏi số điện thoại/địa chỉ, giáo viên từ chối và quay lại kịch bản.
  - **Xuất & xóa:** `teacher_sessions` + `teacher_turns` có trong `GET /api/v1/account/export` và bị xóa bởi `POST /api/v1/account/delete` (và `scripts/purge_pilot_data.py`, vốn gọi `delete_account`).
  - **Không micro, không nhận giọng:** nút "Nghe" chỉ phát một chiều bằng `window.speechSynthesis`.
- **Bổ sung Tuần 13 – Lượt 2 (sau đăng ký, mặc định TẮT, không gọi LLM, không bảng mới):**
  - **Báo cáo điểm cần luyện / thư tuần / bài học nhỏ** tính tại chỗ từ dữ liệu đã có (`topic_mastery`, `error_events`, `exercise_attempts`, `dictation_attempts`, `story_pack_attempts`, `vocab_progress`). **Không lưu thêm gì**; không gửi ra ngoài. Mọi truy vấn chỉ lọc theo `user_id` của người đang đăng nhập (không nhận `user_id` từ URL), có test cô lập dữ liệu giữa hai tài khoản.
  - **Thư tuần không đếm ngày nghỉ**, không chứa nội dung câu trả lời của người học; với nhóm `child` không nhắc điểm cần luyện. Khối "Tóm tắt tuần" ở khu vực phụ huynh dùng cùng dữ liệu, chỉ đọc, không đổi quyền.
  - **Trạng thái "đã đóng thư hôm nay"** chỉ lưu ngày (`YYYY-MM-DD`) trong `localStorage` của trình duyệt, không gửi lên máy chủ.
  - **Thống kê band (`scripts/band_stats.py`)** là CLI chỉ đọc cho chủ dự án, không có endpoint: không đọc/in `user_id` hay email (có chốt chặn từ chối đầu ra chứa `@`), loại tài khoản `is_synthetic` theo mặc định, k-ẩn danh k = 5 (ô < 5 in "<5", che cả tỷ lệ khi phần bù < 5).
  - **Placement thích ứng** chỉ là module + mô phỏng trên người học giả lập; không đụng dữ liệu người học.
- **Bổ sung Tuần 15 (sau đăng ký — log quyết định chọn bài, không gọi LLM):**
  - **Nhóm dữ liệu mới:** bảng `selection_events` (log chọn bài) và hai cột `exercise_attempts.elapsed_ms`, `elapsed_capped`. Mục đích duy nhất là đánh giá cá nhân hóa sau này (pilot có nhóm đối chứng). Hiện **không** dùng để đổi mastery hay chọn bài.
  - **Không lưu nội dung:** không có câu trả lời, văn bản người học, email, tuổi trong bảng mới. Mức gợi ý đã hiện không lưu thêm, mà suy từ `attempt_index` có sẵn.
  - **Xuất và xóa:** `GET /api/v1/account/export` có khóa `selection_events` (không gồm `seed`, vì đó chỉ là chi tiết kỹ thuật) và `elapsed_ms`/`elapsed_capped` trong `exercise_attempts`. `POST /api/v1/account/delete` xóa `selection_events` trước `exercise_attempts`, và `scripts/purge_pilot_data.py` cũng làm vậy vì gọi chung `delete_account`.
  - **Thời hạn lưu:** theo quy định hiện có (`DATA_RETENTION_DAYS`, mặc định 30 ngày, xóa bằng `scripts/purge_pilot_data.py` theo tài khoản). Chưa có thời hạn riêng cho log; **chủ dự án cần quyết định** có rút ngắn hay không.
  - **Script phân tích `scripts/export_selection_log.py`** là CLI chỉ đọc, không có endpoint. Mặc định đọc DB test. `user_id` được băm HMAC-SHA256 với muối cục bộ (`SELECTION_LOG_SALT` hoặc `data/private/selection_log_salt.txt`, thư mục đã bị `.gitignore`). Script không in muối; CSV ghi vào `data/private/selection_log/`.
  - **Quyền:** không có endpoint đọc log mới. Người học chỉ thấy log của chính mình qua trang xuất dữ liệu. Đã có test kiểm A không thấy log của B, và bài nộp của B không bị gắn vào log của A.
- **Bổ sung Tuần 17 (sau đăng ký, không gọi LLM):**
  - **Cột mới trong `selection_events`:**
    - `superseded_at`: thời điểm dòng bị thay thế.
    - `lesson_id`: mã bài học, phải có trong đồ thị bài học.
    - `payload_hash`: mã băm của danh sách mã bài và mã lý do, không chứa thông tin người học.
    - Không có cột văn bản tự do.
  - **Nguồn mới:** `recommendation` (gợi ý hiện ở trang Học) và `daily_plan` (bước bài tập của "Bài hôm nay").
  - **Xuất và xóa:**
    - Xuất dữ liệu thêm `lesson_id` và `superseded_at`, không có `payload_hash` và `seed`.
    - Xóa tài khoản vẫn xóa mọi dòng `selection_events` của người đó, và giữ nguyên dữ liệu người khác.
    - Test chứng minh: `backend/tests/test_selection_shown.py::test_export_and_delete_cover_shown_rows`.
  - **Báo cáo `scripts/personalization_report.py`:**
    - CLI, giao dịch READ ONLY, mặc định đọc DB test.
    - Không in `user_id` hay email. Người học được đếm qua HMAC với muối ngẫu nhiên tạo mới mỗi lần chạy, không lưu và không in.
    - Nhóm dưới 5 người chỉ in số người kèm câu "quá ít, không đọc".
    - Test chứng minh: `backend/tests/test_personalization_report.py`.
