# Tuần 15, Phần D (tùy chọn): bậc độ khó trong chủ đề yếu — CHỈ KHẢO SÁT VÀ ĐỀ XUẤT

Nhãn: **sau đăng ký**. Tuần này **không** sửa `selection.choose`. Không có số liệu đo; mọi bậc dưới đây là **đề xuất đặt tay, chưa hiệu chỉnh**.

## Hiện có gì dùng được làm độ khó

| Nguồn | Có không | Bằng chứng | Dùng được không |
|---|---|---|---|
| Cột độ khó riêng cho bài tập | **Không** | `backend/app/models/exercise.py:17-47`: bảng `exercises` không có cột `difficulty`; lệnh `grep -rn difficulty backend/app/models` không ra dòng nào | — |
| `level_code` (A1/A2/B1) | Có | cùng file | Là cấp của **chủ đề**; mọi bài trong một chủ đề thường cùng cấp, nên không phân bậc được **trong** chủ đề |
| `exercise_type` | Có | `selection.Item.exercise_type` | **Có, gián tiếp.** Cấu hình đã ngầm xếp độ khó qua trọng số `languages/en.yaml` (`mcq 0,15 < cloze = reorder 0,2 < error_correction 0,25 < translate_vi_en 0,3`, ghi chú "bài mở khó đoán mò nên nặng hơn") và số sao (`mcq/cloze/reorder 1, error_correction 2, translate 3`) |
| `generation_meta` | Có (JSONB) | Mã chỉ đọc `source_key`, `model_id`, `independent_check` | Không có khóa độ khó |
| Tỉ lệ đúng thật theo bài | Có thể tính | `exercise_attempts.is_correct` + `attempt_index = 1` | Cần đủ lượt làm mỗi bài; hiện chưa đo nên chưa biết đủ hay không |
| Thời gian làm bài (mới, Tuần 15) | Bắt đầu có | `exercise_attempts.elapsed_ms` | Nhiễu (KNOWN_RISKS Tuần 15); chỉ dùng **sau** khi có dữ liệu |

## Đề xuất (chưa làm)

1. **Bậc theo dạng bài, không thêm cột:**
   - Bậc 1 = `mcq`.
   - Bậc 2 = `cloze`, `reorder`.
   - Bậc 3 = `error_correction`, `translate_vi_en`.
   - Thứ tự lấy đúng từ trọng số đã có trong cấu hình, không đặt ra mới.
2. **Luật thử trong nhóm `weak_topic`:**
   - Chủ đề có `mastery_confidence < 0,5` (dưới 3 lần làm) hoặc `m < 0,2` thì ưu tiên bậc 1–2.
   - Còn lại cho phép bậc 3.
   - Chỉ làm sau khi có log `selection_events` và kế hoạch pilot có nhóm đối chứng, để so được trước/sau.
3. **Thay "đặt tay" bằng số đo:**
   - Khi mỗi bài có ≥ 20 lượt làm đầu, tính tỉ lệ đúng lần đầu theo bài.
   - Chia ba nhóm theo phân vị trong từng chủ đề.
   - Ghi kết quả vào `experiments/` (file mới), không đụng file đóng băng.
4. **Rủi ro:**
   - Đẩy bài khó xuống cuối có thể làm người học ít gặp `translate_vi_en`, vốn là dạng duy nhất tốn LLM. Cần theo dõi cùng cờ `prefer_rule_graded` (C0.5), vì cờ này đã đổi phân bố dạng bài khi hạn mức LLM cao.
   - Xen kẽ dạng bài hiện có (`last_type`) có thể xung đột với bậc. Cần quyết định cái nào ưu tiên.

## Việc cần người quyết định

- Có dùng dạng bài làm độ khó không, hay chờ số đo thật?
- Ngưỡng `mastery_confidence < 0,5` và `m < 0,2` ở trên chỉ là ví dụ, chưa hiệu chỉnh.
