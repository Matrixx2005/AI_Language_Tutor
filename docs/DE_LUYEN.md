# Đề luyện: hướng dẫn cho admin

Admin tải đề bằng Word hoặc Excel, tự duyệt rồi xuất bản. Mọi học viên (kể cả tài khoản trẻ em, ở bất kỳ trình độ nào) đều làm được mọi đề; trang Luyện đề mặc định hiện tất cả đề, lọc theo bậc A1, A2, B1 nếu muốn.

## Mở trang quản lý

1. Bấm đúp `quan_ly_de.bat` ở thư mục dự án và nhập email admin.
2. Nếu email chưa có tài khoản, gõ `c` để tạo rồi đặt mật khẩu ngay trong cửa sổ lệnh (chỉ cần một lần).
   Email đã đăng ký trên web học thì dùng luôn, mật khẩu giữ nguyên.
3. Trang quản lý mở ở http://127.0.0.1:8501. Nhập **mã truy cập** hiện trong cửa sổ lệnh.
4. Đăng nhập ở trang **Tài khoản**, rồi mở trang **Đề luyện**.

Quyền admin chỉ có hiệu lực cho lần mở đó. Muốn bật cố định trên máy chủ, đặt `EXERCISE_ADMIN_ENABLED=true` và
`EXERCISE_ADMIN_EMAILS=email1,email2` trong `.env`, kèm `STREAMLIT_ACCESS_CODE` cho Streamlit.

## Đăng đề từ file Word (nhanh nhất)

Soạn như đề giấy thông thường (cùng cách với Azota). Nút **Tải file Word mẫu** có sẵn 3 câu ví dụ.

| Phần | Cách ghi |
|---|---|
| Câu hỏi | `Câu 1.` hoặc `Question 1.` hoặc `1.` ở đầu dòng. Số Word tự đánh cũng nhận. |
| Phương án | `A.` `B.` `C.` `D.` (cũng nhận `A)`, `(A)`, `A/`, `a.`), mỗi dòng một phương án hoặc chung một dòng |
| Điền từ | Câu không có phương án. Nhiều đáp án thì ngăn bằng dấu `\|` |
| Đáp án (chọn một cách) | gạch chân **chữ cái** `A.`; dấu `*` trước chữ cái; tô màu hoặc in đậm riêng phương án đúng; dòng `Đáp án: B`; bảng đáp án cuối đề; file đáp án riêng; hoặc dán `1A 2C 3B` |
| Phát âm, tìm lỗi sai | gạch chân phần chữ cần hỏi như đề giấy. Câu tìm lỗi gạch chân đúng 4 chỗ thì không cần ghi lại phương án. |
| Không bắt buộc | dòng `Lời giải: …`, dòng `[Chủ đề: tên bài]` |
| Hết đề | dòng `HẾT` hoặc `BẢNG ĐÁP ÁN` |

1. Mở **Tải đề mới lên → Từ file Word**, chọn file đề (và file đáp án nếu để riêng), bấm **Đọc file**. Bước này chưa lưu gì.
2. Xem bảng **Cần xem lại**: mỗi câu có ghi lý do (thiếu đáp án, hai nguồn đáp án khác nhau, có hình, trùng câu…). Sửa ngay trong bảng rồi tích **Lưu**.
3. Nhập tên đề, trình độ, bấm **Lưu nháp**. Sau đó làm thử, duyệt và xuất bản như đề Excel.

Đề đánh số lại từ 1 ở mỗi phần: đáp án cũng phải chia phần theo đúng thứ tự (ví dụ `Phần I: 1A 2B`, `Phần II: 1C 2D`), app sẽ ghép theo phần. Số phần không khớp thì
các câu trùng số được để trống đáp án.

Khi hai nguồn đáp án khác nhau, app để trống đáp án và báo lại, không tự chọn. App đọc bằng quy tắc cố định, không dùng AI.

Trong bảng xem trước, form sửa câu và file Excel, chữ gạch chân ghi là `<u>…</u>` (ví dụ `n<u>a</u>me`); học viên thấy chữ được gạch chân.

Chưa hỗ trợ: hình ảnh, công thức, câu nhiều ý a) b) c). Các câu này vẫn được đọc ra và
báo ở **Cần xem lại**. Đoạn văn đọc hiểu được gắn sẵn vào từng câu, học viên chỉ thấy một lần (tối đa 2000 ký tự mỗi câu). File `.doc` cũ phải lưu lại thành `.docx`. Tối đa 5 MB, 200 câu.

## Đăng đề từ file Excel

Muốn thử nhanh: dùng sẵn `docs/DE_MAU_A2.xlsx` (12 câu A2, chủ đề khớp tên bài học), nhập 10 phút để có chế độ Thi thử.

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
Cột **Chủ đề** dùng để gợi ý phần nên ôn sau khi học viên nộp bài. Nếu ghi **đúng tên một bài ngữ pháp** trong app
(tiếng Việt hoặc tiếng Anh, ví dụ `Thì quá khứ đơn`, `Quá khứ đơn` hay `past simple`), học viên có thêm nút
**Học bài** dẫn thẳng tới bài đó. Tên không khớp bài nào thì vẫn hiện chủ đề, chỉ không có nút (app không đoán).

**Số phút làm bài**: để 0 nếu đề không tính giờ. Có số phút thì học viên chọn được **Luyện tự do** hoặc
**Thi thử có giờ** (đồng hồ đếm ngược, hết giờ bài tự nộp với các câu đã lưu; máy chủ cũng tự nộp nếu học viên
tắt trang).

Lựa chọn A–D được **xáo thứ tự riêng cho mỗi lượt làm**, trừ câu có lựa chọn nhắc tới lựa chọn khác
(`All of the above`, `None of these`, `Both A and B`, `Cả A và B`, `Tất cả đều đúng`…): câu đó giữ nguyên thứ tự.
Phần xem lại sau khi nộp luôn theo thứ tự gốc trong file.

## Sửa đề

- Đề nháp, đã duyệt hoặc đang ẩn mà **chưa có ai làm**: sửa ở tab **Sửa**. Sửa xong phải duyệt lại.
- Đề **đã có người làm**: bấm **Tạo bản mới để sửa**. Khi bản mới xuất bản, bản cũ tự ẩn và điểm cũ vẫn giữ nguyên.

## Học viên làm đề thế nào

- **Bảng số câu**: nhảy tới câu bất kỳ, thấy câu nào đã trả lời; nộp được từ bảng này mà không cần tới câu cuối.
- **Đánh dấu xem lại**: gắn cờ câu còn phân vân (chỉ lưu trên máy học viên, không ảnh hưởng điểm).
  Khi nộp mà còn câu trống hoặc câu đang đánh dấu, app hỏi lại trước.
- **Kết quả**: điểm, thời gian làm, so với lần làm cả đề trước, chủ đề nên ôn (kèm nút Học bài nếu khớp),
  lọc "Chỉ xem câu chưa đúng".
- **Làm lại các câu chưa đúng**: lượt mới chỉ gồm các câu chưa đúng (kể cả bỏ trống), không tính giờ và
  không tính vào "Điểm cao nhất" của đề.

## Cài trên máy khác

Tạo bảng một lần: `cd backend` rồi `..\.venv\Scripts\alembic.exe upgrade head`.
