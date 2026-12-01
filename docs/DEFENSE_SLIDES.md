# Slide bảo vệ đồ án tốt nghiệp (15 slide — 10–12 phút)

Mỗi slide gồm **Nội dung hiển thị ngắn gọn** và **Ghi chú người nói** để trình bày tự tin, trung thực số liệu.

---

### Slide 1 — Trang bìa
- **Tiêu đề:** AI Language Tutor — Hệ thống gia sư tiếng Anh A1–B1 cho người Việt ứng dụng RAG và cá nhân hóa học tập
- **Thông tin:** Sinh viên thực hiện · Giảng viên hướng dẫn · Khoa Khoa học Máy tính
- *Ghi chú:* Giới thiệu ngắn gọn trong 20 giây: đây là sản phẩm kết hợp nghiên cứu thực nghiệm RAG và một ứng dụng học tập hoàn chỉnh.

### Slide 2 — Bài toán và động lực
- Người học A1–B1 dùng LLM thuần hay gặp: trả lời không gắn bài học, khó kiểm chứng, vẫn trả lời khi vượt phạm vi.
- **Câu hỏi nghiên cứu:** Hybrid RAG (BM25 + BGE-M3 + RRF) có tốt hơn LLM-only và Dense RAG trong bài toán hỏi đáp tiếng Việt trên tài liệu ngữ pháp tiếng Anh?
- *Ghi chú:* Nhấn mạnh ngay bài toán xuyên ngôn ngữ (hỏi tiếng Việt, tài liệu tiếng Anh).

### Slide 3 — Phạm vi thực hiện (trung thực)
- **Đã hoàn thành:** 33 bài ngữ pháp A1–B1 (CC BY 4.0), 30 câu placement, 5 dạng bài tập, phân tích lỗi, Leitner 5 hộp, dashboard, gia sư RAG 3 chế độ, React UI + Streamlit Lab.
- **Ngoài phạm vi / đã cắt:** từ vựng, bài đọc, luyện nói, fine-tune LLM, pilot người dùng thật (chờ cổng gói trả phí).
- *Ghi chú:* Chủ động nêu rõ phạm vi để hội đồng thấy kế hoạch kiểm soát tốt, không phóng đại.

### Slide 4 — Kiến trúc tổng thể
- **Sơ đồ:** React (Vite/TS) → FastAPI → PostgreSQL 18 + Qdrant 1.20.2 + BGE-M3 (CPU) + Gemini Flash.
- **Luồng RAG:** Câu hỏi → Che PII → BM25 + Dense → RRF ($k=60$) → Ngữ cảnh phân cách → LLM → Lọc đầu ra → Kiểm tra trích dẫn `[n]`.
- Hạ cấp an toàn về `llm_only` khi Qdrant/model gặp sự cố.
- *Ghi chú:* Chỉ rõ các điểm chống lỗi: không bao giờ chết chat khi Qdrant tắt.

### Slide 5 — Thiết kế dữ liệu và mở rộng đa ngôn ngữ
- 14 bảng PostgreSQL (Alembic 7 migration); mọi bảng nội dung gắn `language_code` + cấu hình `languages/en.yaml`.
- Tách dữ liệu giả lập (`is_synthetic`), sổ `llm_usage` đếm hạn mức toàn hệ thống.
- *Ghi chú:* Giải thích vì sao không dùng enum CEFR cứng trong DB để sau này mở rộng sang ngôn ngữ khác.

### Slide 6 — Vòng học khép kín & Cá nhân hóa
- Placement (30 câu, chấm server) → `/exercises/next` v2 có lý do → 5 dạng bài tập → Phân tích lỗi theo taxonomy → Ôn tập Leitner (1/2/4/8/16 ngày) → Dashboard → Hỏi gia sư theo `attempt_id`.
- **Chốt an toàn:** đáp án chỉ hiện sau khi chấm; hệ thống chỉ *đề xuất* lên cấp; tham số tạm thời chưa hiệu chỉnh trên người thật.

### Slide 7 — Giao diện học tập & Nhân vật Rùa Bảo
- Thanh dọc 5 mục / tab đáy < 768 px; tương phản WCAG AA ≥ 4,5:1; nút ≥ 48 px.
- **Rùa Bảo nguyên bản:** 2D SVG nhẹ sau đăng nhập; 3D nhẹ ở trang đăng nhập (`three` tách chunk riêng, ≤ 6k tam giác, 15 draw call, tự rơi về 2D trên máy yếu, `dispose` + `forceContextLoss` khi rời trang).

### Slide 8 — Phương pháp thực nghiệm đăng ký trước
- **Đăng ký trước** (commit `3607836`) + **đóng băng cấu hình** (`eval_freeze.py`).
- Tách dev/test; test split (31 truy vấn: 28 có đáp án + 3 ngoài phạm vi) chạy đúng **1 lần**.
- Bootstrap 95% CI (2.000 lần), kiểm định cặp McNemar; không dùng LLM làm giám khảo.

### Slide 9 — Kết quả 1: Truy xuất trên tập test (chèn `fig1_retrieval_test.svg`)
- **Dense (BGE-M3):** R@1 = **0,89** · R@3 = **1,00** · MRR@10 = **0,934**.
- **Hybrid (RRF):** R@1 = 0,71 · R@3 = 0,93 · MRR@10 = 0,818.
- **BM25:** R@1 = 0,46 · R@3 = 0,57 · MRR@10 = 0,530 (riêng truy vấn tiếng Việt: R@3 = **0,31**).
- **Kết luận H1:** Không đủ bằng chứng Hybrid không kém Dense — BM25 kéo Hybrid xuống ở truy vấn tiếng Việt.

### Slide 10 — Kết quả 2: Câu trả lời gia sư (chèn `fig2_answers_test.svg`)
- Trích dẫn đúng bài vàng: Dense **0,93**, Hybrid **0,82**, LLM-only **0,00** ($p < 0,001$).
- Truy vấn ngoài bài học ($n = 3$): RAG từ chối đúng **6/6**; LLM-only trả lời như kiến thức thật **3/3**.
- **Phát hiện thực tế:** 19/93 câu bị cắt do trần 1024 token (tính cả token suy nghĩ) → đã tăng mặc định lên 2048 cho bản sau.

### Slide 11 — Kiểm thử đối kháng & Tải (chèn `fig3_load_chat_latency.svg`)
- **Đối kháng:** 16/16 lớp phòng thủ giữ được trên LLM giả; **9/10** đạt với Gemini thật (ca A03 được báo cáo nguyên văn).
- **Thử tải (5/10/20 người, CPU cá nhân):** 0 lỗi 5xx; nút thắt là BGE-M3 trên CPU (chat p50 0,72 → 3,54 s, RAM ~2,1 GB); tắt Qdrant → 60/60 hạ cấp an toàn.

### Slide 12 — An toàn, Bảo mật và Quyền riêng tư
- Truy cập chéo 404 cho mọi route; tiêu đề bảo mật (CSP, nosniff, X-Frame-Options); 0 lỗ hổng `pip-audit`/`npm audit`.
- Tuần 8 bổ sung: lọc rò rỉ system prompt đầu ra (R2), che email/SĐT trước khi gửi LLM (R3), người dùng tự xuất dữ liệu & tự xóa tài khoản (R9), script xóa dữ liệu pilot 30 ngày.
- **Cổng bắt buộc trước pilot:** chuyển gói Gemini trả phí, chỉ chạy với người lớn ≥ 18 tuổi.

### Slide 13 — Demo trực tiếp (theo `docs/DEMO_SCRIPT.md`)
- Trình chiếu trực tiếp trên React (`http://localhost:5173`): Đăng nhập (Rùa Bảo 3D) → Bài tập có lý do → Hỏi gia sư về bài làm + trích dẫn `[n]` → Tiến bộ (ghi rõ tài khoản demo giả lập) → Xóa tài khoản.
- *Dự phòng:* dùng `.\start.bat -Fake` nếu hết hạn mức Gemini.

### Slide 14 — Hạn chế và Bài học
- Corpus 33 bài nhỏ; bộ truy vấn do AI soạn chưa có giáo viên duyệt; chưa có điểm người học thật.
- **Bài học nghiên cứu:** không mặc định "Hybrid luôn hơn Dense" khi truy vấn và tài liệu khác ngôn ngữ; luôn đăng ký trước và giữ tính bất biến của test split.

### Slide 15 — Kết luận & Hướng phát triển
- **Kết luận:** hệ thống hoàn chỉnh vòng học, có kiểm thử tự động chặt chẽ và thực nghiệm trung thực.
- **Hướng phát triển:** mở rộng corpus có chuyên gia duyệt, thử Hybrid có trọng số trên dữ liệu mới, chạy pilot 5–10 người lớn trên gói trả phí, triển khai HTTPS + cookie `HttpOnly` + Redis.
- **Cảm ơn hội đồng — Mời đặt câu hỏi.**
