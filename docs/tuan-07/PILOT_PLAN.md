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

---

## Phụ lục Tuần 13 (2026-12-05): dùng thử các tính năng sau đăng ký — CHUẨN BỊ, CHƯA CHẠY

> Phụ lục này **bổ sung** cho các mục 1–7 ở trên, không thay thế. Cổng quyền riêng tư, mẫu đồng ý, SUS, tiêu chí dừng và thời hạn xóa 30 ngày giữ nguyên. Đợt dùng thử **chưa chạy**: cần chủ dự án quyết định và tự mời người tham gia.

### A. Bốn câu hỏi cần trả lời

1. Giáo viên ảo phải **sinh lại** hoặc dùng **câu hỏi soạn sẵn** bao nhiêu lần (tỉ lệ thật với Gemini)?
2. Ngưỡng của **báo cáo điểm cần luyện** (lặp ≥ 2 lần trong 14 ngày HOẶC mức nắm bài < 0,5) có hợp lý không?
3. **Thư tuần** có được đọc và có hữu ích không?
4. **Bài kiểm tra đầu vào** có đáng hiệu chuẩn lại không? Placement thích ứng vẫn **TẮT** theo kết luận mô phỏng D2.

**Không phải mục tiêu:** chứng minh hiệu quả học, hay thử chế độ trẻ em.

### B. Cổng trước khi mời

Thêm vào cổng ở đầu tài liệu:

- [ ] Mục "Cổng" trong `docs/PRIVACY_NOTES.md` đã qua: dùng gói LLM có cam kết không dùng dữ liệu.
- [ ] Chỉ nhận **người lớn (≥ 18 tuổi)**. Chế độ trẻ em **không** dùng thử ở đợt này. Muốn thử với trẻ em thì cần đồng ý của cha mẹ và một quyết định riêng; khi chưa có, chế độ trẻ em vẫn **CHƯA KIỂM CHỨNG** với người thật.
- [ ] Máy chủ chạy bản đã có các sửa giao diện ở bước 4 (commit `dd9c005` trở về sau).
- [ ] Nên duyệt trước ít nhất các mục có cảnh báo trong `docs/tuan-13/DUYET_NOI_DUNG_TUAN13.xlsx` (bước 3). Nếu chưa duyệt, mọi nhãn lỗi vẫn ghi "gợi ý", và điều đó phải nói rõ với người tham gia.

### C. Cấu hình máy chủ

Do chủ dự án đặt trong `.env` hoặc biến môi trường. Claude không đọc, không sửa `.env`.

| Biến | Giá trị | Ghi chú |
|---|---|---|
| `LLM_PROVIDER` | `gemini` | fake chỉ để thử quy trình, không có giá trị đo |
| `TEACHER_ENABLED` | `true` | giáo viên ảo |
| `TEACHER_FREE_TOPIC` | `false` | chỉ dùng kịch bản có sẵn, để các lượt so sánh được với nhau |
| `WEAKNESS_REPORT_ENABLED` | `true` | báo cáo điểm cần luyện |
| `WEEKLY_LETTER_ENABLED` | `true` | thư tuần |
| `ADAPTIVE_PLACEMENT` | `false` | giữ đề cố định 30 câu |
| `PERSONALIZED_CONTEXT` | `false` | không thuộc 4 câu hỏi; bật sẽ thêm một biến gây nhiễu |

**Lưu log backend vào file.** Đây là cách duy nhất để tách `ok/trimmed/regen/fallback` và lý do sinh lại (sự kiện `teacher_regen`), vì DB không lưu các giá trị này. Log chỉ có mã phiên và độ dài, không có nội dung chat.

```powershell
New-Item -ItemType Directory -Force backups\pilot
cmd /c ".venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 >> backups\pilot\backend.log 2>&1"
# xem log trực tiếp ở cửa sổ khác: Get-Content backups\pilot\backend.log -Wait -Tail 20
```

Không dùng `2>&1 | Tee-Object` trong Windows PowerShell 5.1, vì nó bọc từng dòng stderr thành bản ghi lỗi.

`backups/` đã có trong `.gitignore`. Mọi file của đợt dùng thử (danh sách email, log, phiếu) **chỉ** để ở `backups/pilot/`, không commit.

### D. Tạo tài khoản

**Bắt buộc.**

- Ở form đăng ký, mục "Ai sẽ dùng tài khoản này?" phải chọn **Người lớn** (từ Lượt 4 không còn mặc định, không chọn thì không đăng ký được). Người hướng dẫn kiểm lại. Tài khoản tạo **trước** Lượt 4 có thể vẫn là "Trẻ em": vào **Hồ sơ → "Nhóm tuổi (điều chỉnh cách gia sư giải thích)" → "Người lớn" → Lưu thay đổi**.
- Nếu chọn nhầm "Bé", người tham gia sẽ dùng chế độ trẻ em: tối đa 8 lượt mỗi phiên, 3 phiên mỗi ngày. Số liệu khi đó bị lệch, và `pilot_report.py` sẽ cảnh báo.
- Ghi email vào `backups/pilot/emails.txt`, **mỗi dòng một email**, đúng thứ tự P01, P02, …
- **Không** dùng dạng `P03,email`: `pilot_report.py` hiểu được dạng này nhưng `purge_pilot_data.py` thì không, mà cả hai script phải dùng chung một file.

### E. Lịch: 2 buổi có hướng dẫn và 5–7 ngày tự dùng

Báo cáo điểm cần luyện cần lỗi tích lũy trong 14 ngày, thư tuần cần 7 ngày hoạt động. Vì vậy **một buổi 20 phút không trả lời được câu 2 và câu 3**.

**Buổi 1 (khoảng 35 phút, ngày 1):**

| Phút | Nhiệm vụ | Ghi nhận |
|---|---|---|
| 0–4 | Mẫu đồng ý; tạo tài khoản, **chọn "Người lớn"** | — |
| 4–5 | Hỏi **trước khi** làm bài kiểm tra: "Bạn tự thấy trình độ của mình là A1, A2, B1 hay không rõ?" → cột `TU_DANH_GIA` | Hỏi trước để không bị kết quả đề xuất ảnh hưởng |
| 5–17 | Làm **đủ 30 câu** bài kiểm tra đầu vào (từ Lượt 4 hệ thống không cho nộp khi còn câu trống), rồi quyết định có áp dụng trình độ không | Có hiểu kết quả không |
| 17–22 | Học: làm ít nhất 5 bài | như mục 3 |
| 22–32 | Giáo viên: 1 kịch bản tự chọn, **ít nhất 6 lượt**, rồi Kết thúc và xem tóm tắt | Câu hỏi có rõ không, có bị hỏi lặp không, chỗ bị kẹt |
| 32–35 | Dặn: tự dùng khoảng 10 phút/ngày trong ít nhất 3 ngày (học và giáo viên) | — |

**Tự dùng (ngày 2 đến ngày 7):** không hướng dẫn. Người tham gia có thể dừng bất cứ lúc nào.

**Buổi 2 (khoảng 15 phút, ngày 7–8):**

- mở **Tiến bộ → Điểm cần luyện** và một bài học nhỏ;
- đọc **Thư tuần** ở trang Học (nếu có);
- điền phiếu.

Người hướng dẫn nhập phiếu vào CSV, chỉ dùng mã P01…, không ghi tên.

### F. Phiếu

Tạo phiếu nhập trống bằng `python scripts/pilot_report.py --make-survey backups/pilot/phieu.csv`. Các cột:

| Cột | Câu hỏi | Giá trị |
|---|---|---|
| `TU_DANH_GIA` | Bạn tự thấy trình độ tiếng Anh của mình là? (hỏi ở buổi 1, **trước** bài kiểm tra) | A1 / A2 / B1 / không rõ |
| `SUS1`–`SUS10` | 10 câu SUS ở mục 4 | 1–5 |
| `GV1` | Giáo viên ảo hỏi từng câu một, dễ trả lời. | 1–5 |
| `GV2` | Cách giáo viên ảo sửa lỗi dễ hiểu và nhẹ nhàng. | 1–5 |
| `GV3` | Tôi muốn tiếp tục nói chuyện với giáo viên ảo. | 1–5 |
| `BC1` | Phần "Điểm cần luyện" đúng với những gì tôi thấy mình còn vấp. | 1–5 |
| `BC2_SO_LUONG` | Số điểm cần luyện hiển thị là: | ít / vừa / nhiều |
| `THU_DA_DOC` | Bạn đã đọc thư tuần chưa? | có / không |
| `THU1` | Thư tuần hữu ích với tôi. (bỏ trống nếu chưa đọc) | 1–5 |
| `PL1` | Bài kiểm tra đầu vào xếp đúng trình độ của tôi. | 1–5 |
| `Y1`–`Y3` | 3 câu hỏi mở ở mục 4 | chữ tự do; script chỉ đếm, **không in** |

Thang 1–5: 1 = Hoàn toàn không đồng ý … 5 = Hoàn toàn đồng ý.

### G. Ngưỡng quyết định (đặt TRƯỚC khi có dữ liệu)

Các ngưỡng nằm trong `scripts/pilot_report.py`. Đổi ngưỡng sau khi đã thấy số liệu phải ghi lý do ở đây.

| Câu | Đo | Quyết định |
|---|---|---|
| 1 | Từ log: (regen + fallback) / số lượt giáo viên; fallback / số lượt | > 10% → chỉnh prompt giáo viên. Fallback > 5% → xem lại câu hỏi soạn sẵn. Dưới 20 lượt → chưa quyết định |
| 2 | Số điểm/người theo ngưỡng hiện tại và **bảng độ nhạy** (lặp ≥ 2 hoặc 3; mức nắm bài < 0,4 / 0,5 / 0,6), cùng `BC1`, `BC2_SO_LUONG` | Trung bình `BC1` < 3 → ngưỡng chưa sát. Đa số chọn "nhiều" → nâng ngưỡng; đa số chọn "ít" → hạ ngưỡng (chọn mức theo bảng độ nhạy). Dưới 5 phiếu → chưa quyết định |
| 3 | `THU_DA_DOC`, `THU1` | Đọc ≥ 50% VÀ `THU1` ≥ 3,5 → giữ. Không đạt → đơn giản hóa thư hoặc để tắt mặc định |
| 4 | Tỉ lệ tự đánh giá khác trình độ đề xuất; câu có ≥ 5 lượt trả lời mà < 20% hoặc > 95% đúng; `PL1` | Lệch ≥ 30% → đáng hiệu chuẩn, nhưng hiệu chuẩn thật cần ≥ 30 người mỗi câu; đợt này chỉ chỉ ra hướng. Câu bị đánh dấu → xem lại nội dung câu |

**SUS:** chỉ báo cáo trung bình và trung vị (mục 4), không đặt ngưỡng.

### H. Sau đợt dùng thử

```powershell
python scripts/pilot_report.py --emails-file backups\pilot\emails.txt --survey backups\pilot\phieu.csv `
  --log backups\pilot\backend.log --since <ngày buổi 1> --out backups\pilot\bao_cao.md
```

- Script chỉ đọc (transaction READ ONLY, 0 lời gọi LLM). Báo cáo chỉ có số tổng hợp, không có email hay user_id, không có câu trả lời mở. Chạy thử trước bằng `--demo` để xem bố cục.
- Đưa vào luận văn chỉ số tổng hợp, không đưa bảng theo từng người.
- **Trong ≤ 30 ngày:**
  - xóa dữ liệu:
    1. chạy `python scripts/purge_pilot_data.py --emails-file backups\pilot\emails.txt --older-than-days 0 --target main`. Không có `--execute` thì script chỉ liệt kê; nó không có cờ `--dry-run`;
    2. kiểm danh sách;
    3. chạy lại đúng lệnh đó, thêm `--execute`.

    Phải có `--older-than-days 0`, vì mặc định 30 ngày sẽ bỏ qua các tài khoản vừa tạo;
  - xóa `backups/pilot/` (email, log, phiếu);
  - hủy phiếu giấy.

