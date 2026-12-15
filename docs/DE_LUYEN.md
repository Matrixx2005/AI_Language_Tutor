# Đề luyện: hướng dẫn cho admin

Admin tải đề bằng Excel, tự duyệt rồi xuất bản. Học viên teen và người lớn tự chọn bậc A1, A2 hoặc B1 để luyện.

## Mở trang quản lý

1. Bấm đúp `quan_ly_de.bat` ở thư mục dự án và nhập email admin.
2. Nếu email chưa có tài khoản, gõ `c` để tạo rồi đặt mật khẩu ngay trong cửa sổ lệnh (chỉ cần một lần).
   Email đã đăng ký trên web học thì dùng luôn, mật khẩu giữ nguyên.
3. Trang quản lý mở ở http://127.0.0.1:8501. Nhập **mã truy cập** hiện trong cửa sổ lệnh.
4. Đăng nhập ở trang **Tài khoản**, rồi mở trang **Đề luyện**.

Quyền admin chỉ có hiệu lực cho lần mở đó. Muốn bật cố định trên máy chủ, đặt `EXERCISE_ADMIN_ENABLED=true` và
`EXERCISE_ADMIN_EMAILS=email1,email2` trong `.env`, kèm `STREAMLIT_ACCESS_CODE` cho Streamlit.

## Đăng một đề

1. **Tải file Excel mẫu**, điền mỗi dòng một câu. Xóa hai dòng ví dụ.
2. Nhập tên đề, chọn trình độ, ghi nguồn đề, chọn file rồi bấm **Tải lên và kiểm tra**.
   Nếu có lỗi, trang chỉ rõ dòng cần sửa và chưa lưu gì.
3. Mở tab **Làm thử** và làm hết đề để bắt lỗi đáp án.
4. Bấm **Duyệt đề**, rồi **Xuất bản**.

Học viên thấy đề ở **Khám phá → Luyện đề**.

| Cột | Trắc nghiệm | Điền từ |
|---|---|---|
| Dạng câu | `trắc nghiệm` | `điền từ` |
| Câu hỏi | She ___ a student. | They ___ ready. |
| A, B, C, D | 2 đến 4 lựa chọn | để trống |
| Đáp án | chữ cái, ví dụ `A` | `are`; nhiều đáp án thì ngăn bằng dấu `\|` |
| Giải thích, Chủ đề | không bắt buộc | không bắt buộc |

Giới hạn: 200 câu mỗi đề, file tối đa 2 MB. Câu điền từ bỏ qua chữ hoa/thường và dấu câu ở cuối.
Cột **Chủ đề** dùng để gợi ý phần nên ôn sau khi học viên nộp bài.

## Sửa đề

- Đề nháp, đã duyệt hoặc đang ẩn mà **chưa có ai làm**: sửa ở tab **Sửa**. Sửa xong phải duyệt lại.
- Đề **đã có người làm**: bấm **Tạo bản mới để sửa**. Khi bản mới xuất bản, bản cũ tự ẩn và điểm cũ vẫn giữ nguyên.

## Cài trên máy khác

Tạo bảng một lần: `cd backend` rồi `..\.venv\Scripts\alembic.exe upgrade head`.
