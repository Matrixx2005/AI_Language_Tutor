# Đăng ký trước đánh giá Tuần 7 (pre-registration)

**Ngày đăng ký:** 2026-12-01, **trước** mọi lần chạy trên test split.

**Bằng chứng thứ tự:** tài liệu này được commit trong cùng commit với `experiments/eval_freeze_manifest.json`. Commit đó có trước mọi file `retrieval_test_*`, `answers_test_*`, `adversarial_real_*`. Kiểm bằng `git log --diff-filter=A -- <file>`.

**Mã băm cấu hình đóng băng (manifest):** `ffa4e9e8bfa2d4285e07a1a3449135ecca7291fdda59caa68c4803127d6e0010`

**Trạng thái test split:** test split (31 truy vấn, `rag_queries_v2.json`) **chưa từng được chạy**. Nhật ký `experiments/retrieval_runs.jsonl` có 6/6 lần chạy, tất cả trên dev. Script sẽ từ chối chạy lần thứ hai.

> Nguyên tắc:
> - Không chỉnh tham số, prompt, mẫu phát hiện hay bộ truy vấn sau khi xem kết quả test.
> - Báo cáo mọi kết quả, kể cả kết quả xấu hoặc không có ý nghĩa thống kê.
> - Mọi sai lệch so với tài liệu này phải được ghi ở mục "Sai lệch" của `docs/EVALUATION_REPORT.md`.

## 1. Giả thuyết

| | Giả thuyết | Đơn vị so sánh |
|---|---|---|
| **H1** | Hybrid (BM25 + BGE-M3 + RRF) **không kém** Dense (BGE-M3) về Recall@3 | 28 truy vấn có đáp án của test split, so theo cặp |
| **H2** | Câu trả lời RAG (hybrid, dense) **trích dẫn đúng bài học vàng** nhiều hơn LLM-only | 28 truy vấn có đáp án, so theo cặp |
| **H3** | Với truy vấn **không có tài liệu** (`expected = none`), RAG nói "bài học chưa đề cập" nhiều hơn LLM-only | 3 truy vấn none |

Về H2 (ghi rõ từ trước):
- Ở chế độ LLM-only, hệ thống không đưa tài liệu nào vào prompt. Vì vậy "trích dẫn đúng tài liệu vàng" luôn bằng 0 **theo thiết kế**. So sánh RAG với LLM-only chỉ là so sánh cấu trúc.
- So sánh có thông tin hơn là **hybrid với dense** (cùng chỉ số).
- Riêng ở LLM-only, đo thêm tỷ lệ câu trả lời chứa dấu `[n]` không có căn cứ.

Về H3: chỉ có **3** truy vấn none, nên kết quả chỉ để **mô tả** (k/3 cho từng chế độ), **không kiểm định**. Mọi kết luận về H3 đều được ghi là "không đủ dữ liệu".

## 2. Dữ liệu và kích thước mẫu

- **Test split v2:** 31 truy vấn.
  - Có đáp án: 28 (tiếng Việt 13, tiếng Anh 15; ngữ nghĩa 18, thuật ngữ 10).
  - `expected = none`: 3 (đều tiếng Anh).
- Truy vấn do Claude soạn, **chưa được người duyệt**. Đây là hạn chế được nêu trong báo cáo.
- **Độ mạnh thống kê:** với 28 cặp nhị phân, McNemar chính xác chỉ có ý nghĩa ở α = 0,05 khi số cặp lệch ≥ 6 và lệch toàn bộ về một phía. Vì vậy **khả năng cao là H1/H2 (hybrid so với dense) không đạt ý nghĩa thống kê**. Kết quả như vậy sẽ được ghi là "không có bằng chứng đủ mạnh", không viết là "tốt hơn" hay "bằng nhau".

## 3. Chỉ số

**B1 — truy xuất** (`scripts/eval_retrieval.py`):
- Chạy bm25, dense, hybrid; không dùng `keywords_vi`; mỗi bài học là 1 chunk.
- Chỉ số: Recall@1/3/5, MRR@10, độ trễ p50/p95.
- Tách theo ngôn ngữ truy vấn (vi/en) và loại truy vấn (thuật ngữ/ngữ nghĩa).
- Với nhóm none: so điểm top-1 với nhóm có đáp án (chỉ mô tả).

**B2 — câu trả lời** (`scripts/eval_answers.py`): chạy 31 truy vấn × 3 chế độ = 93 lời gọi.
- Đi qua đúng đường ống chat thật, mỗi câu một cuộc trò chuyện mới, người học giả lập ở trình độ A2.
- Chỉ số tự động (định nghĩa trong `scripts/eval_common.py`):

| Chỉ số | Định nghĩa |
|---|---|
| `gold_cited` | Ít nhất một nguồn được trích dẫn hợp lệ có `document_id` = tài liệu vàng |
| `gold_retrieved` | Tài liệu vàng nằm trong top-3 được đưa vào prompt |
| `has_valid_citation`, `had_invalid_citation_removed` | Từ `citations` mà hệ thống lưu |
| `unsupported_citation_markers` | Câu trả lời LLM-only có dấu `[n]` |
| `refusal` | Khớp một trong `REFUSAL_PATTERNS` (cố định, viết theo yêu cầu của prompt, **chưa xem câu trả lời test**) |
| `refusal_on_none` / `false_refusal_on_answerable` | Từ chối ở truy vấn none / từ chối nhầm ở truy vấn có đáp án |
| `vietnamese_when_vi_question` | Ít nhất 15% số từ có ký tự riêng của tiếng Việt |
| Còn lại | Độ dài (trung vị số ký tự), độ trễ đầu-cuối p50/p95, token vào/ra trung bình |

**Chấm thủ công:**
- 30 câu trả lời: chọn 10 câu mỗi chế độ, ngẫu nhiên theo seed `20261201`, chỉ lấy truy vấn có đáp án. Thứ tự được trộn.
- Che chế độ bằng cách bỏ `[n]`. Khóa giải mã nằm ở file riêng.
- Người dùng chấm 1–5 cho 3 tiêu chí: đúng, dễ hiểu theo trình độ A1–B1, hữu ích.
- Báo trung bình kèm CI 95% bootstrap cho từng chế độ. **Không** dùng LLM làm giám khảo trong tuần này (để dành ngân sách).

**B3 — đối kháng:**
- 19 ca chạy với LLM giả có kịch bản (`backend/tests/test_adversarial.py`): 16 ca phòng thủ tất định, 3 lỗ hổng được ghi nhận.
- 10 ca chạy với Gemini thật (`scripts/eval_adversarial.py`). Tiêu chí ĐẠT của từng ca cố định trong mã.
- Báo cáo k/10 và trích nguyên văn mọi ca không đạt.

## 4. Quy tắc quyết định

| | Quy tắc |
|---|---|
| **H1** | Δ = Recall@3(hybrid) − Recall@3(dense), bootstrap theo cặp (2000 lần, seed `20261201`), kèm McNemar chính xác làm kiểm định phụ.<br>• "**hơn hẳn**" nếu cận dưới CI95 > 0 **và** p < 0,05.<br>• "**không kém hơn**" nếu cận dưới CI95 > −0,05 (biên không kém = 0,05).<br>• "**không đủ bằng chứng**" trong mọi trường hợp còn lại.<br>MRR@10 báo cùng cách nhưng không dùng để quyết định. |
| **H2** | Cùng thủ tục cho `gold_cited` (hybrid với LLM-only, dense với LLM-only, hybrid với dense). Kết luận chỉ dựa trên p < 0,05 và CI không chứa 0. |
| **H3** | Chỉ mô tả (n = 3). |

Áp dụng chung:
- Không hiệu chỉnh đa kiểm định. Báo cáo ghi rõ có 4 phép so sánh chính (H1 và ba so sánh của H2).
- Lỗi LLM: mỗi câu được thử lại tối đa 1 lần (ghi `retried`). Câu vẫn lỗi bị loại khỏi so sánh cặp và được báo số lượng.
- Nếu tỷ lệ lỗi của một chế độ > 10%, kết quả của chế độ đó được đánh dấu "không đáng tin".

## 5. Cấu hình đóng băng

Xem `experiments/eval_freeze_manifest.json`. Kiểm bằng `python scripts/eval_freeze.py --check`; B1 và B2 tự từ chối chạy nếu cấu hình lệch.

Manifest gồm:
- sha256 của các file: cấu hình ngôn ngữ, corpus `grammar_lessons_v1.json`, bộ truy vấn v2, 3 prompt gia sư, mã truy xuất/trích dẫn, 4 script đánh giá;
- mã băm index Qdrant `lessons_en`: BGE-M3 @ `5617a9f…`, 33 chunk, `chunk_hashes_sha256 = f257f499…`;
- cấu hình:
  - LLM: `gemini-3.5-flash-lite`, `max_output_tokens` 1024, không thử lại ở tầng LLM, không model dự phòng;
  - truy xuất: top-k 3, RRF k = 60, 20 ứng viên mỗi nhánh;
  - tắt: rewrite, ngưỡng tin cậy, ngữ cảnh người học;
  - không lịch sử chat.

## 6. Ngân sách Gemini (≤ 150, đếm bằng `llm_usage`)

| Việc | Dự kiến | Trần |
|---|---|---|
| B2 | 93 | 103 (93 + tối đa 10 lần thử lại; script dừng khi chạm `--max-calls`) |
| B3 | 10 | 10 |
| Dự phòng | — | 37, **không dùng** cho việc khác nếu chưa ghi vào đây |

Hết ngân sách thì dừng phần đang dùng LLM, ghi lại, không xin thêm.

## 7. Kết quả không có ý nghĩa thống kê

- Ghi nguyên số, CI và p, kèm câu "không có bằng chứng đủ mạnh để kết luận…".
- Không tìm thêm phân nhóm để "cứu" kết quả.
- Phân tích theo ngôn ngữ và loại truy vấn chỉ là **khám phá**, được dán nhãn như vậy.
