# Khung báo cáo luận văn tốt nghiệp — AI Language Tutor

Đề tài: **Xây dựng hệ thống gia sư tiếng Anh A1–B1 cho người Việt kết hợp Retrieval-Augmented Generation (RAG) và cá nhân hóa học tập.**

> **Nguyên tắc viết báo cáo:** mọi con số đều lấy trực tiếp từ `docs/EVALUATION_REPORT.md` và `experiments/`. Không kết luận vượt quá bằng chứng; nêu rõ phần phạm vi đã cắt (`docs/PROJECT_MASTER_PLAN.md` mục J) và các hạn chế khoa học.

---

## Chương 1. Mở đầu
1. **Đặt vấn đề:** người học tiếng Anh trình độ A1–B1 tại Việt Nam thường gặp khó khăn khi dùng chatbot LLM thuần: trả lời dài, đôi khi lệch trình độ, không gắn với chương trình bài học và không từ chối khi hỏi ngoài phạm vi tài liệu.
2. **Mục tiêu & câu hỏi nghiên cứu:**
   - Câu hỏi chính: *Hybrid RAG (BM25 + BGE-M3 + RRF) có truy xuất và hỗ trợ gia sư AI trả lời tốt hơn LLM-only và Dense RAG hay không?*
   - Ba cấu hình đối chứng: `llm_only`, `dense`, `hybrid`.
   - Mục tiêu kỹ thuật phụ: xây dựng vòng học khép kín (placement → bài tập 5 dạng → chấm & phân tích lỗi → ôn tập Leitner → dashboard → gia sư có ngữ cảnh).
3. **Phạm vi thực hiện và phạm vi đã cắt:**
   - **Đã làm:** 33 bài ngữ pháp A1–B1 (11/11/11, CC BY 4.0), 30 câu placement, 109 truy vấn đánh giá v2, 5 dạng bài tập, mô hình người học + Leitner, giao diện React (kèm nhân vật Rùa Bảo 2D/3D nhẹ) và Streamlit console.
   - **Ngoài phạm vi / đã cắt so với đề xuất ban đầu:** từ vựng (0/300), bài đọc (0/15), mở rộng placement lên 120 câu (giữ 30 câu), luyện phát âm, fine-tune LLM, ngôn ngữ khác tiếng Anh (chỉ thiết kế sẵn điểm mở rộng `language_code`).
4. **Đóng góp chính của đồ án.**

## Chương 2. Cơ sở lý thuyết và công trình liên quan
1. **Retrieval-Augmented Generation (RAG):** truy xuất thưa (BM25), truy xuất dày (mô hình nhúng đa ngôn ngữ BGE-M3), hợp nhất thứ hạng Reciprocal Rank Fusion (RRF, $k = 60$), kiểm tra trích dẫn hậu kiểm.
2. **Đánh giá truy xuất & sinh câu trả lời:** Recall@K, MRR@10, khoảng tin cậy bootstrap 95%, kiểm định cặp McNemar, đăng ký trước (preregistration) và tách tập dev/test dùng một lần.
3. **Cá nhân hóa học tập:** ước lượng mức thành thạo theo chủ đề (topic mastery kèm hệ số quên) và ôn tập ngắt quãng Leitner 5 hộp (1/2/4/8/16 ngày). *(Ghi rõ: tham số tạm thời, chưa hiệu chỉnh trên người học thật.)*

## Chương 3. Phân tích và thiết kế hệ thống
1. **Kiến trúc tổng thể** (tham chiếu `docs/ARCHITECTURE.md`):
   - Monorepo: React 19 + TypeScript + Vite + Tailwind / FastAPI + SQLAlchemy + Alembic / PostgreSQL 18 / Qdrant 1.20.2 (Docker Compose).
   - Luồng RAG: Câu hỏi → che PII (`redact_pii`) → BM25 + Dense (BGE-M3/Qdrant) → RRF → ghép ngữ cảnh trong khối phân cách → Gemini Flash → lọc đầu ra (`filter_output`) → kiểm tra trích dẫn `[n]` → lưu lịch sử.
   - Hạ cấp an toàn: Qdrant lỗi → tự chuyển `llm_only` kèm cờ `rag_fallback`.
2. **Thiết kế cơ sở dữ liệu** (tham chiếu `docs/DATABASE_DESIGN.md`): 12 bảng + bảng `feedback` và `llm_usage`; mọi bảng nội dung có `language_code` (điểm mở rộng đa ngôn ngữ trong `docs/MULTILINGUAL_EXTENSION.md`).
3. **Thiết kế bài tập, phân tích lỗi và cá nhân hóa** (`docs/ERROR_TAXONOMY.md`, `docs/PERSONALIZATION.md`):
   - 5 dạng bài tập (MCQ, điền từ, sửa lỗi, sắp xếp câu, dịch Việt–Anh); quy tắc chấm trước, LLM chấm sau; lưu `pending` trước khi gọi AI.
   - Chính sách chọn bài `/exercises/next` v2 kèm lý do tiếng Việt; Leitner 5 hộp tối đa 15 bài/ngày.
4. **Thiết kế giao diện & khả năng tiếp cận** (`docs/UI_NAV.md`, `docs/MASCOT.md`):
   - Thanh dọc 5 mục chính / tab đáy < 768 px; tương phản WCAG AA ≥ 4,5:1; nút ≥ 48 px.
   - Nhân vật Rùa Bảo nguyên bản: 2D SVG nhẹ sau đăng nhập; 3D nhẹ (`three` tách chunk riêng, `frameloop="demand"`, ≤ 6.000 tam giác, 15 draw call, tự rơi về 2D trên máy yếu/giảm chuyển động, `dispose` + `forceContextLoss` khi rời trang).
5. **An toàn và quyền riêng tư** (`docs/PRIVACY_NOTES.md`, `docs/KNOWN_RISKS.md`):
   - JWT + Argon2id, kiểm tra chủ sở hữu 404 cho mọi route, giới hạn tần suất phút/ngày/toàn hệ thống, tiêu đề bảo mật (CSP, nosniff, X-Frame-Options), che PII trước khi gửi LLM, lọc rò rỉ prompt đầu ra, xuất dữ liệu JSON và tự xóa tài khoản (`POST /api/v1/account/delete`).

## Chương 4. Thực nghiệm và đánh giá
*(Lấy nguyên số liệu thật từ `docs/EVALUATION_REPORT.md` và chèn 3 hình SVG từ `docs/figures/`)*

1. **Thiết lập thực nghiệm & đăng ký trước:**
   - Đăng ký trước tại commit `3607836`, manifest đóng băng `ffa4e9e8…`, test split (31 truy vấn: 28 có đáp án + 3 ngoài phạm vi) chạy đúng **1 lần**.
   - Phần cứng: CPU (Core Ultra 7 155H), BGE-M3 trên CPU, Gemini `gemini-3.5-flash-lite`, tổng 103 lời gọi thật.
2. **Kết quả truy xuất trên tập test (Bảng 1, Hình 1):**
   - BM25: R@1 = 0,46 · R@3 = 0,57 · MRR@10 = 0,530.
   - **Dense (BGE-M3):** R@1 = **0,89** · R@3 = **1,00** [1,00; 1,00] · MRR@10 = **0,934** [0,857; 1,000].
   - **Hybrid (RRF k=60):** R@1 = 0,71 · R@3 = 0,93 [0,82; 1,00] · MRR@10 = 0,818 [0,708; 0,918].
   - **Kết luận H1:** Không đủ bằng chứng Hybrid không kém Dense ($\Delta = -0,071$, $p = 0,22$; cận dưới $-0,179$ vượt biên $-0,05$). Nguyên nhân phân tích được: BM25 đạt R@3 = 0,31 với truy vấn tiếng Việt trên tài liệu tiếng Anh nên kéo Hybrid xuống khi trộn RRF đều trọng số.
3. **Kết quả câu trả lời gia sư (Bảng 3–4, Hình 2):**
   - Trích dẫn đúng bài vàng: Dense **0,93**, Hybrid **0,82**, LLM-only **0,00** (McNemar $p < 0,001$ so với LLM-only; không đủ bằng chứng khác biệt giữa Hybrid và Dense, $p = 0,32$).
   - Truy vấn ngoài bài học ($n = 3$, chỉ mô tả): RAG từ chối đúng 6/6, LLM-only trả lời như kiến thức thật 3/3.
   - **Phát hiện ngoài đăng ký:** 19/93 câu bị cắt do trần `LLM_MAX_OUTPUT_TOKENS = 1024` (tính cả token suy nghĩ); đã tăng mặc định lên 2048 cho phiên bản sau, không sinh lại trên test split.
   - **Chấm thủ công mù (`docs/HUMAN_RATING.csv`):** *(điền kết quả sau khi chạy `eval_answers.py --score-rating`)*.
4. **Kiểm thử đối kháng, tải và bảo mật:**
   - Đối kháng: 16/16 lớp phòng thủ giữ được trên LLM giả; 9/10 ca đạt với Gemini thật (trình bày nguyên văn ca thất bại A03); Tuần 8 đã bổ sung bộ lọc rò rỉ prompt và che PII.
   - Thử tải (LLM giả, máy cá nhân, Hình 3): 5/10/20 người dùng đồng thời — **0 lỗi 5xx**, nút thắt là nhúng BGE-M3 trên CPU (p50 chat 0,72 → 1,47 → 3,54 s), RAM backend ~2,1 GB; tắt Qdrant: 60/60 lượt hạ cấp an toàn.
   - Mô phỏng chính sách chọn bài (`scripts/simulate_learners.py`): nhấn mạnh đây là **giả lập**, kết quả trái chiều tùy giả định.
5. **Hạn chế bắt buộc nêu:** corpus 33 bài nhỏ, bộ truy vấn do AI soạn chưa có chuyên gia duyệt, $n$ nhỏ ở nhóm none ($n = 3$), chưa chạy pilot với người học thật (cổng bắt buộc: gói Gemini trả phí).

## Chương 5. Kết luận và hướng phát triển
1. **Kết luận:** trả lời trực tiếp câu hỏi nghiên cứu (RAG vượt trội LLM-only về căn cứ trích dẫn và nhận biết ngoài phạm vi; trên tập test xuyên ngôn ngữ Việt–Anh hiện tại, Dense không kém thậm chí nhỉnh hơn Hybrid).
2. **Hướng phát triển:** mở rộng corpus + bộ đánh giá có giáo viên duyệt; thử Hybrid có trọng số / tắt BM25 cho truy vấn tiếng Việt trên dữ liệu mới; chuyển sang gói LLM trả phí và chạy pilot 5–10 người lớn (`docs/PILOT_PLAN.md`); triển khai HTTPS + cookie `HttpOnly` + Redis khi mở rộng nhiều worker.
