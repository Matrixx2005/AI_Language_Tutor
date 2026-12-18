# TỔNG HỢP KIỂM DUYỆT BỘ DỮ LIỆU BÀI TẬP TIẾNG ANH A1–B1

- **File nguồn:** `docs/tuan-11/BAI_TAP_CHUA_DUYET.xlsx` (giữ nguyên, không ghi đè)
- **File đầu ra 1:** `docs/tuan-11/BAI_TAP_DA_DUYET.xlsx`
- **File đầu ra 2:** `docs/tuan-11/BAO_CAO_KIEM_DUYET.xlsx`

## 1. Tổng số bài đã kiểm tra
- **Tổng cộng:** `250` bài tập (100% số dòng trong sheet `Bài tập`, không bỏ sót bài nào).

## 2. Số bài giữ nguyên (`GIU`)
- **`37`** bài chính xác hoàn toàn (đề, đáp án, giải thích sạch và chuẩn CEFR).

## 3. Số bài đã sửa (`SUA`)
- **`201`** bài đã được chỉnh sửa (gồm cả các bài sửa nội dung ngữ pháp/ngữ nghĩa/ngữ cảnh và các bài làm sạch mã kỹ thuật `(Bài: gram-...)` / chuẩn hóa dấu câu).
- Trong đó: **`58`** bài có chỉnh sửa chuyên môn/ngữ cảnh/đáp án/chuỗi rác `.id_171000...` hoặc xác minh `wrong_index`.

## 4. Số bài đề xuất loại bỏ (`LOAI_BO`)
- **`12`** bài (`STT 35, 39, 40, 103, 107, 108, 110, 115, 116, 117, 176, 177`) — toàn bộ là bài `Mẫu tự động` sinh từ cụm từ rời (`two children`, `two childs`, `easier`, `more easier`, `many information`, `much information or a lot of information`, `the tallest`, `the most tallest`), không phải câu hoàn chỉnh. Đã gán `quyet_dinh = Bỏ` trong `BAI_TAP_DA_DUYET.xlsx`.

## 5. Phân bố theo cấp độ CEFR (A1, A2, B1)
- **A1:** `92` bài
- **A2:** `85` bài
- **B1:** `73` bài

## 6. Số lỗi theo từng nhóm
- Mã ID kỹ thuật '(Bài: gram-...)' trong giải thích: **127** bài
- Lỗi dấu câu / chính tả / định dạng: **21** bài
- Cải thiện giải thích / đơn vị / ngữ cảnh: **18** bài
- Cụm từ rời / không phải câu hoàn chỉnh (LOAI_BO): **12** bài
- Cảnh báo kỹ thuật wrong_index (đã xác minh & tách máy chủ): **11** bài
- Đề mơ hồ / thiếu đáp án chấp nhận: **10** bài
- Phương án nhiễu dạng cụm từ rời (đã thay bằng câu hoàn chỉnh): **7** bài
- Lỗi ngữ pháp / ngữ nghĩa / đáp án sai: **4** bài
- Chuỗi kỹ thuật rác (.id_171000...) trong giải thích: **3** bài

## 7. Các lỗi nghiêm trọng / ưu tiên cao đã được xử lý
1. **STT 211 (`have been` vs `have gone`):** Loại bỏ đáp án sai `have gone` trong câu *"I ___ to Hanoi twice this year."* (chỉ giữ `have been`, giải thích rõ sự khác biệt giữa trải nghiệm đã đi–về và hiện vẫn đang ở đó).
2. **STT 206 (`Past Simple` vs `Past Perfect`):** Câu gốc *"When I arrived home, my brother ate all the pizza."* thực chất đúng ngữ pháp theo nghĩa nối tiếp; đã sửa thành *"By the time I arrived home, my brother already ate all the pizza."* → `had already eaten` để lỗi thì rõ ràng 100%.
3. **STT 210 (`Past Perfect` với `before`):** Cập nhật đáp án & giải thích chấp nhận cả `had eaten` lẫn `ate` trong tiếng Anh tự nhiên khi đã có liên từ `before` làm rõ thứ tự thời gian.
4. **STT 43 (`her`):** Sửa ngữ cảnh thành *"Anna has a new book. This is ___ book."* để khóa chặt chủ sở hữu, loại bỏ sự mơ hồ.
5. **STT 170 (so sánh nhất mở):** Thêm gợi ý `(hot)` vào đề *"Today is ___ day of the week. (hot)"* → đáp án duy nhất `the hottest`.
6. **STT 232 (`heavy enough` phi lý):** Đổi thành *"This suitcase is light ___ for me to carry."* (`enough`) để đúng logic ngữ nghĩa.
7. **STT 246 (điểm sôi của nước):** Bổ sung đơn vị `Celsius` (*"100 degrees Celsius"*) và nêu rõ điều kiện áp suất thường.
8. **STT 50, 51, 58 (`in` vs `on` với `table`):** Bổ sung ngữ cảnh rõ *(trên mặt bàn)*, tránh khẳng định tuyệt đối `in the table` luôn sai trong mọi ngữ cảnh.
9. **STT 222, 223, 226:** Xóa sạch chuỗi kỹ thuật rác `.id_1710004cz`, `.id_1710003mc`, `.id_1710002tr` và bổ sung từ `very` bị thiếu ở STT 226.
10. **STT 11, 66, 86, 121, 144, 153, 163 (`Nghe rồi chọn`):** Thay toàn bộ phương án nhiễu dạng cụm từ rời (`two children`, `easier`, `the tallest`, `much information...`) bằng câu hoàn chỉnh cùng cấp độ; loại bỏ 12 bài `Mẫu tự động` cụm từ rời (`LOAI_BO`).
11. **11 bài có cảnh báo `wrong_index` (STT 27, 51, 65, 74, 85, 95, 120, 143, 152, 162, 198):** Đã kiểm tra thủ công từng bài, xác nhận chỉ số từ sai khớp chính xác 11/11; sửa lỗi dấu câu kép `?.` ở STT 143 (cùng STT 144, 147, 148, 149).
12. **Làm sạch toàn bộ mã kỹ thuật `(Bài: gram-...)`** khỏi phần Giải thích hiển thị cho người học trên toàn bộ 162 bài Gemini.

## 8. Những vấn đề còn chưa thể xác minh tự động
- Các bài **Dịch Việt→Anh** (33 bài) chấm bằng AI cần được kiểm thử thực tế với bộ chấm LLM để xác nhận độ khoan dung với các biến thể đúng ngoài câu mẫu.
- Các bài **Nghe rồi chọn** (14 bài còn lại sau khi loại 3 bài cụm từ) cần kiểm tra thực tế trên trình duyệt với Web Speech TTS để bảo đảm ngữ điệu tự nhiên.
- Bộ dữ liệu đã được rà soát kỹ bởi chuyên gia AI theo chuẩn CEFR A1–B1, nhưng **chưa có xác nhận ký duyệt của giáo viên tiếng Anh bản ngữ/con người**.

## 9. Đánh giá chất lượng bộ dữ liệu sau khi sửa
- Còn **`238` / `250`** bài đạt chuẩn sử dụng (`Giữ`), tỷ lệ đạt **95.2%**.
- 0 lỗi đáp án sai ngữ pháp đã biết, 0 chuỗi kỹ thuật rác trong giải thích, 0 câu hỏi điền từ mơ hồ vô hạn, 0 phương án nghe dạng cụm từ rời trong các bài được giữ.

## 10. Việc cần làm tiếp theo trước khi tích hợp vào website
1. Chủ dự án mở nhanh `BAI_TAP_DA_DUYET.xlsx` (sheet `Hướng dẫn & Tổng hợp` đã tự cập nhật số liệu theo cột `quyet_dinh`) và `BAO_CAO_KIEM_DUYET.xlsx` (lọc `quyet_dinh = SUA` và `LOAI_BO`) để xác nhận lần cuối.
2. Lưu ý: file `BAI_TAP_DA_DUYET.xlsx` chứa nội dung đã chỉnh sửa văn bản câu hỏi/đáp án/giải thích — muốn đồng bộ phần *đã sửa chữ* vào bảng `exercises` của PostgreSQL cần chạy script cập nhật nội dung (hoặc `build_kids_exercises.py --rebuild` cho nhóm `template_v1`) song song với `review_exercises_csv.py import --dry-run`.
3. Đặt `SHOW_UNREVIEWED_EXERCISES=false` sau khi hoàn tất import trạng thái duyệt vào DB.