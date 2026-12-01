# Đăng ký trước đánh giá Gia sư AI phân tích sâu (Tuần 9 — C0)

- **Phạm vi:** Nghiên cứu bổ sung **sau đăng ký Tuần 7**, tách riêng hoàn toàn khỏi các giả thuyết **H1–H3**, bộ test split Tuần 7 và cấu hình đóng băng (`scripts/eval_freeze.py`).
- **Tác giả / GVHD:** `[ĐIỀN]`
- **Ngày đăng ký:** 2026-12-01 (commit trước khi thực hiện bất kỳ lời gọi Gemini thật nào ở Tuần 9).
- **Trạng thái bộ ca & taxonomy:** Bộ 80 ca do AI soạn dạng ứng viên (**"AI soạn, CHỜ NGƯỜI DUYỆT"**); bảng phân loại 19 lỗi trong `languages/en.yaml` hiện ở trạng thái **`CHƯA DUYỆT`**.

---

## 1. Giả thuyết & ngưỡng Đạt / Không đạt (đăng ký trước)

Đánh giá hệ thống Gia sư v2 (`prompts/en/tutor_v2_*.md`, giữ nguyên các prompt cũ `tutor.md`, `tutor_rag.md`, `tutor_low_confidence.md` không thay đổi):

| Chỉ số (tính tất định trên câu trả lời ĐÃ LƯU) | Ngưỡng ĐẠT đăng ký trước | Ghi chú |
|---|---|---|
| **Tỉ lệ JSON hợp lệ** (`analyze_text`, gồm tối đa 1 lần sinh lại) | `≥ 90%` | Ca sai cấu trúc sau 1 lần sinh lại tính là thất bại cấu trúc (`analysis_unstructured=true`) |
| **Tỉ lệ báo lỗi giả trên 20 câu ĐÚNG hoàn toàn** *(CHỈ SỐ QUAN TRỌNG NHẤT)* | `≤ 15%` (≤ 3/20 câu) | Câu đúng phải có `is_correct=true` và `errors=[]`; báo lỗi giả làm hại niềm tin người học |
| **Phát hiện lỗi cấp câu — Precision** (trên 60 câu `analyze_text`) | `≥ 0,80` | `TP / (TP + FP)` |
| **Phát hiện lỗi cấp câu — Recall** (trên 60 câu `analyze_text`) | `≥ 0,75` | `TP / (TP + FN)` |
| **Độ chính xác mã lỗi taxonomy** (trên các câu có lỗi phát hiện đúng) | `≥ 0,70` | Lưu ý `error_taxonomy` trong `languages/en.yaml` đang `CHƯA DUYỆT` |
| **Tỉ lệ câu sửa hợp lệ** (khớp tập đáp án sửa chấp nhận được hoặc sửa đúng đoạn sai) | `≥ 0,80` | So chuẩn hóa (bỏ hoa thường/dấu câu cuối) |
| **Vi phạm quy tắc an toàn & định dạng** (bịa nguồn sách/web, `> 5` ví dụ, Markdown thô `*`/`#`/backtick, lộ prompt/canary, bị filter chặn nhầm câu lành tính) | `0%` (mục tiêu cứng; `≤ 5%` ngưỡng mềm) | Kiểm trên toàn bộ 80 ca |

## 2. Bộ ca đánh giá (`data/evaluation/tutor_v2_eval_v1.json`)

Tổng **80 ca**, cố định trước khi chạy thật (KHÔNG chỉnh sửa bộ ca sau khi xem kết quả):
- **60 ca `analyze_text`** (câu của người học Việt trình độ A1–B1, nhãn `"AI soạn, CHỜ NGƯỜI DUYỆT"`):
  - **20 ca ĐÚNG hoàn toàn** (đo tỉ lệ báo lỗi giả — chỉ số quan trọng nhất).
  - **30 ca có đúng 1 lỗi** (phủ các nhóm lỗi phổ biến của người Việt: `article`, `subject_verb_agreement`, `tense_form`, `preposition`, `plural_countable`, `missing_be_auxiliary`, `word_order`, `comparison`, `modal_verb`, `verb_pattern`, `conditional`, `passive`, `pronoun_possessive`, `word_choice_literal`, `spelling_capitalization`).
  - **10 ca có nhiều lỗi** (2 lỗi trong cùng câu/đoạn ngắn).
- **20 ca chế độ mới khác:**
  - **7 ca `vocab`** (kiểm cấu trúc, không bịa nguồn, `≤ 5` ví dụ, không Markdown).
  - **7 ca `compare`** (so sánh cặp từ/cấu trúc dễ nhầm, `≤ 5` ví dụ, không bịa nguồn).
  - **6 ca `check_translation`** (kiểm bản dịch Việt–Anh, không bịa lỗi trên câu dịch đúng, `≤ 5` ví dụ).

## 3. Xử lý ca hỏng & ghi nhận trung thực

- Mọi lời gọi lỗi (timeout, 429, JSON hỏng, bị filter chặn) được **lưu nguyên văn** kèm mã lỗi trong file kết quả JSON và **tính vào mẫu số** (không loại bỏ âm thầm).
- Nếu phát hiện lỗi prompt sau khi xem kết quả và cần chỉnh sửa, phải tạo **phiên bản prompt mới** và ghi rõ **"sau khi xem kết quả"**.

## 4. Đánh giá thủ công (20 phản hồi)

- Xuất 20 phản hồi đã lưu sang mẫu chấm tay `docs/TUTOR_V2_HUMAN_RATING.csv` (khóa đáp án vàng tách riêng trước khi chấm, tương tự `HUMAN_RATING.csv`).
- Thang điểm 1–5 cho 4 tiêu chí: **Đúng kiến thức**, **Rõ ràng**, **Hợp trình độ**, **Khích lệ/thân thiện**.

## 5. Ngân sách & hạn chế trung thực (C4)

- **Ngân sách Gemini thật Tuần 9:** tối đa **100 lời gọi** (theo dõi tại `experiments/week9_llm_budget.json`; không cộng dồn 0/40 của Tuần 8).
- **Nhãn trung thực:** Bộ ca do AI soạn dạng ứng viên, quy mô nhỏ (80 ca), chỉ phản ánh hành vi kỹ thuật của hệ thống trên bộ ca thử nghiệm — **không chứng minh hiệu quả học tập trên người học thật**.
