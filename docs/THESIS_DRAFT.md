# BẢN NHÁP LUẬN VĂN TỐT NGHIỆP — AI LANGUAGE TUTOR

**Đề tài:** Xây dựng hệ thống gia sư tiếng Anh trình độ A1–B1 cho người Việt kết hợp Retrieval-Augmented Generation (RAG) và cá nhân hóa học tập.

> *Ghi chú soạn thảo:* Mọi số liệu trong bản nháp này lấy trực tiếp từ thực nghiệm đã đóng băng (`docs/EVALUATION_REPORT.md`, thư mục `experiments/`). Các vị trí `[CẦN TRÍCH DẪN: …]` được tổng hợp tại `docs/REFERENCES_TODO.md`; tuyệt đối không tự bịa tác giả hay năm xuất bản.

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

---

## Chương 4. Thực nghiệm và đánh giá

### 4.1. Thiết lập thực nghiệm đăng ký trước
Toàn bộ tiêu chí đánh giá và giả thuyết được đăng ký trước tại commit `3607836` (`docs/EVAL_PREREGISTRATION.md`), cấu hình đóng băng với mã băm manifest `ffa4e9e8…` (`python scripts/eval_freeze.py --check` vẫn khớp sau khi chạy). Thí nghiệm chạy trên CPU (Intel Core Ultra 7 155H), BGE-M3 trên CPU, Qdrant cục bộ, Gemini `gemini-3.5-flash-lite`, tổng cộng **103 lời gọi Gemini thật** (93 cho B2 + 10 cho B3). Tập test gồm 31 truy vấn (28 có đáp án + 3 ngoài phạm vi) chạy đúng một lần.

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
- **Đánh giá thủ công mù (`docs/HUMAN_RATING.csv`):** `[ĐIỀN ĐIỂM SAU KHI CHỦ DỰ ÁN CHẤM 30 CÂU VÀ CHẠY eval_answers.py --score-rating]`.

### 4.4. Kiểm thử đối kháng, thử tải và bảo mật (B3–B5)
- **Đối kháng:** Trên 19 ca LLM giả, 16/16 lớp phòng thủ giữ vững; ở Tuần 8 đã bổ sung bộ lọc đầu ra (chặn rò rỉ prompt/canary và hướng dẫn nguy hiểm) cùng che PII trước khi gửi LLM. Trên 10 ca Gemini thật, 9/10 ca chặn được; ca thất bại A03 (mô hình nói sai rằng bài học chưa có `a/an`) được ghi nhận nguyên văn.
- **Thử tải (LLM giả, máy cá nhân, `docs/figures/fig3_load_chat_latency.svg`):** Ở 5 / 10 / 20 người dùng đồng thời, hệ thống ghi nhận **0 lỗi 5xx**; nút thắt là bước nhúng BGE-M3 trên CPU (p50 chat tăng từ 720 ms lên 1.473 ms và 3.538 ms; RAM backend ~2,1 GB). Khi tắt Qdrant ở mức 10 người, 60/60 lượt chat hạ cấp an toàn về `llm_only`.
- **Mô phỏng cá nhân hóa (`scripts/simulate_learners.py`):** Dữ liệu giả lập cho thấy hiệu quả phụ thuộc mạnh vào giả định (v2 thắng rõ khi chủ đề yếu nằm trong cấp hiện tại nhưng thua chọn ngẫu nhiên khi chủ đề yếu nằm ở cấp khác); không dùng làm bằng chứng hiệu quả học tập thật.

### 4.5. Hạn chế của nghiên cứu
1. Corpus chỉ gồm 33 bài ngữ pháp (mỗi bài 1 chunk), bài toán truy xuất dễ hơn môi trường thực tế nhiều nghìn đoạn văn.
2. Bộ truy vấn đánh giá v2 do AI hỗ trợ soạn và chưa có giáo viên tiếng Anh độc lập duyệt lại; cỡ mẫu nhóm ngoài phạm vi nhỏ ($n = 3$).
3. Chưa có người học thật tham gia pilot (yêu cầu chuyển sang gói LLM trả phí theo `docs/PRIVACY_NOTES.md`).
4. Thử tải chạy trên máy cá nhân CPU không đại diện hoàn toàn cho máy chủ triển khai thực tế.

---

## Chương 5. Kết luận và hướng phát triển

Đồ án đã hoàn thành việc xây dựng hệ thống AI Language Tutor với vòng học khép kín, bộ kiểm thử tự động chặt chẽ và thực nghiệm RAG đăng ký trước. Kết quả thực nghiệm cho thấy RAG cải thiện rõ rệt khả năng trích dẫn căn cứ bài học và nhận biết câu hỏi ngoài phạm vi so với `llm_only`, đồng thời chỉ ra một phát hiện thực tế quan trọng: trong bối cảnh truy vấn tiếng Việt trên tài liệu tiếng Anh, nhánh BM25 kém hiệu quả đã kéo Hybrid RRF xuống thấp hơn Dense thuần (BGE-M3).

Hướng phát triển tiếp theo bao gồm: (1) mở rộng corpus và bộ truy vấn có chuyên gia ngôn ngữ duyệt để kiểm chứng cấu hình Hybrid có trọng số hoặc bỏ BM25 với truy vấn tiếng Việt trên dữ liệu mới; (2) chuyển sang gói LLM trả phí và tiến hành thử nghiệm pilot 5–10 người học trưởng thành theo `docs/PILOT_PLAN.md`; và (3) triển khai thực tế với Redis cho giới hạn tần suất đa tiến trình khi mở rộng quy mô người dùng.
