# Ghi chú đối chiếu CEFR ↔ IELTS, Kế hoạch neo ngưỡng (Cut Score) & Kết quả mô phỏng Placement thích ứng

> **Sau đăng ký – nghiên cứu sản phẩm, KHÔNG thuộc thí nghiệm đóng băng của luận văn.**
> Module `backend/app/learning/adaptive_placement.py` đứng sau cờ `ADAPTIVE_PLACEMENT=false` (đường eval luôn ép `false`),
> **KHÔNG** thay thế bài placement 30 câu hiện tại và **KHÔNG** mở endpoint hay giao diện người dùng trong lượt này.

---

## 1. Bảng tham chiếu CEFR ↔ IELTS (chỉ để tham khảo nội bộ)

> **Cảnh báo bắt buộc:** Bảng dưới đây chỉ là **tương đương gần đúng** giữa hai hệ quy chiếu độc lập, **TUYỆT ĐỐI KHÔNG dùng làm điểm số hay chứng chỉ hiển thị cho người học, đặc biệt là trẻ em** (IELTS được thiết kế cho người trưởng thành/học thuật, không dành cho trẻ nhỏ).

| Bậc CEFR | Mô tả chung | Khoảng điểm IELTS tham chiếu (gần đúng) | Ghi chú ranh giới |
|---|---|---|---|
| **A1** | Sơ cấp (*Beginner*) | Thấp hơn thang công bố chuẩn của IELTS Academic/GT (IDP tham chiếu sơ bộ ~ 2.0–2.5) | Bài thi IELTS 4 kỹ năng không thiết kế để phân loại chi tiết ở mức A1 |
| **A2** | Sơ trung cấp (*Elementary*) | **≈ 3.0 – 3.5** | Mức giao tiếp cơ bản hằng ngày |
| **B1** | Trung cấp (*Intermediate*) | **≈ 4.0 – 5.0** | **Band 5.0 là vùng giáp ranh B1/B2** (xem lưu ý dưới) |
| **B2** | Trung cao cấp (*Upper-Intermediate*) | **≈ 5.5 – 6.5** | Band 6.5 nằm sát ranh giới trên B2/C1 |
| **C1** | Cao cấp (*Advanced*) | ≈ 7.0 – 8.0 | Ngoài phạm vi A1–B1 hiện tại của dự án |
| **C2** | Thành thạo (*Proficient*) | ≈ 8.5 – 9.0 | Ngoài phạm vi A1–B1 hiện tại của dự án |

### Lưu ý quan trọng về vùng giáp ranh Band 5.0 (B1 / B2)
- Theo tài liệu đối chiếu chính thức của **IELTS.org** và **IDP IELTS**, thang 9 band của IELTS ra đời trước khung CEFR nên không ánh xạ 1-đối-1 tách bạch hoàn toàn.
- Cụ thể, **IELTS ghi rõ Band 5.0 nằm ở vùng giáp ranh (*borderline*) giữa B1 và B2**: người đạt 5.0 (*Modest User*) thường thuộc nửa trên của B1 nhưng chưa đạt độ vững chắc độc lập của B2 (do đó các trường đại học yêu cầu B2 thường đặt ngưỡng tối thiểu 5.5 hoặc 6.0 thay vì 5.0).
- Tương tự trong bài kiểm tra đầu vào nội bộ A1–B1 của ứng dụng: người học có ước lượng năng lực nằm sát ngưỡng cắt (`|θ − ngưỡng| ≤ 0,20`) được gắn nhãn cảnh báo nội bộ `"giáp ranh A1/A2"` hoặc `"giáp ranh A2/B1"` kèm độ chắc `"thấp"`, thay vì khẳng định tuyệt đối.

**Nguồn tra cứu & ngày tra:**
- IELTS Official (*IELTS and the CEFR*): https://ielts.org/organisations/ielts-for-organisations/compare-ielts/ielts-and-the-cefr — ngày tra: **2026-12-05**.
- IDP IELTS (*How IELTS maps to the CEFR*): https://ielts.idp.com/about/ielts-and-cefr — ngày tra: **2026-12-05**.

---

## 2. Kế hoạch neo điểm chuẩn (Cut Score Anchoring) trong tương lai — **CHƯA LÀM**

Hiện tại cả ngưỡng phần trăm của bài placement cố định (`A2 ≥ 40%`, `B1 ≥ 70%` trong `languages/en.yaml`, `status: provisional`) lẫn độ khó câu hỏi trong mô hình Rasch 1PL (`A1 = -1.0, A2 = 0.0, B1 = +1.0`) đều là **cấu hình khởi đầu chưa hiệu chuẩn trên người học thật**.

Kế hoạch chuẩn hóa khi được phép chạy pilot với người thật (**CHƯA THỰC HIỆN, chỉ ghi kế hoạch**):
1. **Cỡ mẫu neo:** mời **20–30 người học tình nguyện** (người lớn, đã ký đồng thuận, chỉ làm sau khi hoàn tất cổng bảo mật/gói API trả phí ở `PRIVACY_NOTES.md`) trải đều từ sơ cấp đến trung cấp.
2. **Cách 1 — Neo theo đề thi mẫu chuẩn (*external anchor test*):** mỗi người làm bài `placement_v1` (30 câu) song song với một bài kiểm tra xếp lớp chuẩn hóa công khai của Cambridge / British Council có nhãn A1/A2/B1; chọn cặp ngưỡng cắt cực đại hóa hệ số đồng thuận $\kappa$ (Cohen's kappa có trọng số bậc) và kiểm tra sai số phân loại lệch quá 1 bậc = 0.
3. **Cách 2 — Giáo viên gán nhãn độc lập (*bookmark / Angoff + teacher labeling*):** nhờ ≥ 2 giáo viên tiếng Anh độc lập chấm mẫu viết/nói ngắn và gán nhãn A1/A2/B1 cho cùng 20–30 người học; tính độ đồng thuận liên giám khảo (Cohen's $\kappa \ge 0.70$ mới dùng làm nhãn chuẩn) rồi hiệu chuẩn lại độ khó từng câu $b_i$ và điểm cắt $\tau_{\text{A1/A2}}, \tau_{\text{A2/B1}}$.

---

## 3. Kết quả mô phỏng Placement thích ứng (D2) và Quyết định

> **Nhãn trung thực:** Toàn bộ con số dưới đây là **MÔ PHỎNG TRÊN NGƯỜI HỌC GIẢ LẬP (`seed=20261205`, `N=2400`)**, **KHÔNG PHẢI dữ liệu người thật**. Độ khó câu hỏi chỉ gán thô theo nhãn mức (`A1=-1, A2=0, B1=+1`), chưa hiệu chuẩn bằng dữ liệu thật.

### Thiết lập mô phỏng (`scripts/sim_adaptive_placement.py`)
- Ngân hàng câu hỏi: đúng 30 câu từ `data/evaluation/placement_v1.json` (10 A1, 10 A2, 10 B1; mỗi mức 5 câu ngữ pháp + 5 câu từ vựng; kiểm tra tự động xác nhận cả 30 câu đều có đúng 4 lựa chọn).
- Nhiễu hành vi làm bài: đoán mò trắc nghiệm 4 lựa chọn **`25%`**, lỡ tay bấm nhầm dù biết **`10%`**.
- Cỡ mẫu giả lập: **`2400` người học giả lập** (`680` A1 rõ, `680` A2 rõ, `680` B1 rõ, `180` ca giáp ranh A1/A2, `180` ca giáp ranh A2/B1).
- Đối chiếu ghép cặp (*paired*) trên cùng véc-tơ câu trả lời của từng người học giữa:
  1. **Placement cố định 30 câu hiện tại** (`score_placement`, ngưỡng `0% / 40% / 70%`).
  2. **Placement thích ứng Rasch 1PL** (`run_adaptive_placement`, khởi đầu ở A2 $\theta_0 = 0$, dừng khi $\text{SE} < 0.46$ hoặc tối đa 12 câu, cân bằng ngữ pháp/từ vựng).

### Output chạy thật trên máy này
Lệnh: `.\.venv\Scripts\python.exe scripts/sim_adaptive_placement.py --n 2400 --seed 20261205`

```text
============================================================================
SỐ LIỆU MÔ PHỎNG TRÊN NGƯỜI HỌC GIẢ LẬP — KHÔNG PHẢI DỮ LIỆU NGƯỜI THẬT. Độ khó câu hỏi chỉ lấy theo nhãn mức (A1=-1, A2=0, B1=+1), chưa hiệu chuẩn bằng dữ liệu thật.
============================================================================
Seed=20261205 · N=2400 người học giả lập (gồm 360 ca giáp ranh)
Ngân hàng đề: 30 câu {'A1': 10, 'A2': 10, 'B1': 10} · số lựa chọn thật mỗi câu=[4] -> đoán mò=25%, lỡ tay=10%
----------------------------------------------------------------------------
1) Placement cố định 30 câu : acc = 77.04% (1849/2400, Wilson 95%=[0.7532, 0.7868]) | số câu TB = 30.00 | giáp ranh = 55.83%
  Ma trận nhầm lẫn — Cố định 30 câu (hàng = mức thật, cột = mức dự đoán):
         A1     A2     B1
    A1:   479    284      1
    A2:    27    658    181
    B1:     0     58    712
2) Placement thích ứng (<=12): acc = 68.71% (1649/2400, Wilson 95%=[0.6682, 0.7053]) | số câu TB = 8.74 (29.1% đề gốc) | giáp ranh = 47.22% (gắn nhãn giáp ranh 33.1%)
  Ma trận nhầm lẫn — Thích ứng <= 12 câu (hàng = mức thật, cột = mức dự đoán):
         A1     A2     B1
    A1:   535    193     36
    A2:   148    445    273
    B1:    10     91    669
----------------------------------------------------------------------------
Quy tắc quyết định: acc_adaptive >= acc_fixed AND avg_questions <= 60% * 30 (18.0 câu)
KẾT LUẬN: CHƯA ĐÁNG LÀM ENDPOINT THẬT
Lý do    : độ chính xác thích ứng (68.71%) thấp hơn đề cố định 30 câu (77.04%) do phương sai nhiễu đoán mò 25% + lỡ tay 10% trên tối đa 12 câu lớn hơn trên 30 câu
```

### Phân tích & Quyết định thiết kế
- **Quy tắc quyết định đặt trước:** chỉ đề xuất xây dựng endpoint/giao diện placement thích ứng nếu đạt độ chính xác **không thấp hơn** bài cố định 30 câu với **$\le 60\%$ số câu** ($\le 18$ câu).
- **Kết quả đối chiếu:** dù số câu trung bình giảm mạnh xuống **`8.74` câu (`29.1%` đề gốc, thỏa $\le 60\%$)**, độ chính xác phân loại của thuật toán thích ứng tối đa 12 câu chỉ đạt **`68.71%`** (`Wilson 95% = [66.82%, 70.53%]`), **thấp hơn `8.33` điểm phần trăm** so với bài cố định 30 câu (**`77.04%`**, `Wilson 95% = [75.32%, 78.68%]`); ở vùng giáp ranh cũng thấp hơn (`47.22%` so với `55.83%`).
- **Nguyên nhân gốc mặt đo lường (IRT):**
  1. Ngân hàng hiện chỉ có 30 câu với độ khó gán thô thành 3 cụm rời rạc (`-1, 0, +1`), chưa có các câu độ khó trung gian đã hiệu chuẩn (ví dụ `-0.6, -0.3, +0.3, +0.6`) quanh hai điểm cắt để tối ưu thông tin Fisher.
  2. Với câu trắc nghiệm 4 lựa chọn có sàn đoán mò 25% và lỡ tay 10%, lượng thông tin trên mỗi câu thấp; cắt xuống 8–12 câu làm phương sai ước lượng lớn hơn rõ rệt so với lấy trung bình đủ 30 câu (30 câu vốn chỉ mất ~5–7 phút làm bài).
- **Quyết định cuối cùng:** **CHƯA ĐÁNG LÀM endpoint hay giao diện placement thích ứng lúc này.** Giữ nguyên bài placement cố định 30 câu hiện tại; chỉ xem xét lại thuật toán thích ứng sau khi ngân hàng câu hỏi mở rộng lên $\ge 60$–$90$ câu và đã hiệu chuẩn độ khó $b_i$ trên dữ liệu pilot thật.
