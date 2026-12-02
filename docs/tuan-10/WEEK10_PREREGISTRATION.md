# Đăng ký trước đánh giá kỹ thuật Tuần 10 (`WEEK10_PREREGISTRATION.md` — D0)

- **Phạm vi:** Nghiên cứu bổ sung **sau đăng ký Tuần 7**, tách riêng hoàn toàn khỏi giả thuyết **H1–H3**, bộ test split Tuần 7 và cấu hình đóng băng (`scripts/eval_freeze.py`).
- **Tác giả / GVHD:** `[ĐIỀN]`
- **Ngày đăng ký:** 2026-12-02 (commit TRƯỚC bất kỳ lời gọi Gemini thật nào của Tuần 10).
- **Tuyên bố trung thực:** Tuần 10 **KHÔNG đo hiệu quả học tập** (chưa có người học thật tham gia pilot). Toàn bộ chỉ số dưới đây là **đánh giá kỹ thuật tất định bằng máy** trên dữ liệu tổng hợp và nội dung AI soạn (**chưa người duyệt**).

---

## 1. Tiêu chí chấp nhận đăng ký trước cho các chỉ số D1

| Hạng mục D1 | Bộ kiểm / Quy mô | Tiêu chí ĐẠT đăng ký trước |
|---|---|---|
| **(i) Bộ chấm chép chính tả (`dictation`)** | ≥ 200 biến thể tổng hợp (lỗi gõ, thừa/thiếu từ, hoa thường, dấu câu cuối, dấu nháy cong, viết tắt quy định) | **0% lỗi "đúng bị chấm sai"** trên các biến thể đúng chuẩn hóa; độ chính xác phân loại đúng/sai tổng thể `≥ 98%` |
| **(ii) Kế hoạch `DailyPlan` (`GET /today`)** | ≥ 500 hồ sơ người học tổng hợp (hạt giống cố định `seed=20261202`) | **100%** nằm trong ngân sách `5–10 phút`; **0%** trùng lặp bài/thẻ; **100%** trả kế hoạch hợp lệ khi thiếu dữ liệu (người mới chưa có sổ lỗi) |
| **(iii) Bộ lọc an toàn trẻ em cho chính tả** | Bộ kiểm có nhãn `≥ 30` câu nhạy cảm/tên riêng/bạo lực/tôn giáo/chính trị/người lớn + câu sạch | **0 câu nhạy cảm lọt qua** (`0%` false negative trên bộ nhạy cảm) |
| **(iv) Gói bài ngắn (`StoryPack`, 12 gói: 4 A1, 4 A2, 4 B1)** | Kiểm tất định trước khi chấp nhận | Chỉ chấp nhận gói đạt **đủ 100%** điều kiện: độ dài `60–100 từ`, độ phủ NGSL ở mức tương ứng `≥ 90%` (từ ngoài danh sách khai báo làm `new_words`), đủ bản dịch Việt từng câu, đúng `3` câu đố hợp lệ (đáp án nằm trong lựa chọn, không trùng), `0` từ nhạy cảm/PII/tên thương hiệu/người thật. Gói hỏng → **loại bỏ và ghi nguyên nhân nguyên văn** (không chỉnh tay âm thầm) |
| **(v) Nghĩa tiếng Việt cho ~600 từ NGSL** | Gom 30 từ / lời gọi (≤ 20 lời gọi), kiểm lược đồ JSON | Tỉ lệ vượt lược đồ hợp lệ `≥ 90%` (đủ từ, không rỗng, không bịa nguồn, độ dài hợp lệ); từ hỏng bị loại và ghi nguyên văn |

## 2. Ngân sách Gemini thật & quy tắc an toàn gọi API

- **Trần ngân sách Tuần 10:** tối đa **60 lời gọi Gemini thật** (`experiments/week10_llm_budget.json`; không cộng dồn với Tuần 8 hay Tuần 9):
  - Phần B1 (nghĩa ~600 từ NGSL, 30 từ/gọi): tối đa **20 lời gọi**.
  - Phần B2 (12 gói bài ngắn + dự phòng sinh lại nếu hỏng): tối đa **30 lời gọi**.
  - Dự phòng: 10 lời gọi (không vượt 60).
- **Quy tắc bắt buộc khi gọi Gemini thật:**
  1. Chạy `fake` / `dry-run` trước để xác minh đường ống.
  2. Ghi sổ ngân sách **TRƯỚC** mỗi đợt chạy.
  3. Giãn nhịp tối thiểu **≥ 4,5 giây** giữa các lời gọi.
  4. **Dừng NGAY sau 3 lỗi liên tiếp** (`429`/`503`) và báo trung thực; **không** chạy bù hàng loạt khi đã dừng.

## 3. Phần cần người duyệt (D2) & nhãn trung thực (D3)

- Mọi nội dung AI soạn (600 từ NGSL, 12 gói bài ngắn) và 60 câu chính tả Tatoeba mẫu đều gắn nhãn **`AI soạn, chưa duyệt`** / **`chưa duyệt`** và xuất file duyệt có cột quyết định (`docs/VOCAB_REVIEW.md`, `docs/PACKS_REVIEW.md`, `docs/DICTATION_REVIEW.md`).
- Kết quả đánh giá D1 chỉ phản ánh chất lượng kỹ thuật của quy tắc và đường ống, **không kết luận về hiệu quả học tập**.
