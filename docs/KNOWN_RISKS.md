# Rủi ro đã biết (Tuần 7B — bảo mật nhẹ + đối kháng)

Thang mức độ:
- **Cao**: phải xử lý trước khi có người dùng thật.
- **Trung bình**: xử lý ở Tuần 8.
- **Thấp**: theo dõi.

| ID | Rủi ro | Mức | Bằng chứng | Hướng xử lý |
|---|---|---|---|---|
| R1 | **Gói Gemini miễn phí có thể dùng dữ liệu** người học để cải thiện sản phẩm | **Cao** | `docs/PRIVACY_NOTES.md` | Cổng bắt buộc: gói trả phí trước pilot; không dùng với trẻ em |
| R2 | **Bộ lọc đầu ra nhẹ (đã giảm thiểu Tuần 8):** đã thêm `app/llm/safety.py` chặn rò rỉ system prompt và từ khóa nguy hiểm rõ ràng; vẫn phụ thuộc một phần vào bộ lọc nhà cung cấp với nội dung tinh vi | Thấp (đã giảm từ Trung bình) | `test_safety_week8.py`, `test_adversarial.py` G01 đã chặn | Tiếp tục bổ sung quy tắc hoặc dùng mức an toàn cao của nhà cung cấp |
| R3 | **Che PII trước khi gửi LLM (đã giảm thiểu Tuần 8):** `redact_pii` che email/số điện thoại trong câu hỏi chat và lịch sử trước khi gửi LLM; thông tin dạng tự do (họ tên, địa chỉ) vẫn do người học tự tránh | Thấp (đã giảm từ Trung bình) | `app/llm/safety.py`, `app/services/chat.py`, `test_safety_week8.py` | Giữ banner cảnh báo cố định trên giao diện |
| R4 | ~~Token đăng nhập nằm trong `sessionStorage`~~ **Đã chuyển sang cookie `HttpOnly` + CSRF (`X-CSRF-Token`, Tuần 8 A4)**; không còn token trong `sessionStorage`/`localStorage` | Thấp (đã giảm từ Trung bình; cần kiểm `Set-Cookie` qua rewrite Vercel→tunnel) | `backend/app/core/csrf.py`, `frontend/src/api/client.ts`, `static.test.ts`, `test_week8_security.py` | Kiểm chứng trên trình duyệt thật khi triển khai |
| R5 | Mô hình có thể bỏ trích dẫn khi được yêu cầu; hệ thống chỉ cảnh báo (`has_citations=false`), không ép | Thấp | `test_adversarial.py` G02 | Giữ cảnh báo trên giao diện; cân nhắc sinh lại một lần khi RAG không có trích dẫn hợp lệ |
| R6 | Giới hạn tốc độ nằm trong bộ nhớ **một tiến trình**: chạy nhiều worker hoặc nhiều máy thì giới hạn bị chia nhỏ | Trung bình | `app/core/limits.py` | Redis hoặc DB khi triển khai nhiều worker (Tuần 8) |
| R7 | Chưa có HSTS/HTTPS (chạy cục bộ) | Trung bình (khi triển khai) | Middleware tiêu đề bảo mật Tuần 7B cố ý không đặt HSTS | Đặt ở reverse proxy HTTPS |
| R8 | `pip-audit` bỏ qua `torch` (phiên bản `+cpu` không có trên PyPI nên không tra được lỗ hổng) | Thấp | `experiments/README.md` mục 8 | Kiểm tra thủ công thông báo bảo mật của PyTorch cho bản đang dùng |
| R9 | **Đã cài đặt (Tuần 8 A5 — cần chạy test DB khi bật Docker):** có `POST /account/delete` + React `/account/delete`, `GET /account/export`, chính sách lưu giữ 30 ngày (`DATA_RETENTION_DAYS=30`) và `scripts/purge_pilot_data.py` | Đã giảm thiểu (chờ chạy test DB thật) | `account.py`, `account_delete.test.tsx`, `test_week8_security.py`, `test_safety_week8.py` | Chạy `pytest backend/tests/test_account_delete.py` khi Docker bật |
| R10 | Bộ truy vấn đánh giá và nhãn chấm do Claude soạn, chưa được người duyệt; corpus chỉ 33 bài | Trung bình (rủi ro giá trị khoa học) | `docs/EVALUATION_REPORT.md`, mục Hạn chế | Duyệt bởi người; mở rộng corpus và bộ đánh giá |
| R11 | Phản hồi 👍/👎: một người có thể gửi nhiều lần (đã chặn bằng cập nhật một bản ghi cho mỗi mục) và tối đa 10 lần/phút; chưa chống tài khoản ảo | Thấp | `test_security_week7.py` | Chấp nhận cho pilot nhỏ có người hướng dẫn |

## Đã sửa trong Tuần 7B

- Thêm tiêu đề bảo mật cho mọi phản hồi:
  - `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cross-Origin-Resource-Policy: same-site`;
  - CSP `default-src 'none'; frame-ancestors 'none'` cho API (trừ `/docs`, `/redoc`);
  - `Cache-Control: no-store` cho `/api/*`.
- Thêm test truy cập chéo tài khoản cho **mọi** route Tuần 5–7, test 401 khi chưa đăng nhập, test log không chứa nội dung người học.

## Đã kiểm, không phát hiện vấn đề

- `pip-audit`: 108 gói, 0 lỗ hổng đã biết (trừ `torch`, xem R8).
- `npm audit`: 0.
- CORS: chỉ cho origin cụ thể, không chấp nhận `*`, không gửi credentials (`tests/test_cors.py`).
- Giới hạn đăng nhập/đăng ký: đã có từ Tuần 3, có test.
