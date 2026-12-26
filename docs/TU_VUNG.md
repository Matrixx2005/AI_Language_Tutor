# Trang Từ vựng

Mục **Từ vựng** trên thanh điều hướng (`/vocab`). Toàn bộ phần này chạy bằng code và dữ liệu có sẵn, không gọi LLM.

## Người học dùng thế nào

1. Mở **Từ vựng**: ô trên cùng cho biết hôm nay có bao nhiêu từ cần ôn.
2. Bấm **Học từ mới**: nếu có từ đến hạn, ứng dụng mời ôn trước (có thể chọn "Để sau"), rồi học tối đa 5 từ mới bằng thẻ.
3. **Kiểm tra cuối buổi**: nối 5 từ vừa học với nghĩa, sau đó hỏi thêm vài từ đã học trước đó.
4. Từ mới luôn đến hạn ôn vào ngày hôm sau.

| Hộp Leitner của từ | Người lớn | Trẻ em (không phải gõ chữ) |
|---|---|---|
| 1 | Từ tiếng Anh → chọn nghĩa | như người lớn |
| 2 | Nghĩa → chọn từ tiếng Anh | như người lớn |
| 3 | Gõ từ còn thiếu vào câu | Chọn từ điền vào câu |
| 4 | Gõ từ theo nghĩa | Nghe rồi chọn từ |
| 5 | Nghe rồi gõ từ | Chọn từ điền vào câu |

Trả lời chưa đúng thì câu quay lại cuối buổi đến khi làm đúng; chỉ lần đầu tính vào lịch ôn. Gõ lệch chính tả nhẹ thì được gõ lại một lần. Mỗi từ chỉ có một tiến độ, dù nằm ở nhiều bộ.

## Bộ từ

| Nhóm | Nguồn | Trạng thái |
|---|---|---|
| 8 chủ đề (49–50 từ mỗi bộ), 8 bộ thiếu nhi (25–27 từ mỗi bộ) | `data/extended/vocab_topics_v1.json` (592 từ khác nhau) | Do AI soạn, người duyệt đã duyệt cả 592 từ (26/12/2026) |
| Từ thông dụng | Danh sách từ có sẵn của dự án (NGSL), bỏ từ chức năng như *the*, *of* | Như trước |
| Từ của tôi | Người học tự lưu, hoặc lưu từ Gia sư và Truyện | Riêng của từng người |

## Duyệt bộ từ bằng Excel

```powershell
python scripts/vocab_topics_xlsx.py export   # tạo docs/tu-vung/TU_VUNG_CHU_DE.xlsx
python scripts/vocab_topics_xlsx.py import   # nhập lại sau khi duyệt
```

Cột `KET_QUA`: `ĐẠT` là duyệt, `LOẠI` là không dùng, để trống là chưa duyệt. Có thể sửa thẳng nghĩa và câu ví dụ trong file. Cột `Bo_tu` không tự nhập: đổi ở đó thì lệnh import chỉ báo lại, phải chuyển từ trong file JSON. Thêm `--file <đường dẫn>` để nhập một file khác. Nhập xong thì khởi động lại backend.

Có từ mới thì thêm `--add`: từ được đưa vào bộ ghi ở cột `Bo_tu`. Từ có ở cả bộ thiếu nhi và bộ người lớn mà nội dung khác nhau (ví dụ *book*: quyển sách / đặt trước) thì dòng của bộ thiếu nhi lưu thành bản riêng (`kids` trong JSON): tài khoản trẻ em thấy bản này, teen và người lớn thấy bản chính. File Excel do lệnh export tạo chỉ chứa bản chính.

## Cài đặt

Cần chạy migration một lần: `cd backend`, rồi `alembic upgrade head` (thêm hai bảng `vocab_user_words` và `vocab_quizzes`, không sửa bảng cũ).

Từ chưa duyệt chỉ hiện khi `.env` có `SHOW_UNREVIEWED_CONTENT=true` (mọi người) hoặc `SHOW_UNREVIEWED_CONTENT_ADULTS=true` (chỉ người lớn).
