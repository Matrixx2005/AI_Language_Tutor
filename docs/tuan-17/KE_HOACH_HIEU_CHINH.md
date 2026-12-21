# Tuần 17: kế hoạch hiệu chỉnh tham số cá nhân hóa

**Tài liệu này chỉ là đề xuất.** Chưa đổi tham số nào. Nhãn: **sau đăng ký**.

Tuần 17 không đụng `mastery.update`, `mastery.decayed`, `scheduler.py`, `selection.choose`, cũng không đổi số nào trong `languages/en.yaml` hay `languages/en_personalization.yaml`. Muốn đổi bất kỳ số nào dưới đây phải làm một bước riêng, có người duyệt và có commit riêng.

## 1. Tham số đang đặt tay, chưa hiệu chỉnh

| Tham số | Giá trị | Nằm ở | Ảnh hưởng tới |
|---|---|---|---|
| `mastery.prior` | 0,3 | en.yaml (đóng băng) | Điểm khởi đầu của chủ đề chưa làm |
| `mastery.weights` | mcq 0,15 … dịch 0,3 | en.yaml (đóng băng) | Mỗi bài kéo mastery nhiều hay ít |
| `decay_half_life_days` / `decay_floor` | 30 ngày / 0,2 | en.yaml (đóng băng) | Tốc độ quên |
| `weak_threshold` | 0,3 | en.yaml (đóng băng) | Chủ đề nào bị coi là "yếu" (lý do `weak_topic`) |
| `level_up.mastery_threshold` / `min_topics` / `min_attempts` | 0,75 / 6 / 15 | en.yaml (đóng băng) | Đề xuất lên cấp |
| `confidence_k` | 3 | en_personalization.yaml | Nhãn "đang làm quen" |
| `level_up.min_topic_attempts` | 3 | en_personalization.yaml | Chủ đề chỉ tính "vững" khi đã làm ≥ 3 bài |

## 2. Dữ liệu sẽ dùng (đã có từ Tuần 15 và 17)

- **`selection_events`**: mỗi lần máy chọn, gợi ý hoặc xếp bài vào kế hoạch.
  - Lý do chọn, mastery lúc chọn, số ứng viên.
  - Bài nộp gắn kèm.
  - Cờ `superseded_at` cho bản sao do tải lại trang.
- **`exercise_attempts`**: đúng/sai, `attempt_index` (để biết có dùng gợi ý không), `elapsed_ms` tính phía máy chủ.
- **`topic_mastery`**: số lần làm, mastery hiện tại.
- **Công cụ**: `scripts/personalization_report.py` (chỉ đọc, ẩn danh, che nhóm dưới 5 người) và `scripts/export_selection_log.py` (CSV ẩn danh).

## 3. Câu hỏi cần trả lời trước khi đổi số

1. **`weak_threshold` có quá thấp không?**
   - So tỉ lệ đúng lần đầu của bài `weak_topic` với bài `practice`.
   - Nếu `weak_topic` gần 100% đúng, máy đang chọn bài người học đã biết.
2. **`weights` có làm mastery nhảy quá nhanh không?**
   - Dùng C2 (mastery trước/sau ở chủ đề đã làm ≥ 3 lần) để xem mastery có vượt 0,75 sau rất ít bài không.
   - Đối chiếu với tỉ lệ đúng ở lần làm kế tiếp.
3. **`confidence_k` có hợp lý không?** Ở mỗi mức confidence, đo xem lần làm kế tiếp sai lệch bao nhiêu so với mastery dự đoán.
4. **Tốc độ quên:**
   - Cần người quay lại sau ít nhất 2–4 tuần thì mới đo được.
   - Pilot ngắn hơn thì **không** hiệu chỉnh tham số quên.

## 4. Ngưỡng dữ liệu tối thiểu (chưa đủ thì không đổi số)

- Mỗi nhóm (nguồn × lý do) cần **ít nhất 30 người khác nhau** và **ít nhất 200 dòng còn hiệu lực** (không tính dòng bị thay thế chưa làm).
- Mức "≥ 5 người" trong báo cáo chỉ là để **được in số**. Mức đó chưa đủ để kết luận.
- Phải có thêm **ít nhất 7 ngày** đo tỉ lệ dòng bị thay thế sau khi Phần A chạy trên DB chính. Mục đích là xác nhận log sạch trước khi dùng.

## 5. Cách làm (đề xuất)

1. **Đóng băng câu hỏi và chỉ số trước khi nhìn dữ liệu** (đăng ký trước), ghi vào một tệp riêng.
2. **Hiệu chỉnh ngoại tuyến.**
   - Phát lại log với bộ tham số mới bằng hàm thuần, không đổi mã chạy thật.
   - Đo sai số dự đoán đúng/sai ở lần làm kế tiếp (log-loss hoặc Brier).
   - Tách theo thời gian: 70% đầu để chỉnh, 30% sau để kiểm.
3. **Chỉ đề xuất đổi khi bộ mới tốt hơn rõ ràng** trên phần kiểm, và khoảng tin cậy bootstrap không chứa 0.
4. **Đổi một nhóm tham số mỗi lần.** Có cờ tắt và có nhóm đối chứng, giống cách pilot gia sư Tuần 16.
5. **Không dùng `seed` hay dữ liệu cá nhân ngoài log đã ẩn danh.**

## 6. Rủi ro và giới hạn

- **Không có nhóm đối chứng** cho cách chọn bài hiện tại. Mastery tăng có thể chỉ do luyện nhiều.
- **Người học tự chọn bài.** Dòng `recommendation` được gắn bài nộp khi người học làm bài cùng bài học, nhưng không chứng minh họ làm *vì* gợi ý.
- **DailyPlan chỉ log bước bài tập.** Chính tả và từ mới chưa có trong log.
- **`mastery_at_pick` khác nhau giữa các nguồn.**
  - Với dòng `exercises_next`: đã tính quên.
  - Với dòng gợi ý và DailyPlan: là số đang lưu, chưa tính quên.
  - Phải tách theo nguồn khi phân tích.
- **Chống ghi trùng gợi ý dựa trên lần ghi gần nhất.** Hai yêu cầu đồng thời vẫn có thể ghi hai bộ giống nhau (hiếm). Báo cáo đọc `payload_hash` để gộp nếu cần.
