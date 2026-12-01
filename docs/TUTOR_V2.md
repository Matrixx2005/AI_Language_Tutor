# Kiến trúc Gia sư AI phân tích sâu — Tutor v2 (Tuần 9)

> **Lưu ý nghiên cứu:** Toàn bộ thay đổi trong tài liệu này là mở rộng **sau đăng ký Tuần 7**, tách riêng khỏi giả thuyết **H1–H3**, bộ test split Tuần 7 và cấu hình đóng băng (`scripts/eval_freeze.py`). Các prompt đóng băng Tuần 7 (`tutor.md`, `tutor_rag.md`, `tutor_low_confidence.md`) được giữ nguyên 100% không sửa đổi.

---

## 1. Các chế độ gia sư (`tutor_mode`)

Trường `tutor_mode` trong `ChatMessageCreate` độc lập với `rag_mode` (chế độ truy xuất `llm_only | dense | hybrid`):

| `tutor_mode` | Mục đích | Prompt | Số ví dụ tối đa | Ghi chú |
|---|---|---|---|---|
| `explain` *(mặc định)* | Giải thích ngữ pháp theo khuôn 5 mục cũ | `tutor.md` / `tutor_rag.md` / `tutor_low_confidence.md` | **≤ 3** (giữ nguyên Tuần 7) | Hành vi cũ, không đổi |
| `analyze_text` | Phân tích câu/đoạn người học (≤ 600 ký tự, ≤ 6 câu) thành thẻ từng câu | `tutor_v2_analyze.md` | JSON có cấu trúc | Không bịa lỗi, lọc mã lỗi theo taxonomy |
| `vocab` | Giải thích từ vựng + ví dụ đã kiểm từ NGSL 1.2 & Tatoeba | `tutor_v2_vocab.md` | **≤ 5** (nới riêng cho mode mới) | Gắn nguồn `Tatoeba` + nhãn `chưa duyệt` |
| `compare` | So sánh cặp từ/cấu trúc dễ nhầm | `tutor_v2_compare.md` | **≤ 5** (nới riêng cho mode mới) | Không bịa nguồn ngoài |
| `check_translation` | Kiểm tra bản dịch Việt–Anh, khen khi đã tự nhiên | `tutor_v2_translation.md` | **≤ 5** (nới riêng cho mode mới) | Không sửa phong cách cá nhân thành lỗi |
| `explain_attempt` | Giải thích sâu bài tập đã chấm (vì sao đúng, vì sao dễ nhầm, quy tắc `[1]`, câu tự kiểm tra) | `tutor_v2_attempt.md` | **≤ 5** | Giữ nguyên kiểm tra chủ sở hữu (`404`) và đã chấm (`409`) |
| `auto` | Dự phòng: bộ phát hiện bằng luật đơn giản (`detect_tutor_mode`, 0 lời gọi LLM) | Chọn 1 trong 6 mode trên | Theo mode được chọn | Tắt hoàn toàn khi `TUTOR_V2_ENABLED=false` |

## 2. Lược đồ JSON của `analyze_text` (`backend/app/llm/tutor_v2.py`)

```json
{
  "sentences": [
    {
      "sentence": "She is teacher.",
      "is_correct": false,
      "errors": [
        {
          "wrong_span": "teacher",
          "error_type": "article",
          "correction": "a teacher",
          "explanation_vi": "Cần mạo từ a trước danh từ đếm được số ít."
        }
      ],
      "corrected_sentence": "She is a teacher.",
      "note_vi": "Thiếu mạo từ."
    }
  ],
  "strengths_vi": ["Cấu trúc chủ ngữ + động từ to be rất rõ ràng!"],
  "cefr_estimate": {
    "level": "A1",
    "confidence": "medium",
    "disclaimer_vi": "Đây chỉ là ước lượng tham khảo dựa trên đoạn ngắn bạn gửi."
  },
  "related_lesson_citations": [1],
  "self_check_question": "Hãy thử viết câu tương tự với từ 'doctor' nhé?"
}
```

### Quy tắc kiểm hậu kỳ phía máy chủ (`parse_and_validate_analysis`)
1. **Kiểm lược đồ Pydantic:** sai lược đồ → sinh lại **tối đa 1 lần** (`CHAT_MAX_REGENERATIONS=1`, tính vào hạn mức chung). Vẫn sai → hiển thị văn bản thường + gắn cờ `analysis_unstructured=true`.
2. **Kiểm mã lỗi taxonomy:** chỉ chấp nhận `error_type` có trong `languages/en.yaml` (19 loại, hiện trạng `CHƯA DUYỆT`). Mã lạ bị **loại bỏ** và ghi log cảnh báo (không ghi nội dung người học).
3. **Ép quy tắc câu đúng:** nếu `is_correct=true` (hoặc không còn lỗi hợp lệ sau lọc) → `errors=[]` và `note_vi="Câu này đúng."`.
4. **Trích dẫn RAG:** chỉ giữ chỉ số `1..len(docs)` khi truy xuất có tài liệu.
5. **Sổ lỗi chủ động (`A5`):** `analyze_text` **KHÔNG** tự ghi `ErrorEvent`. Người học phải tự bấm nút **"Lưu lỗi"** (`POST /api/v1/errors/from-analysis`) → ghi với `source='chat_analysis'` và trọng số mastery thấp hơn (`CHAT_ANALYSIS_ERROR_WEIGHT=0.05`).

## 3. Giới hạn & An toàn (`A6`)

- **Giới hạn đầu vào `analyze_text`:** tối đa **600 ký tự**, tối đa **6 câu** (vượt → `422`).
- **Tách dữ liệu khỏi chỉ dẫn:** nội dung người học chỉ nằm ở `messages`, dữ liệu truy xuất/từ vựng nằm trong khối phân cách `<<<...>>>`, không chèn vào system prompt.
- **Che PII (`redact_pii_checked`):** chạy trước khi gửi LLM cho **mọi** mode.
- **Lọc đầu ra + canary phiên (`filter_output`):** áp dụng cho đầu ra của **mọi** mode, kể cả văn bản dựng từ JSON `analyze_text` (nếu bị chặn thì xóa luôn `analysis` trả về UI).
- **Không lưu nội dung phân tích vào log:** chỉ ghi metadata (`tutor_mode`, `analysis_unstructured`, độ dài, độ trễ, mã lỗi).
- **Hiển thị an toàn phía Frontend:** dựng hoàn toàn bằng phần tử React (gạch chân đoạn sai bằng `splitHighlightSpan`), không dùng `dangerouslySetInnerHTML`.
