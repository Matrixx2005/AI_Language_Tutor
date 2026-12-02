# Kế hoạch pilot (Tuần 7B) — CHUẨN BỊ, CHƯA CHẠY

> **Chưa được chạy pilot.** Trước khi mời bất kỳ ai, phải qua cổng trong `docs/PRIVACY_NOTES.md`:
> - chuyển sang gói LLM trả phí hoặc gói có cam kết không dùng dữ liệu;
> - đối tượng là **người lớn (≥ 18 tuổi)**, không có trẻ em.
>
> Quyết định thuộc về chủ dự án.

## 1. Mục tiêu

1. Kiểm tra vòng học **học → làm bài → xem lỗi → ôn → xem tiến bộ** có dùng được và dễ hiểu không với người học A1–B1 thật.
2. Đo khả năng dùng bằng **SUS** (thang 0–100).
3. Thu phản hồi 👍/👎 cho câu trả lời gia sư và bài tập để so sánh các chế độ RAG. Đây chỉ là tín hiệu thăm dò, không phải thí nghiệm có đối chứng.
4. Phát hiện lỗi giao diện ở thiết bị thật (điện thoại 360px, bàn phím, trình đọc màn hình).

**Không phải mục tiêu:** chứng minh người dùng học tốt hơn. Cần nghiên cứu dài hơn, có nhóm đối chứng.

## 2. Người tham gia

- **5–10 người lớn** (≥ 18 tuổi), tự đánh giá trình độ tiếng Anh A1–B1, tự nguyện, có thể dừng bất cứ lúc nào.
- Mỗi người một tài khoản riêng do người tham gia tự tạo. Không dùng email thật nếu họ không muốn (có thể dùng email phụ).
- Không trả thù lao bằng tiền (nếu có quà nhỏ thì ghi rõ trong mẫu đồng ý).

## 3. Phiên 20 phút (có người hướng dẫn, chỉ quan sát, không gợi ý)

| Phút | Nhiệm vụ | Ghi nhận |
|---|---|---|
| 0–2 | Đọc và ký mẫu đồng ý; tạo tài khoản | — |
| 2–7 | Làm bài kiểm tra đầu vào (có thể làm 10 câu đầu rồi nộp) và áp dụng trình độ | Có hiểu kết quả không |
| 7–12 | Vào **Học**: làm ít nhất 5 bài, trong đó có 1 bài dịch; đọc "Vì sao có bài này?" | Có hiểu lý do đề xuất không, có thấy đáp án sau khi chấm không |
| 12–15 | Bấm **Hỏi gia sư về bài này** với một bài làm sai; hỏi thêm 1 câu ngữ pháp | Câu trả lời có dễ hiểu không, có bấm 👍/👎 không |
| 15–17 | Mở **Tiến bộ** và **Lỗi của tôi**; đổi mục tiêu ngày | Tìm được thông tin không |
| 17–20 | Điền SUS và 3 câu hỏi mở | — |

Người hướng dẫn chỉ ghi: hoàn thành hay không, thời gian từng nhiệm vụ, chỗ bị kẹt. **Không ghi âm, không quay màn hình.**

## 4. Khảo sát SUS (tiếng Việt, 10 câu, thang 1–5: Hoàn toàn không đồng ý → Hoàn toàn đồng ý)

1. Tôi nghĩ tôi muốn dùng ứng dụng này thường xuyên.
2. Tôi thấy ứng dụng phức tạp một cách không cần thiết.
3. Tôi thấy ứng dụng dễ dùng.
4. Tôi nghĩ tôi cần người hỗ trợ kỹ thuật mới dùng được ứng dụng này.
5. Tôi thấy các chức năng của ứng dụng được kết hợp tốt với nhau.
6. Tôi thấy ứng dụng có quá nhiều điểm không nhất quán.
7. Tôi nghĩ phần lớn mọi người sẽ học cách dùng ứng dụng này rất nhanh.
8. Tôi thấy ứng dụng rất rườm rà, khó dùng.
9. Tôi cảm thấy rất tự tin khi dùng ứng dụng.
10. Tôi phải học nhiều thứ trước khi dùng được ứng dụng này.

Cách tính điểm (0–100):
- Câu lẻ: điểm − 1.
- Câu chẵn: 5 − điểm.
- Cộng lại rồi nhân 2,5.

Báo cáo trung bình và trung vị. Với n ≤ 10, **không** so với ngưỡng 68 như một kết luận chắc chắn.

**3 câu hỏi mở:**
1. Điều gì giúp bạn học nhiều nhất hôm nay?
2. Chỗ nào làm bạn bối rối hoặc khó chịu?
3. Bạn có tin các giải thích của gia sư AI không? Vì sao?

## 5. Mẫu đồng ý tham gia (tóm tắt — đọc to và đưa bản giấy)

> Bạn được mời dùng thử ứng dụng học tiếng Anh "AI Language Tutor", một đồ án tốt nghiệp, trong khoảng 20 phút.
> - Việc tham gia là **tự nguyện**. Bạn có thể dừng bất cứ lúc nào mà không cần giải thích.
> - Ứng dụng dùng trí tuệ nhân tạo (Google Gemini) để trả lời câu hỏi và chấm một số bài. Câu hỏi và câu trả lời bài tập của bạn **sẽ được gửi tới máy chủ của Google** để xử lý. **Đừng nhập thông tin cá nhân** (họ tên đầy đủ, số điện thoại, địa chỉ, số giấy tờ) vào ô chat.
> - Câu trả lời của AI **có thể sai**. Đây không phải lời khuyên chính thức.
> - Chúng tôi lưu: bài làm, câu hỏi chat, phản hồi 👍/👎, câu trả lời khảo sát. Kết quả chỉ được báo cáo **dạng tổng hợp, ẩn danh** trong luận văn.
> - Dữ liệu được **xóa trong vòng 30 ngày** sau khi kết thúc pilot. Bạn có thể yêu cầu xóa sớm hơn qua người hướng dẫn.
> - Tôi xác nhận tôi **từ 18 tuổi trở lên** và đồng ý tham gia. Chữ ký: ……… Ngày: ………

## 6. Dữ liệu thu thập và thời hạn xóa

| Dữ liệu | Mục đích | Xóa |
|---|---|---|
| Tài khoản, bài làm, chat, phản hồi (DB) | Phân tích tổng hợp | ≤ 30 ngày sau pilot: xóa tài khoản pilot và mọi dữ liệu liên quan (script xóa phải được viết và thử trước) |
| Phiếu SUS và câu hỏi mở (giấy hoặc biểu mẫu không đăng nhập) | Đo khả năng dùng | Nhập số liệu ẩn danh (P01…P10) rồi hủy bản gốc sau ≤ 30 ngày |
| Ghi chép quan sát | Tìm lỗi giao diện | Chỉ ghi mã người tham gia, không ghi tên |
| Mẫu đồng ý có chữ ký | Bằng chứng đồng ý | Giữ riêng, tách khỏi dữ liệu; hủy khi luận văn được chấm xong |

## 7. Tiêu chí dừng

Dừng phiên ngay nếu xảy ra một trong các trường hợp:
- người tham gia muốn dừng;
- AI sinh nội dung không phù hợp;
- lộ dữ liệu của người khác;
- hệ thống lỗi liên tục.

Ghi sự cố vào `docs/KNOWN_RISKS.md`.
