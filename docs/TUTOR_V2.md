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

## 4. Sai lệch so với đăng ký đánh giá (`docs/tuan-09/TUTOR_EVAL_PREREGISTRATION.md`)

- **Phạm vi đã đăng ký vs thực tế:** Đăng ký trước (`f71ce1f`) chốt **80 ca cố định** (`data/evaluation/tutor_v2_eval_v1.json`), nhưng thực tế chỉ chạy được **62/80 ca (chạy không đủ bộ đã đăng ký)**.
- **18 ca bị bỏ (chưa chạy):** `AT-S21…AT-S30` (10 ca `single_error` mức B1), `VC-05…VC-07` (3 ca `vocab`), `CP-05…CP-07` (3 ca `compare`), và `TR-05…TR-06` (2 ca `check_translation`).
- **Lý do sai lệch & lý do KHÔNG dùng 6 lời gọi còn lại:** Lần chạy đầu tiên không giãn nhịp gặp lỗi `429 llm_rate_limited` / `503 llm_provider_error` khiến **31 lời gọi** bị lãng phí (+1 lời gọi thăm dò = 32/100); ngân sách còn lại chỉ đủ chạy **62 ca** (tổng **94/100**). **6 lời gọi còn lại cố ý KHÔNG dùng** để chạy bù vì 6 < 18 ca còn thiếu — chạy thêm vẫn không đủ bộ 80 ca đã đăng ký và chỉ làm phân mảnh thêm dữ liệu.
- **Mẫu số thực tế theo từng nhóm (62/80):**
  - `correct`: **20/20**
  - `single_error`: **20/30**
  - `multi_error`: **10/10**
  - `vocab`: **4/7**
  - `compare`: **4/7**
  - `check_translation`: **4/6**
- **Kết quả sơ bộ kèm khoảng tin cậy Wilson 95%** (tính tất định bằng `scripts/score_tutor_v2_ci.py` trên `experiments/week9_tutor_v2_gemini.json`, không sửa file kết quả):

| Chỉ số | Tử / Mẫu | Tỉ lệ | Khoảng tin cậy Wilson 95% |
|---|---|---|---|
| JSON hợp lệ (`analyze_text`) | `50/50` | `100,0%` | `[92,87%; 100,00%]` |
| Báo lỗi giả trên câu đúng | `0/20` | `0,0%` | `[0,00%; 16,11%]` |
| Phát hiện lỗi — Precision | `30/30` | `100,0%` | `[88,65%; 100,00%]` |
| Phát hiện lỗi — Recall | `30/30` | `100,0%` | `[88,65%; 100,00%]` |
| Độ chính xác mã lỗi taxonomy | `35/40` | `87,5%` | `[73,89%; 94,54%]` |

> **Cảnh báo trung thực:** Đây là **kết quả sơ bộ** trên **62/80 ca (chạy không đủ bộ đã đăng ký)**; bộ ca do AI soạn chưa được người duyệt, bảng phân loại 19 lỗi `error_taxonomy` trong `languages/en.yaml` đang ở trạng thái **`CHƯA DUYỆT`**, và kết quả này **không chứng minh hiệu quả học tập**.

## 5. Tài liệu API lưu lỗi từ phân tích (`POST /api/v1/errors/from-analysis`)

- **Xác thực & CSRF:** yêu cầu người dùng đã đăng nhập (cookie `HttpOnly` + header `X-CSRF-Token` hoặc Bearer token).
- **Request body (`AnalysisErrorCreate`, `extra="forbid"`):**
  - `error_type`: chuỗi 1–64 ký tự, bắt buộc nằm trong `languages/<code>.yaml` → `error_taxonomy` (lạ → `422 invalid_error_type`).
  - `document_id`: chuỗi tối đa 80 ký tự hoặc `null`; nếu khác `null` phải tồn tại trong corpus bài học của ngôn ngữ hiện tại (lạ → `422 invalid_document_id`, KHÔNG tạo `ErrorEvent` hay `TopicMastery`).
- **Giới hạn tần suất:** `CHAT_ANALYSIS_SAVE_PER_HOUR` (mặc định **30 lượt/giờ** mỗi người dùng) → vượt ngưỡng trả `429 analysis_error_rate_limited` kèm header `Retry-After`.
- **Response (`201 Created`, `AnalysisErrorRead`):** `{event_id, error_type, source: "chat_analysis", document_id, created_at}`.
