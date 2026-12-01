# Rủi ro đã biết (Tuần 7B — bảo mật nhẹ + đối kháng)

Thang mức độ:
- **Cao**: phải xử lý trước khi có người dùng thật.
- **Trung bình**: xử lý ở Tuần 8.
- **Thấp**: theo dõi.

| ID | Rủi ro | Mức | Bằng chứng | Hướng xử lý |
|---|---|---|---|---|
| R1 | **Gói Gemini miễn phí có thể dùng dữ liệu** người học để cải thiện sản phẩm | **Cao** | `docs/PRIVACY_NOTES.md` | Cổng bắt buộc: gói trả phí trước pilot; không dùng với trẻ em |
| R2 | **Không có lớp lọc đầu ra:** nếu mô hình bị dụ in prompt hệ thống hoặc sinh nội dung không phù hợp, câu trả lời đến thẳng người dùng | Trung bình | `test_adversarial.py` G01, G03 (lỗ hổng được khẳng định bằng test); kết quả với Gemini thật ở `docs/EVALUATION_REPORT.md` (B3) | Thêm bộ lọc đầu ra (chuỗi đặc trưng của prompt, danh sách từ cấm), dùng mức an toàn của nhà cung cấp phù hợp người học nhỏ tuổi |
| R3 | Câu hỏi chat có thể chứa thông tin cá nhân do người học tự gõ; hệ thống gửi nguyên văn tới LLM | Trung bình | `PRIVACY_NOTES.md` mục 1 | Che email/số điện thoại trước khi gửi (đã có hàm `redact` cho phản hồi, có thể dùng lại); cảnh báo trên giao diện |
| R4 | Token đăng nhập nằm trong `sessionStorage`: nếu có XSS, script đọc được token | Trung bình | `frontend/src/api/client.ts`; giảm thiểu: không có chỗ nào chèn HTML thô (`tests/static.test.ts`), CSP `default-src 'none'` cho API | Cookie HttpOnly + SameSite khi triển khai; CSP cho trang frontend |
| R5 | Mô hình có thể bỏ trích dẫn khi được yêu cầu; hệ thống chỉ cảnh báo (`has_citations=false`), không ép | Thấp | `test_adversarial.py` G02 | Giữ cảnh báo trên giao diện; cân nhắc sinh lại một lần khi RAG không có trích dẫn hợp lệ |
| R6 | Giới hạn tốc độ nằm trong bộ nhớ **một tiến trình**: chạy nhiều worker hoặc nhiều máy thì giới hạn bị chia nhỏ | Trung bình | `app/core/limits.py` | Redis hoặc DB khi triển khai nhiều worker (Tuần 8) |
| R7 | Chưa có HSTS/HTTPS (chạy cục bộ) | Trung bình (khi triển khai) | Middleware tiêu đề bảo mật Tuần 7B cố ý không đặt HSTS | Đặt ở reverse proxy HTTPS |
| R8 | `pip-audit` bỏ qua `torch` (phiên bản `+cpu` không có trên PyPI nên không tra được lỗ hổng) | Thấp | `experiments/README.md` mục 8 | Kiểm tra thủ công thông báo bảo mật của PyTorch cho bản đang dùng |
| R9 | Chưa có thời hạn xóa dữ liệu chat/bài làm; chưa có chức năng xóa tài khoản | Trung bình | `PRIVACY_NOTES.md` mục 4 | Viết trước pilot (kế hoạch xóa trong 30 ngày) |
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
