# Kịch bản demo 10 phút (Tuần 6A)

Mục tiêu: cho thấy vòng học khép kín — **kiểm tra đầu vào → bài tập có lý do → chấm → lịch ôn → dashboard → hỏi gia sư về chính bài làm** — và các chốt an toàn (không lộ đáp án, không xem dữ liệu người khác, hạn mức LLM).

> Dữ liệu trên dashboard của tài khoản demo là **GIẢ LẬP** (tạo bởi `scripts/seed_demo.py`, gắn `users.is_synthetic = true`). Khi trình bày phải nói rõ điều này; không trình bày như số liệu người dùng thật.

## Chuẩn bị (trước buổi demo, ~5 phút)

```powershell
docker compose up -d --wait                       # PostgreSQL + Qdrant
.\start.bat -Streamlit                            # backend :8000 + Streamlit :8501 (thêm -Fake nếu không muốn dùng Gemini)
$env:SEED_DEMO_EMAIL = "demo@example.com"; $env:SEED_DEMO_PASSWORD = "<mật khẩu tự đặt>"
python scripts/seed_demo.py --target main         # CHỈ khi chủ dự án đồng ý ghi dữ liệu giả lập vào DB chính
```

- Mặc định `seed_demo.py` ghi vào **DB test**. Demo trên DB chính cần `--target main`; xóa sau buổi demo bằng `python scripts/seed_demo.py --target main --cleanup` (script từ chối xóa tài khoản không phải giả lập).
- Ước tính lời gọi Gemini cho cả kịch bản: **≤ 4** (1 chấm bài dịch + 1–2 câu hỏi gia sư + dự phòng). Kiểm tra trang **Hệ thống** → "Lời gọi LLM thật hôm nay" trước khi bắt đầu.
- Chuẩn bị sẵn một tài khoản **mới** (chưa có dữ liệu) cho phần 1–3 và tài khoản demo đã seed cho phần 4.

## Kịch bản

| Phút | Trang (Streamlit) | Thao tác | Điều cần nói |
|---|---|---|---|
| 0:00–1:00 | Tài khoản | Đăng nhập tài khoản mới | Mỗi người chỉ thấy dữ liệu của mình (owner check → 404). |
| 1:00–2:30 | Kiểm tra đầu vào | Làm nhanh vài câu, nộp, **Áp dụng** trình độ | Ngưỡng xếp trình độ là tạm thời; câu sai ở placement làm mức thành thạo ban đầu của chủ đề đó thấp hơn (0,2 thay vì 0,3). |
| 2:30–4:00 | Bài tập | Lấy bài tiếp theo → đọc dòng **"Vì sao có bài này?"** → làm **sai** một bài trắc nghiệm | `/exercises/next` v2 trả `reason` (ôn đến hạn / chủ đề yếu / chủ đề mới / luyện thêm). Đáp án chỉ hiện **sau khi** chấm xong. |
| 4:00–5:00 | Bài tập | Làm một bài dịch (LLM chấm) | Bài làm được lưu `pending` trước khi gọi LLM; lời gọi được ghi vào `llm_usage` (purpose `grading`). |
| 5:00–6:00 | Ôn tập hôm nay | Mở trang: bài vừa sai **chưa** đến hạn (hạn là 00:00 ngày mai giờ VN) | Leitner 5 hộp, 1/2/4/8/16 ngày; tối đa 15 bài/ngày. |
| 6:00–8:00 | Dashboard (tài khoản demo đã seed) | Chỉ chuỗi ngày, hoạt động 14 ngày, mức thành thạo, lỗi hay gặp, mục tiêu ngày | **Dữ liệu giả lập.** Sao và độ chính xác chỉ tính lần làm đầu → làm lại bài cũ không tăng điểm. Nếu có đề xuất lên cấp: chỉ đề xuất, người học tự bấm. |
| 8:00–9:30 | Chat | Gửi câu hỏi "Vì sao tớ sai?" **kèm bài làm sai** (API: `attempt_id`) | Gia sư nhận bài làm, đáp án đúng và đúng bài học nguồn; bài làm nằm trong khối phân cách (chống prompt injection). Bài chưa chấm → 409, không lộ đáp án. |
| 9:30–10:00 | Hệ thống | Chỉ "Lời gọi LLM thật hôm nay / hạn mức" | `LLM_GLOBAL_PER_DAY` đếm mọi mục đích (chat, chấm, sinh bài, viết lại truy vấn). Khi dùng > 70% hạn mức, hệ thống tự ưu tiên bài chấm bằng quy tắc. |

Ghi chú: trang Chat của Streamlit hiện chưa có ô chọn `attempt_id`; phần 8:00–9:30 trình bày bằng Swagger (`http://127.0.0.1:8000/docs`, `POST /api/v1/chat/sessions/{id}/messages` với trường `attempt_id` lấy từ trang **Lỗi của tôi** hoặc `GET /exercises/history`). Giao diện React cho các tính năng này thuộc Phần B.

## Câu hỏi hay gặp khi bảo vệ — trả lời trung thực

- **"Cá nhân hóa có giúp học tốt hơn không?"** Chưa có dữ liệu người học thật. Mô phỏng (giả lập) cho kết quả **trái chiều tùy giả định** (`experiments/README.md` mục 6): v2 thua random nếu chủ đề yếu nằm ở cấp khác, thắng rõ nếu nằm ở cấp hiện tại.
- **"Tham số lấy ở đâu?"** Chọn tạm thời, ghi trong `languages/en.yaml` và `docs/PERSONALIZATION.md`; chưa hiệu chỉnh.
- **"Dashboard này là người dùng thật à?"** Không — tài khoản demo là giả lập (`is_synthetic = true`).

## Nếu có sự cố

| Triệu chứng | Xử lý |
|---|---|
| Chat/chấm bài trả `429 service_busy` | Hết hạn mức ngày hoặc phút; chuyển backend sang `-Fake` và nói rõ đang dùng LLM giả lập |
| Trang báo "Không kết nối được backend" | `.\start.bat` lại; kiểm tra `docker compose ps` |
| Dashboard trống | Chưa chạy `seed_demo.py` trên đúng DB (`--target main`) |
