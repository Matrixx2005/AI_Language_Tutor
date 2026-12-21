# Kế hoạch pilot: Jev chọn bài học cho Gia sư — CHUẨN BỊ, CHƯA CHẠY

Nhãn: **sau đăng ký**, không thuộc thí nghiệm đóng băng Tuần 7. Ngày viết: 2026-12-21.
Kế hoạch này **bổ sung** `docs/tuan-07/PILOT_PLAN.md` (mẫu đồng ý, SUS, tiêu chí dừng chung, xóa sau 30 ngày) và **không thay thế** nó.
Mọi ngưỡng dưới đây là **đề xuất, chủ dự án duyệt trước khi chạy**. Đã duyệt rồi thì **không đổi giữa chừng**.

## 1. Câu hỏi cần trả lời

> Khi người học hỏi Gia sư, để **Jev chọn bài học** cho Gemini dựa vào thì câu trả lời có **hữu ích hơn** so với cách tìm bài cũ (dense) không? Đổi lại có **chậm hơn, lỗi nhiều hơn hay tốn hơn** đáng kể không?

**Pilot này KHÔNG trả lời:** Jev có giúp người học **giỏi lên** không. Cỡ mẫu và thời gian quá nhỏ cho câu hỏi đó.

Đã có trước pilot (chỉ trên dữ liệu thử):
- Jev chọn đúng bài 71/71 câu hỏi dev, cách cũ 53/71 (`backend/app/retrieval/jev.py`, `experiments/jev_lessons_dev_20261217T152123Z.json`).
- Đây là câu hỏi do dự án soạn, **chưa phải câu hỏi thật của người học**.

## 2. Thiết kế

### 2.1. Chia nhóm theo TỪNG CÂU HỎI, không theo người

- Với 5–10 người, chia theo người sẽ chỉ có 3–5 người mỗi nhóm. Khác biệt giữa các người sẽ lấn át khác biệt giữa Jev và cách cũ.
- Chia theo câu hỏi thì mỗi người dùng cả hai cách, nên tự là đối chứng của chính mình.
- **Cách chia:** nhánh = `sha256(message_id + muối pilot)` chẵn thì `jev`, lẻ thì `dense`.
  - Tất định, không phụ thuộc nội dung câu hỏi.
  - Không ai, kể cả người vận hành, chọn được nhánh cho một câu cụ thể.
- **Mù:** người học không biết câu trả lời đi theo nhánh nào. Giao diện giống hệt nhau và không hiện tên "Jev".
- **Chỉ câu hỏi đủ điều kiện mới vào pilot:**
  - tài khoản người lớn;
  - chế độ tự chọn đang bật (`rag_auto`);
  - bộ chọn chế độ đã quyết định hỏi Jev (`ask_jev`, tức các chế độ Giải thích, So sánh, Kiểm tra câu).
- **Câu không đủ điều kiện** chạy như hiện nay và không tính vào phân tích. Ví dụ: hỏi về một bài làm cụ thể, trẻ em, thiếu niên.

### 2.2. Hai nhánh

| Nhánh | Chọn bài học bằng | Viết câu trả lời |
|---|---|---|
| `jev` | Jev (`jev-1.16.0`, giữ cố định), tối đa 3 bài, ngưỡng 0,3 như hiện tại. Lỗi thì quay về dense (giữ nguyên cơ chế an toàn) | Gemini, prompt giống nhau |
| `dense` | Tìm kiếm cũ (dense, cấu hình hiện tại) | Gemini, prompt giống nhau |

Gemini, prompt, lịch sử hội thoại và mọi cờ khác **giống nhau ở hai nhánh**. Chỉ đổi đúng một thứ: ai chọn bài học.

### 2.3. Người tham gia và thời gian

- 5–10 người lớn (≥ 18 tuổi), theo mục 2 của `PILOT_PLAN.md`.
- Có ký mẫu đồng ý, **thêm một câu**: "Câu hỏi của bạn (đã che thông tin cá nhân) có thể được gửi tới dịch vụ TypeSafe AI để chọn bài học."
- Mỗi người: 1 buổi có hướng dẫn (20 phút) rồi tự dùng 5–7 ngày, theo phụ lục Tuần 13.
- **Gợi ý câu hỏi:** đưa mỗi người một thẻ 10 chủ đề hay hỏi (in/on/at, thì hiện tại đơn…) để đủ câu đủ điều kiện. Người học **tự gõ** câu hỏi, không chép câu mẫu.

## 3. Chỉ số (ĐẶT TRƯỚC)

### 3.1. Chỉ số chính

**Tỉ lệ 👍 trên các câu trả lời được đánh giá**, tính theo từng nhánh.
- Nguồn: bảng `feedback` (`target_type = chat_message`) nối với nhánh của tin nhắn đó.
- Phân tích theo cặp trong từng người: hiệu (tỉ lệ 👍 nhánh `jev` − nhánh `dense`) của mỗi người, rồi lấy trung vị và khoảng bootstrap 95% (lấy mẫu lại theo người).

### 3.2. Chỉ số phụ

| Chỉ số | Nguồn | Hướng tốt |
|---|---|---|
| Đánh giá mù của người chấm: bài học kèm theo có đúng chủ đề câu hỏi không (Đúng / Một phần / Sai) | Phiếu chấm, mẫu ≤ 60 câu, trộn hai nhánh, giấu nhánh | Cao hơn |
| Tỉ lệ câu trả lời có trích bài học | `chat_messages.citations` | — (mô tả) |
| Độ trễ trung vị và p90 | `chat_messages.latency_ms` | Không chậm hơn quá ngưỡng ở mục 5 |
| Tỉ lệ Jev lỗi phải quay về cách cũ | Cột mới `jev_outcome` (mục 4) | Thấp |
| Tỉ lệ Jev "không thấy bài nào" | Cột mới `jev_outcome` | — (mô tả) |
| Số lời gọi Jev và Gemini | `llm_usage` + đếm `jev_outcome` | Trong hạn mức |
| SUS và 3 câu hỏi mở | Phiếu cuối đợt | — (không tách theo nhánh được, vì mỗi người dùng cả hai) |

### 3.3. Cách đọc kết quả (viết trước để không "chọn số đẹp")

- **Nếu ủng hộ Jev:** bật Jev cho người lớn như hiện nay khi đủ cả ba:
  - (a) trung vị hiệu 👍 ≥ 0 và cận dưới khoảng 95% > −0,10;
  - (b) đánh giá mù của nhánh `jev` không tệ hơn;
  - (c) không chạm tiêu chí dừng.
- **Nếu ngược lại:** tắt Jev ở Gia sư, quay về dense, ghi lại lý do.
- **Không đủ dữ liệu** (< 30 câu được đánh giá mỗi nhánh): báo "chưa kết luận được", **không** suy ra Jev tốt hay xấu.
- **Ghi rõ trong báo cáo:** 5–10 người chỉ phát hiện được chênh lệch **lớn**. Kết quả "không khác biệt" **không** có nghĩa là hai cách ngang nhau.

## 4. Code cần làm trước khi chạy (CHƯA LÀM)

| Việc | Chi tiết | Kiểm thử |
|---|---|---|
| Cờ cấu hình `TUTOR_PILOT_JEV` | `off` (mặc định, như hiện nay), `split` (chia 50/50), `jev`, `dense`. Thêm vào `POST_REGISTRATION_OFF` của `scripts/eval_freeze.py` để đánh giá đóng băng luôn tắt cờ | Cờ `off` thì hành vi y hệt hiện tại; `eval_freeze --check` KHỚP |
| Hàm thuần chọn nhánh | `pilot_arm(message_id, salt) -> "jev" \| "dense"`; muối lấy từ biến môi trường, không in ra | Tỉ lệ ~50/50 trên 10 000 id; tất định; không đọc nội dung câu hỏi |
| Hai cột mới ở `chat_messages` (Alembic, có downgrade) | `pilot_arm` (null khi không trong pilot) và `jev_outcome`: `used`, `empty`, `error`, `not_asked` | upgrade → downgrade → upgrade trên DB test |
| Ghi `jev_outcome` | Hiện Jev lỗi chỉ có dòng log `chat jev_fallback` (`services/chat.py:479`); Jev "không thấy bài" bị ghi thành `llm_only`. Cần tách bốn trạng thái | Test với `httpx.MockTransport`: Jev trả bài, trả rỗng, lỗi 500, hết giờ |
| Script báo cáo `scripts/pilot_tutor_report.py` | Chỉ đọc (READ ONLY transaction), băm người dùng, không in nội dung chat | Test với DB test và dữ liệu giả; mặc định đọc DB test |
| Phiếu chấm mù | Xuất ≤ 60 cặp (câu hỏi đã che PII, tên bài học kèm theo) ra Excel, **không có cột nhánh**; khóa nhánh để file riêng | Test file phiếu không chứa chữ "jev" hay "dense" |
| Xóa và xuất dữ liệu | Hai cột mới nằm trong `chat_messages`, nên đã đi theo luồng xóa và xuất tài khoản hiện có | Test xuất dữ liệu có hai trường mới |
| Mutation | Ít nhất 6 lần: chia nhánh theo nội dung câu hỏi; bỏ điều kiện người lớn; cờ `off` mà vẫn chia nhánh; lộ tên nhánh ra giao diện; không ghi `error`; script in `user_id` | Mỗi lần test phải đỏ rồi khôi phục bằng `cmp` |

Ước lượng: 1 commit cho migration, 2–3 commit cho code và test, 1 commit cho script và tài liệu. **0 lời gọi Jev hoặc Gemini thật khi phát triển**, mọi test dùng MockTransport.

## 5. Tiêu chí dừng (đặt trước)

Dừng nhánh `jev` (đặt `TUTOR_PILOT_JEV=dense`) và ghi sự cố khi có **bất kỳ** điều sau:

1. Tỉ lệ `jev_outcome = error` > 20% trong một ngày có ≥ 10 câu đủ điều kiện.
2. Độ trễ trung vị nhánh `jev` chậm hơn nhánh `dense` > 2 giây sau ≥ 30 câu.
3. Gần hết hạn mức key Jev (≥ 80% hạn mức đã biết).
4. Bất kỳ sự cố quyền riêng tư nào, ví dụ phát hiện thông tin cá nhân chưa che trong yêu cầu gửi Jev. Khi đó **dừng cả pilot**, theo mục 7 của `PILOT_PLAN.md`.
5. Người tham gia rút lui thì xóa dữ liệu của họ bằng `POST /account/delete`.

## 6. Quyền riêng tư và chi phí

- **Gửi đi:** chỉ câu hỏi hiện tại đã che PII (như hiện nay), **chỉ người lớn**. Không gửi `user_id`, email, tuổi, lịch sử chat hay nhánh pilot.
- **Log:** không ghi nội dung câu hỏi hay câu trả lời, chỉ ghi nhánh, trạng thái Jev, độ trễ và mã lỗi.
- **Điều khoản TypeSafe:** chủ dự án **tự đọc** điều khoản lưu dữ liệu trước khi mời người (đã nêu ở `PRIVACY_NOTES.md`). Chưa đọc thì **không chạy**.
- **Chi phí ước lượng:** 10 người × khoảng 20 câu đủ điều kiện × 50% vào nhánh `jev` ≈ **100 lời gọi Jev**. Số lời gọi Gemini không đổi so với không làm pilot. Đây là **ước lượng**, chưa đo; cần biết hạn mức thật của key.
- **Xóa dữ liệu:** theo `DATA_RETENTION_DAYS` (30 ngày) bằng `scripts/purge_pilot_data.py`. Phiếu chấm mù và khóa nhánh lưu ở `data/private/`, xóa cùng thời hạn.

## 7. Các bước chạy

1. Chủ dự án duyệt kế hoạch này: ngưỡng mục 3.3 và mục 5, câu thêm vào mẫu đồng ý.
2. Làm code ở mục 4, chạy đủ test và mutation, rồi commit. Chưa bật cờ.
3. Chạy thử nội bộ với `TUTOR_PILOT_JEV=split` trên tài khoản của chủ dự án, khoảng 10 câu (**lời gọi thật, cần đồng ý riêng**). Kiểm DB có `pilot_arm` và `jev_outcome` đúng, log không có nội dung.
4. Mời người tham gia, chạy 5–7 ngày, theo dõi tiêu chí dừng mỗi ngày bằng script báo cáo.
5. Tắt cờ (`off`), chấm phiếu mù, chạy báo cáo, viết `docs/tuan-16/PILOT_GIA_SU_KET_QUA.md` theo đúng cách đọc ở mục 3.3.
6. Sau 30 ngày: xóa dữ liệu pilot.

## 8. Việc chủ dự án cần quyết định trước

- [ ] Số người tham gia (đề xuất 5–10) và ai mời.
- [ ] Hạn mức thật của key Jev, để kiểm ước lượng khoảng 100 lời gọi.
- [ ] Đã đọc điều khoản lưu dữ liệu của TypeSafe.
- [ ] Duyệt ngưỡng ở mục 3.3 và 5, hoặc sửa trước khi chạy.
- [ ] Ai chấm phiếu mù (không nên là người biết khóa nhánh).
- [ ] Đồng ý cho tôi làm phần code ở mục 4 (0 lời gọi thật).
