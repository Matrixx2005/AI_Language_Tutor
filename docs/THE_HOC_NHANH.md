# Ví dụ cho thẻ học nhanh

Thẻ học nhanh (2–3 phút, mở từ Gia sư, trang làm bài và bộ luyện) có tên bài, lời giải thích, ví dụ Anh–Việt và mẹo nhớ. Dữ liệu 33 bài ngữ pháp không có ví dụ tách riêng, nên ví dụ được soạn thêm trong `data/extended/lesson_card_examples_v1.json`: 3 câu mỗi bài, 99 câu, do AI (Claude) soạn ngày 18/12/2026, **đã duyệt cả 99 câu** (18/12/2026; sửa bản dịch 2 câu). Bản đã duyệt: `docs/the-hoc-nhanh/VI_DU_THE_HOC_NHANH_DA_DUYET.xlsx`.

- Chỉ câu **ĐẠT** mới hiện trên thẻ (tối đa 3 câu). Câu chưa duyệt chỉ hiện khi `.env` có `SHOW_UNREVIEWED_CONTENT=true`; câu **LOẠI** không bao giờ hiện.
- Bài chưa có câu nào ĐẠT: thẻ không có ví dụ, nút "Thêm ví dụ"/"Cho mình xem ví dụ dễ hiểu" trong Gia sư chuyển sang hỏi gia sư (có gọi AI, tính vào giới hạn chat).
- Giao diện tiếng Anh chỉ hiện câu tiếng Anh, không kèm bản dịch.

## Duyệt bằng Excel

```powershell
python scripts/lesson_examples_xlsx.py export   # tạo docs/the-hoc-nhanh/VI_DU_THE_HOC_NHANH.xlsx
python scripts/lesson_examples_xlsx.py import   # nhập lại sau khi duyệt
```

Cột `KET_QUA`: `ĐẠT` là dùng, `LOẠI` là bỏ, để trống là chưa duyệt. Có thể sửa thẳng câu tiếng Anh và bản dịch rồi chọn ĐẠT. Không sửa các cột `Cap_do`, `Bai`, `Ma_bai`, `STT`. Lệnh import kiểm tra: đủ câu và bản dịch, câu tiếng Anh kết thúc bằng `. ? !` và không lẫn chữ tiếng Việt, không có từ không hợp với trẻ em; có lỗi thì không ghi gì. Thêm `--file <đường dẫn>` để nhập một file khác. Nhập xong thì khởi động lại backend.
