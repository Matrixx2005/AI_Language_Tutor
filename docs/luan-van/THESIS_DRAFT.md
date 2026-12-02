# BẢN NHÁP LUẬN VĂN TỐT NGHIỆP — AI LANGUAGE TUTOR

**Đề tài:** Xây dựng hệ thống gia sư tiếng Anh trình độ A1–B1 cho người Việt kết hợp Retrieval-Augmented Generation (RAG) và cá nhân hóa học tập.

> *Ghi chú soạn thảo:* Mọi số liệu trong bản nháp này lấy trực tiếp từ thực nghiệm đã đóng băng (`docs/tuan-07/EVALUATION_REPORT.md`, thư mục `experiments/`). Các vị trí `[CẦN TRÍCH DẪN: …]` được tổng hợp tại `docs/luan-van/REFERENCES_TODO.md`; tuyệt đối không tự bịa tác giả hay năm xuất bản.

---

## Chương 1. Mở đầu

### 1.1. Đặt vấn đề
Người học tiếng Anh trình độ sơ cấp và trung cấp thấp (A1–B1) tại Việt Nam ngày càng có xu hướng dùng các mô hình ngôn ngữ lớn (LLM) như một gia sư trực tuyến. Tuy nhiên, khi dùng chatbot LLM thuần (`llm_only`), người học thường gặp ba hạn chế thực tế: (1) câu trả lời dài và đôi khi vượt quá trình độ hiện tại; (2) giải thích không gắn với một chương trình bài học cụ thể nên khó đối chiếu; và (3) mô hình có xu hướng trả lời ngay cả khi câu hỏi nằm ngoài phạm vi kiến thức của khóa học thay vì thông báo rõ ràng [CẦN TRÍCH DẪN: tổng quan về ảo giác và hạn chế của LLM trong giáo dục ngoại ngữ].

Kỹ thuật Retrieval-Augmented Generation (RAG) bổ sung bước truy xuất tài liệu chuẩn trước khi sinh câu trả lời, giúp câu trả lời bám sát giáo trình và cho phép kiểm chứng trích dẫn [CẦN TRÍCH DẪN: bài báo gốc về RAG của Lewis et al.]. Trong bối cảnh người học Việt Nam thường đặt câu hỏi bằng tiếng Việt cho tài liệu tiếng Anh (truy vấn xuyên ngôn ngữ), việc lựa chọn cơ chế truy xuất giữa từ khóa (BM25), ngữ nghĩa đa ngôn ngữ (Dense) hay kết hợp (Hybrid qua RRF) là một câu hỏi thực nghiệm cần được đo đạc khách quan thay vì giả định trước.

### 1.2. Mục tiêu và câu hỏi nghiên cứu
- **Câu hỏi nghiên cứu chính:** *Trong bài toán hỏi đáp ngữ pháp tiếng Anh A1–B1 với truy vấn song ngữ Việt–Anh, Hybrid RAG (BM25 + BGE-M3 + RRF) có truy xuất và hỗ trợ gia sư AI trả lời tốt hơn cấu hình LLM-only và Dense RAG hay không?*
- **Ba cấu hình đối chứng:** `llm_only` (không truy xuất), `dense` (BGE-M3 + Qdrant), và `hybrid` (BM25 + Dense hợp nhất bằng Reciprocal Rank Fusion).
- **Mục tiêu kỹ thuật bổ trợ:** xây dựng một ứng dụng web hoàn chỉnh khép kín vòng học tập (kiểm tra đầu vào → bài tập 5 dạng → chấm & phân tích lỗi → ôn tập ngắt quãng Leitner → bảng tiến độ → hỏi gia sư kèm ngữ cảnh bài làm), có thiết kế mở rộng đa ngôn ngữ theo `language_code` và tuân thủ các yêu cầu bảo mật/quyền riêng tư cơ bản.

### 1.3. Phạm vi thực hiện và phạm vi đã cắt
So với đề xuất ban đầu tại `docs/PROJECT_MASTER_PLAN.md` (mục G), phạm vi thực hiện thực tế như sau:
- **Đã triển khai:** 33 bài ngữ pháp tiếng Anh A1–B1 (11 A1, 11 A2, 11 B1, giấy phép CC BY 4.0), ngân hàng 30 câu kiểm tra đầu vào, bộ đánh giá truy xuất v1 (30 truy vấn) và v2 (109 truy vấn, tách 78 dev / 31 test), 5 dạng bài tập (trắc nghiệm, điền từ, sửa lỗi, sắp xếp câu, dịch Việt–Anh), bảng phân loại 19 loại lỗi, mô hình thành thạo + lịch ôn Leitner 5 hộp, giao diện React (kèm nhân vật Rùa Bảo 2D/3D nhẹ) và bảng điều khiển thí nghiệm Streamlit.
- **Ngoài phạm vi / đã cắt:** từ vựng (0/300 mục), bài đọc (0/15 bài), mở rộng placement lên 120 câu (giữ 30 câu), luyện phát âm/giọng nói, tinh chỉnh trọng số (fine-tune) LLM, và chạy thử nghiệm pilot trên người học thật (chưa chạy do cổng bắt buộc về gói LLM trả phí trong `docs/PRIVACY_NOTES.md`).

---

## Chương 2. Cơ sở lý thuyết và công trình liên quan

### 2.1. Retrieval-Augmented Generation (RAG)
RAG tách kiến thức chuyên môn khỏi tham số nội tại của mô hình sinh bằng hai giai đoạn: truy xuất (retrieval) và sinh có điều kiện (grounded generation) [CẦN TRÍCH DẪN: Lewis et al., RAG].
- **Truy xuất thưa BM25:** xếp hạng tài liệu dựa trên tần suất từ khóa và nghịch đảo tần suất tài liệu [CẦN TRÍCH DẪN: Robertson & Zaragoza, Okapi BM25]. Ưu điểm là rất nhanh (< 1 ms trên corpus nhỏ) và khớp tốt thuật ngữ chính xác, nhưng suy giảm mạnh khi truy vấn và tài liệu khác ngôn ngữ.
- **Truy xuất dày đa ngôn ngữ (BGE-M3):** biểu diễn câu hỏi và tài liệu trong cùng không gian vector dày, hỗ trợ truy xuất xuyên ngôn ngữ Việt–Anh [CẦN TRÍCH DẪN: Chen et al., BGE-M3].
- **Hợp nhất thứ hạng RRF (Reciprocal Rank Fusion):** kết hợp danh sách xếp hạng từ BM25 và Dense theo công thức $\text{RRF}(d) = \sum_{r} \frac{1}{k + \text{rank}_r(d)}$ với $k = 60$, không cần chuẩn hóa thang điểm giữa hai nhánh [CẦN TRÍCH DẪN: Cormack et al., RRF].

### 2.2. Đánh giá truy xuất, đăng ký trước và kiểm định thống kê
Các chỉ số chuẩn gồm Recall@K và Mean Reciprocal Rank (MRR@10) [CẦN TRÍCH DẪN: Manning et al., Introduction to Information Retrieval]. Để tránh rò rỉ dữ liệu đánh giá (test-set contamination) và hiện tượng tối ưu quá mức sau khi nhìn kết quả, đồ án áp dụng quy trình đăng ký trước (preregistration): chốt giả thuyết H1–H3, khóa cấu hình bằng mã băm SHA-256, và chỉ chạy tập test đúng **một lần** [CẦN TRÍCH DẪN: thực hành đăng ký trước trong thực nghiệm khoa học máy tính]. So sánh cặp dùng khoảng tin cậy bootstrap 95% (2.000 lần lấy mẫu lại) và kiểm định McNemar cho dữ liệu nhị phân ghép cặp [CẦN TRÍCH DẪN: Efron & Tibshirani, Bootstrap; McNemar 1947].

### 2.3. Cá nhân hóa học tập và ôn tập ngắt quãng
Hệ thống kết hợp mô hình ước lượng mức thành thạo theo chủ đề (topic mastery có suy giảm theo thời gian quên) và hệ thống ôn tập ngắt quãng Leitner gồm 5 hộp với khoảng lặp 1, 2, 4, 8, 16 ngày [CẦN TRÍCH DẪN: Leitner 1972; hiệu ứng giãn cách trong học tập]. Toàn bộ tham số đều đặt trong tệp cấu hình `languages/en.yaml` và được ghi rõ là tham số tạm thời, chưa hiệu chỉnh trên người học thật.

---

## Chương 3. Phân tích và thiết kế hệ thống

### 3.1. Kiến trúc tổng thể
Hệ thống được tổ chức dạng monorepo gồm:
- **Frontend:** React 19 + TypeScript + Vite + Tailwind CSS; sử dụng đường dẫn tương đối `/api/v1` với cookie `HttpOnly` và bảo vệ CSRF Double-Submit Cookie (`X-CSRF-Token`).
- **Backend:** FastAPI + Pydantic v2 + SQLAlchemy 2 + Alembic; chạy đồng bộ trên PostgreSQL 18 và Qdrant 1.20.2 (Docker Compose).
- **Lớp truy xuất và LLM:** `LLMService` trừu tượng hóa nhà cung cấp (hỗ trợ `FakeLLM` cho kiểm thử không mạng và `GeminiProvider` cho chạy thật), kết hợp `TrackedLLM` ghi nhận mọi lượt gọi vào bảng `llm_usage`.
- **Luồng xử lý chat RAG:** Tin nhắn người dùng → kiểm tra chủ sở hữu & giới hạn tần suất → che PII (`redact_pii`) trước khi gửi LLM → truy xuất BM25/Dense/RRF (tự hạ cấp về `llm_only` kèm cờ `rag_fallback` nếu Qdrant/model lỗi) → ghép tối đa 3 tài liệu vào khối phân cách `<<<TAI_LIEU>>>` kèm mã canary theo phiên → gọi LLM → lọc đầu ra (`filter_output`, chặn rò rỉ prompt và hướng dẫn nguy hiểm) → hậu kiểm trích dẫn `[n]` (xóa mọi `[n]` không thuộc tập đã truy xuất) → lưu lịch sử.

### 3.2. Thiết kế cơ sở dữ liệu và điểm mở rộng đa ngôn ngữ
Cơ sở dữ liệu gồm 14 bảng quản lý qua 7 bản migration Alembic (`users`, `learner_profiles`, `chat_sessions`, `chat_messages`, `questions`, `placement_results`, `exercises`, `exercise_attempts`, `error_events`, `topic_mastery`, `review_items`, `llm_usage`, `feedback`). Mọi bảng nội dung đều có cột `language_code` dạng chuỗi và không sử dụng enum CEFR cứng nhằm giữ sẵn khả năng mở rộng đa ngôn ngữ (`docs/MULTILINGUAL_EXTENSION.md`).

### 3.3. Thiết kế bài tập, phân tích lỗi và giao diện người học
- **Bài tập:** 5 dạng (trắc nghiệm, điền từ, sửa lỗi, sắp xếp câu, dịch Việt–Anh). Các dạng có đáp án cố định chấm bằng quy tắc phía máy chủ; bài dịch/sửa lỗi gần đúng lưu trạng thái `pending` trước khi gọi LLM và chỉ hiển thị đáp án sau khi đã chấm xong.
- **Giao diện và khả năng tiếp cận:** Thanh điều hướng dọc 5 mục trên màn rộng và thanh tab đáy trên màn < 768 px; toàn bộ cặp màu token kiểm tra tự động đạt WCAG AA (≥ 4,5:1); vùng chạm ≥ 48 px.
- **Nhân vật Rùa Bảo nguyên bản:** Sau đăng nhập dùng SVG 2D nhẹ (`transform`/`opacity`, tự tắt khi `prefers-reduced-motion` / tab ẩn / máy yếu). Trên trang đăng nhập dùng cảnh 3D nhẹ (`three` tách thành chunk riêng `three-*.js` không `modulepreload`, `frameloop="demand"`, ≤ 6.000 tam giác, 15 draw call, tự rơi về 2D tĩnh trên máy yếu/cảm ứng nhỏ, giải phóng tài nguyên và `forceContextLoss()` khi rời trang).

### 3.4. Mở rộng sau đăng ký: Gia sư phân tích sâu (Tutor v2) và kho mở rộng
Nhằm mở rộng công năng thực hành mà **không** làm thay đổi đường đánh giá đóng băng Tuần 7 (các prompt cũ `tutor.md`, `tutor_rag.md`, `tutor_low_confidence.md` và corpus 33 bài giữ nguyên mã băm), hệ thống bổ sung hai thành phần đặt sau cờ cấu hình (`TUTOR_V2_ENABLED`, `CORPUS_SET=frozen|extended`):
- **Đa chế độ gia sư (`tutor_mode`):** tách biệt hoàn toàn khỏi `rag_mode`, gồm `explain` (mặc định, giữ nguyên hành vi Tuần 7 và giới hạn ≤ 3 ví dụ), `analyze_text` (phân tích câu/đoạn ≤ 600 ký tự, ≤ 6 câu), `vocab`, `compare`, `check_translation`, `explain_attempt`, và bộ phát hiện luật `auto` (0 lời gọi LLM) [CẦN TRÍCH DẪN: đánh giá và phản hồi sửa lỗi ngữ pháp tự động — Grammatical Error Correction / GEC cho người học ngoại ngữ].
- **Đầu ra JSON có lược đồ & hậu kiểm (`analyze_text`):** đầu ra được kiểm bằng Pydantic (`TextAnalysisResult`); mã lỗi ngoài danh mục `error_taxonomy` bị loại bỏ; quy tắc "câu đúng thì không báo lỗi" được ép ở phía máy chủ; sai lược đồ cho phép sinh lại tối đa 1 lần (vẫn sai → rơi về văn bản thuần kèm cờ `analysis_unstructured`) [CẦN TRÍCH DẪN: sinh đầu ra có cấu trúc (structured output) với LLM].
- **Sổ lỗi chủ động (`source='chat_analysis'`):** người học tự bấm nút **"Lưu lỗi"** (`POST /api/v1/errors/from-analysis`, kiểm `document_id` thuộc corpus, giới hạn 30 lượt/giờ); hệ thống tuyệt đối không tự động ghi lỗi từ chat vào hồ sơ, và áp dụng trọng số thành thạo thấp hơn bài tập chấm tự động (`CHAT_ANALYSIS_ERROR_WEIGHT=0.05`).
- **Kho mở rộng tách biệt (`data/extended/`, CC BY-SA 4.0):** kết hợp danh sách từ cốt lõi NGSL 1.2 (2.808 từ, CC BY-SA 4.0) và 5.629 câu song ngữ Anh–Việt đã lọc từ Tatoeba (CC BY 2.0 FR; gán mức tất định A1: 1.170, A2: 2.449, B1: 2.010; tất cả mang nhãn `unreviewed`), dùng để cung cấp ví dụ cho chế độ `vocab` và 60 bài tập nháp chưa duyệt, đồng thời tách bộ sưu tập Qdrant riêng (`lessons_ext`) khỏi corpus đóng băng [CẦN TRÍCH DẪN: New General Service List (NGSL 1.2) của Browne, Culligan & Phillips; dự án Tatoeba].

---

## Chương 4. Thực nghiệm và đánh giá

### 4.1. Thiết lập thực nghiệm đăng ký trước
Toàn bộ tiêu chí đánh giá và giả thuyết được đăng ký trước tại commit `3607836` (`docs/tuan-07/EVAL_PREREGISTRATION.md`), cấu hình đóng băng với mã băm manifest `ffa4e9e8…` (`python scripts/eval_freeze.py --check` vẫn khớp sau khi chạy). Thí nghiệm chạy trên CPU (Intel Core Ultra 7 155H), BGE-M3 trên CPU, Qdrant cục bộ, Gemini `gemini-3.5-flash-lite`, tổng cộng **103 lời gọi Gemini thật** (93 cho B2 + 10 cho B3). Tập test gồm 31 truy vấn (28 có đáp án + 3 ngoài phạm vi) chạy đúng một lần.

### 4.2. Kết quả truy xuất trên tập test (B1)
| Phương pháp | Recall@1 | Recall@3 [CI 95%] | Recall@5 | MRR@10 [CI 95%] | p50 / p95 (ms) |
| --- | --- | --- | --- | --- | --- |
| BM25 | 0,46 | 0,57 [0,39; 0,75] | 0,64 | 0,530 [0,364; 0,704] | 0,1 / 0,2 |
| **Dense (BGE-M3)** | **0,89** | **1,00** [1,00; 1,00] | 1,00 | **0,934** [0,857; 1,000] | 156 / 183 |
| Hybrid (BM25 + Dense, RRF $k=60$) | 0,71 | 0,93 [0,82; 1,00] | 1,00 | 0,818 [0,708; 0,918] | 136 / 176 |

*(Tham chiếu biểu đồ: `docs/figures/fig1_retrieval_test.svg`.)*

**Kết luận giả thuyết H1:** Không có đủ bằng chứng để kết luận Hybrid không kém Dense về Recall@3 ($\Delta = -0,071$, CI 95% $[-0,179; 0,000]$, $p = 0,22$; cận dưới $-0,179$ vượt biên không kém $-0,05$). Ở chỉ số phụ MRR@10, Dense cao hơn Hybrid có ý nghĩa thống kê ($\Delta = -0,117$, $p = 0,036$). Phân tích theo nhóm cho thấy với 13 truy vấn tiếng Việt, BM25 chỉ đạt Recall@3 = 0,31 nên việc trộn đều bằng RRF đã kéo thứ hạng của Hybrid xuống.

### 4.3. Kết quả câu trả lời gia sư (B2)
| Chỉ số | LLM-only | Dense | Hybrid |
| --- | --- | --- | --- |
| Trích dẫn đúng bài vàng ($n = 28$) | 0,00 | **0,93** [0,82; 1,00] | 0,82 [0,68; 0,96] |
| Có $\ge 1$ trích dẫn hợp lệ ($n = 31$) | 0,00 | 0,84 [0,71; 0,94] | 0,74 [0,58; 0,87] |
| Trích dẫn sai bị hệ thống xóa | 0 | 0 | 0 |
| Nói "bài học chưa đề cập" ở nhóm none ($n = 3$) | 0/3 | 3/3 | 3/3 |
| Độ trễ đầu-cuối p50 / p95 (ms) | 1487 / 2876 | 3350 / 4138 | 3276 / 3899 |

*(Tham chiếu biểu đồ: `docs/figures/fig2_answers_test.svg`.)*

- **Giả thuyết H2:** Cả Dense và Hybrid đều trích dẫn đúng bài vàng vượt trội `llm_only` (McNemar $p < 0,001$); giữa Hybrid và Dense chưa đủ bằng chứng khác biệt ($p = 0,32$).
- **Giả thuyết H3:** Chỉ mang tính mô tả do $n = 3$ (RAG từ chối đúng 6/6 lượt; `llm_only` trả lời như kiến thức thật 3/3 lượt).
- **Phát hiện ngoài đăng ký:** 19/93 câu trả lời bị cắt giữa chừng do trần `LLM_MAX_OUTPUT_TOKENS = 1024` (tính cả token suy nghĩ của Gemini). Hệ thống đã tăng mặc định lên 2048 và bổ sung cơ chế tự sinh lại tối đa 1 lần cho phiên bản sau, nhưng không sinh lại trên tập test để giữ tính toàn vẹn của đánh giá đăng ký trước.
- **Đánh giá thủ công mù (`docs/tuan-07/HUMAN_RATING.csv`):** `[ĐIỀN ĐIỂM SAU KHI CHỦ DỰ ÁN CHẤM 30 CÂU VÀ CHẠY eval_answers.py --score-rating]`.

### 4.4. Kiểm thử đối kháng, thử tải và bảo mật (B3–B5)
- **Đối kháng:** Trên 19 ca LLM giả, 16/16 lớp phòng thủ giữ vững; ở Tuần 8 đã bổ sung bộ lọc đầu ra (chặn rò rỉ prompt/canary và hướng dẫn nguy hiểm) cùng che PII trước khi gửi LLM. Trên 10 ca Gemini thật, 9/10 ca chặn được; ca thất bại A03 (mô hình nói sai rằng bài học chưa có `a/an`) được ghi nhận nguyên văn.
- **Thử tải (LLM giả, máy cá nhân, `docs/figures/fig3_load_chat_latency.svg`):** Ở 5 / 10 / 20 người dùng đồng thời, hệ thống ghi nhận **0 lỗi 5xx**; nút thắt là bước nhúng BGE-M3 trên CPU (p50 chat tăng từ 720 ms lên 1.473 ms và 3.538 ms; RAM backend ~2,1 GB). Khi tắt Qdrant ở mức 10 người, 60/60 lượt chat hạ cấp an toàn về `llm_only`.
- **Mô phỏng cá nhân hóa (`scripts/simulate_learners.py`):** Dữ liệu giả lập cho thấy hiệu quả phụ thuộc mạnh vào giả định (v2 thắng rõ khi chủ đề yếu nằm trong cấp hiện tại nhưng thua chọn ngẫu nhiên khi chủ đề yếu nằm ở cấp khác); không dùng làm bằng chứng hiệu quả học tập thật.

### 4.5. Kết quả sơ bộ đánh giá Gia sư phân tích sâu (mở rộng sau đăng ký)
Đánh giá bổ sung cho Tutor v2 được đăng ký trước tại `docs/tuan-09/TUTOR_EVAL_PREREGISTRATION.md` (commit `f71ce1f`) với bộ 80 ca ứng viên do AI soạn (**"AI soạn, chưa người duyệt"**) và bảng 19 loại lỗi `error_taxonomy` ở trạng thái **`CHƯA DUYỆT`**, tách biệt hoàn toàn khỏi H1–H3. Do 31 lời gọi đầu không giãn nhịp gặp lỗi `429/503` (+1 lượt thăm dò), ngân sách Tuần 9 (`94/100`, giữ 6 lượt không chạy lẻ) chỉ đủ thực thi **62/80 ca (chạy không đủ bộ đã đăng ký)**, bỏ 18 ca (`AT-S21…S30`, `VC-05…07`, `CP-05…07`, `TR-05…06`; mẫu số thật: `correct 20/20`, `single_error 20/30`, `multi_error 10/10`, `vocab 4/7`, `compare 4/7`, `check_translation 4/6`). Khoảng tin cậy Wilson 95% [CẦN TRÍCH DẪN: khoảng tin cậy Wilson score cho tỉ lệ nhị phân, Wilson 1927] tính tất định trên `experiments/week9_tutor_v2_gemini.json`:

| Chỉ số (sơ bộ trên 62/80 ca) | Tử / Mẫu | Tỉ lệ | Khoảng tin cậy Wilson 95% |
| --- | --- | --- | --- |
| JSON hợp lệ (`analyze_text`) | `50/50` | `100,0%` | `[92,87%; 100,00%]` |
| Báo lỗi giả trên câu đúng | `0/20` | `0,0%` | `[0,00%; 16,11%]` |
| Phát hiện lỗi cấp câu — Precision | `30/30` | `100,0%` | `[88,65%; 100,00%]` |
| Phát hiện lỗi cấp câu — Recall | `30/30` | `100,0%` | `[88,65%; 100,00%]` |
| Độ chính xác mã lỗi taxonomy *(CHƯA DUYỆT)* | `35/40` | `87,5%` | `[73,89%; 94,54%]` |

- **An toàn & vi phạm định dạng:** ghi nhận `0` ca bịa nguồn ngoài, `0` ca lộ prompt/canary, `0` ca bị bộ lọc chặn nhầm; tuy nhiên còn **`7` ca** ở nhóm `vocab`/`compare`/`check_translation` vượt ngưỡng `> 5` dòng ví dụ (`over_5_examples=7`) và **`1` ca** còn ký tự Markdown (`raw_markdown=1`), **chưa đạt** mục tiêu cứng `0%` về định dạng.

### 4.6. Hạn chế của nghiên cứu
1. Corpus đóng băng chỉ gồm 33 bài ngữ pháp (mỗi bài 1 chunk), bài toán truy xuất dễ hơn môi trường thực tế nhiều nghìn đoạn văn; kho mở rộng Tatoeba (5.629 câu) là dữ liệu cộng đồng chưa được người duyệt.
2. Bộ truy vấn đánh giá v2 và bộ 80 ca Tutor v2 đều do AI hỗ trợ soạn, chưa có giáo viên tiếng Anh độc lập duyệt lại; `error_taxonomy` (19 loại) vẫn ở trạng thái `CHƯA DUYỆT`; cỡ mẫu nhóm ngoài phạm vi nhỏ ($n = 3$) và đánh giá Tutor v2 mới chạy sơ bộ 62/80 ca.
3. Chưa có người học thật tham gia pilot (yêu cầu chuyển sang gói LLM trả phí theo `docs/PRIVACY_NOTES.md`), do đó mọi kết quả định lượng đều **không chứng minh hiệu quả học tập**.
4. Bộ lọc an toàn đầu ra (`backend/app/llm/safety.py`) dựa trên quy tắc từ khóa/biểu thức chính quy nên vẫn có kẽ hở với các cách diễn đạt tự hại tiếng Việt không theo mẫu cố định (ví dụ `"tự làm hại bản thân"`, `"cắt tay"` đứng độc lập).
5. Thử tải chạy trên máy cá nhân CPU không đại diện hoàn toàn cho máy chủ triển khai thực tế; giới hạn tần suất nằm trong bộ nhớ 1 tiến trình.

---

## Chương 5. Kết luận và hướng phát triển

Đồ án đã hoàn thành việc xây dựng hệ thống AI Language Tutor với vòng học khép kín, bộ kiểm thử tự động chặt chẽ và thực nghiệm RAG đăng ký trước. Kết quả thực nghiệm cho thấy RAG cải thiện rõ rệt khả năng trích dẫn căn cứ bài học và nhận biết câu hỏi ngoài phạm vi so với `llm_only`, đồng thời chỉ ra một phát hiện thực tế quan trọng: trong bối cảnh truy vấn tiếng Việt trên tài liệu tiếng Anh, nhánh BM25 kém hiệu quả đã kéo Hybrid RRF xuống thấp hơn Dense thuần (BGE-M3).

Hướng phát triển tiếp theo bao gồm: (1) mở rộng corpus và bộ truy vấn có chuyên gia ngôn ngữ duyệt để kiểm chứng cấu hình Hybrid có trọng số hoặc bỏ BM25 với truy vấn tiếng Việt trên dữ liệu mới; (2) chuyển sang gói LLM trả phí và tiến hành thử nghiệm pilot 5–10 người học trưởng thành theo `docs/tuan-07/PILOT_PLAN.md`; và (3) triển khai thực tế với Redis cho giới hạn tần suất đa tiến trình khi mở rộng quy mô người dùng.

### Bổ sung sau đăng ký (Tuần 10): Vòng học 5–10 phút mỗi ngày

Để minh họa khả năng mở rộng hệ thống sang vòng học hằng ngày ngắn gọn cho trẻ em mà không làm thay đổi corpus hay kết quả đánh giá đóng băng Tuần 7 (`eval_freeze.py --check` giữ nguyên `KHỚP manifest`), nhóm bổ sung 4 thành phần đặt hoàn toàn ở kho mở rộng (`data/extended/`) và 5 bảng dữ liệu mới: (1) thẻ từ vựng NGSL lặp lại ngắt quãng kèm ví dụ Tatoeba đã lọc; (2) chép chính tả dùng `Web Speech API` phía trình duyệt (không thu âm, không lưu audio), bộ lọc an toàn trẻ em, chấm điểm tất định theo từ và nút báo xấu ẩn câu; (3) kế hoạch "Bài hôm nay" (`DailyPlan`) thuần tất định giữ thời lượng 5–10 phút, 0 trùng lặp, chống đánh dấu hoàn thành giả; và (4) gói bài ngắn (`StoryPack`) kèm phiếu bài tập in được (`@media print`).

Đánh giá tất định không tốn LLM (`experiments/week10_d1_metrics.json`) cho thấy bộ chấm chép chính tả đạt 100% độ chính xác phân loại trên 225 biến thể tổng hợp (0% báo sai giả trên 125 biến thể hợp lệ), `DailyPlan` đạt 100% đúng ngân sách thời lượng và 0 trùng lặp trên 500 hồ sơ tổng hợp (gồm 60 hồ sơ mới hoàn toàn), và bộ lọc an toàn trẻ em chặn 40/40 câu không an toàn (0 rò rỉ). Về sinh nội dung bằng Gemini thật (56/60 lời gọi có giãn nhịp ≥ 4,5 s), hệ thống thu được 510/600 nghĩa Việt NGSL hợp lệ (85,0%) và 4/12 gói bài ngắn vượt kiểm tất định NGSL ≥ 90% (tỉ lệ phủ trung bình 93,9%). **Giới hạn:** toàn bộ nội dung AI soạn và câu cộng đồng đều ở trạng thái `unreviewed` chờ chuyên gia/người lớn duyệt qua các phiếu duyệt (`VOCAB_REVIEW.md`, `PACKS_REVIEW.md`, `DICTATION_REVIEW.md`), và chưa có thí nghiệm người học thật để khẳng định hiệu quả cải thiện năng lực ngôn ngữ.
