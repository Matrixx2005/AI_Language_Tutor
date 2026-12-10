# Kịch bản demo 10 phút (cập nhật Tuần 8 — giao diện React)

Mục tiêu: cho thấy vòng học khép kín — **kiểm tra đầu vào → bài tập có lý do → chấm → hỏi gia sư về chính bài làm → lịch ôn → tiến bộ** — cùng câu trả lời có trích dẫn (RAG) và các chốt an toàn (không lộ đáp án, không xem dữ liệu người khác, hạn mức LLM, xóa tài khoản).

Bản trước (Tuần 6A) chạy trên Streamlit + Swagger. Từ Tuần 7A, React có đủ luồng, kể cả nút **"Hỏi gia sư về bài này"**, nên React là giao diện demo chính. Streamlit chỉ dùng cho phần **Retrieval Lab** và **Hệ thống**.

> Dữ liệu trên trang Tiến bộ của tài khoản demo là **GIẢ LẬP** (tạo bởi `scripts/seed_demo.py`, gắn `users.is_synthetic = true`). Khi trình bày phải nói rõ điều này; không trình bày như số liệu người dùng thật.

## Chuẩn bị (trước buổi demo, ~5 phút)

```powershell
.\start.bat -Streamlit                            # PostgreSQL + Qdrant + backend :8000 + React :5173 + Streamlit :8501
                                                  # thêm -Fake nếu không muốn dùng Gemini
$env:SEED_DEMO_EMAIL = "demo@example.com"; $env:SEED_DEMO_PASSWORD = "<mật khẩu tự đặt>"
python scripts/seed_demo.py --target main         # CHỈ khi chủ dự án đồng ý ghi dữ liệu giả lập vào DB chính
```

- Kiểm tra `.env`:
  - `RAG_MODE=hybrid` hoặc `dense`, và index đã nạp (`python scripts/index_corpus.py`);
  - `LLM_MAX_OUTPUT_TOKENS=2048` (1024 làm câu trả lời RAG bị cắt).
- Hỏi một câu RAG trước khi bắt đầu: lần đầu mất 10–15 giây để tải BGE-M3.
- Mặc định `seed_demo.py` ghi vào **DB test**. Demo trên DB chính cần `--target main`; xóa sau buổi demo bằng `python scripts/seed_demo.py --target main --cleanup` (script từ chối xóa tài khoản không phải giả lập).
- Ước tính lời gọi Gemini cho cả kịch bản: **≤ 5** (1 chấm bài dịch + 2 câu hỏi gia sư + dự phòng). Xem Streamlit → **Hệ thống** → "Lời gọi LLM thật hôm nay" trước khi bắt đầu.
- Chuẩn bị sẵn một tài khoản **mới** cho phần 1–5 và tài khoản demo đã seed cho phần 6.

## Kịch bản (React, http://localhost:5173)

| Phút | Trang | Thao tác | Điều cần nói |
|---|---|---|---|
| 0:00–0:45 | Đăng ký / Đăng nhập | Đăng ký tài khoản mới (bắt buộc chọn **Người lớn** hoặc **Bé**), đăng nhập | Mật khẩu băm Argon2id; mỗi người chỉ thấy dữ liệu của mình (truy cập chéo → 404, có test cho mọi route). |
| 0:45–2:00 | Xem thêm → **Kiểm tra đầu vào** | Làm **đủ 30 câu** (thiếu câu thì nút Nộp bị khóa; nên làm sẵn một phần trước buổi demo), nộp, bấm **"Dùng trình độ này"** | Chấm phía máy chủ, không dùng AI. Ngưỡng xếp trình độ là tạm thời. Câu sai làm mức thành thạo ban đầu của chủ đề đó thấp hơn (0,2 thay vì 0,3). |
| 2:00–3:30 | **Bài tập** | Đọc dòng **"Vì sao có bài này?"** → làm **sai** một bài trắc nghiệm (phím 1–4, Enter) | `/exercises/next` v2 trả lý do (ôn đến hạn / chủ đề yếu / chủ đề mới / luyện thêm). Đáp án chỉ hiện **sau khi** chấm xong. Rùa Bảo đổi biểu cảm theo kết quả. |
| 3:30–4:30 | **Bài tập** | Làm một bài dịch (AI chấm) | Bài làm được lưu `pending` trước khi gọi LLM. Nếu AI lỗi: "đang chờ chấm", tự thử lại tối đa 3 lần, không lộ đáp án. |
| 4:30–6:00 | **Bài tập** → **"Hỏi gia sư về bài này"** (từ bài trắc nghiệm sai) | Gửi câu hỏi gợi sẵn | Gia sư nhận đề, câu trả lời của người học, đáp án và bài học nguồn. Bài làm nằm trong khối phân cách (chống prompt injection). Bài chưa chấm → 409. |
| 6:00–7:00 | **Gia sư AI** | Hỏi "Khi nào dùng thì hiện tại hoàn thành?"; chỉ các nguồn [n]; bấm 👍 | Trích dẫn được kiểm tra: [n] không có trong tài liệu truy xuất bị xóa. Qdrant lỗi → tự hạ cấp về `llm_only`, có ghi chú. |
| 7:00–7:45 | **Ôn tập** | Mở trang: bài vừa sai **chưa** đến hạn (hạn 00:00 ngày mai giờ VN) | Leitner 5 hộp, 1/2/4/8/16 ngày; tối đa 15 bài/ngày. |
| 7:45–9:00 | **Tiến bộ** (tài khoản demo đã seed) | Chỉ chuỗi ngày, hoạt động 14 ngày, thành thạo, lỗi hay gặp; mở bảng thay thế của biểu đồ | **Dữ liệu giả lập.** Độ chính xác và sao chỉ tính lần làm đầu. Đề xuất lên cấp chỉ là đề xuất, người học tự bấm. |
| 9:00–9:30 | **Lỗi của tôi** | Chỉ một loại lỗi, bấm "Luyện lại loại lỗi này" | Phân loại theo bảng lỗi `docs/ERROR_TAXONOMY.md`. |
| 9:30–10:00 | Xem thêm → **Xóa tài khoản** (tài khoản mới) | Nhập mật khẩu, xác nhận | Xóa toàn bộ dữ liệu học tập; chỉ giữ sổ `llm_usage` đã bỏ liên kết người dùng để đếm hạn mức. Token cũ không dùng được nữa. |

**Phần phụ (nếu được hỏi về nghiên cứu):** Streamlit → **Retrieval Lab**: chạy song song BM25 / Dense / Hybrid với một truy vấn tiếng Việt và một truy vấn tiếng Anh. Cho thấy BM25 gần như không tìm được bài tiếng Anh cho câu hỏi tiếng Việt, giải thích vì sao Hybrid không hơn Dense trên test (`docs/tuan-07/EVALUATION_REPORT.md`).

## Câu hỏi hay gặp khi bảo vệ — trả lời trung thực

- **"Hybrid có tốt hơn Dense không?"** Không có bằng chứng. Trên test split (chạy một lần, đăng ký trước), Dense đạt Recall@3 = 1,00 và MRR 0,93, Hybrid đạt 0,93 và 0,82. Corpus nhỏ (33 bài) và bộ truy vấn do AI soạn, chưa có người duyệt.
- **"RAG có giúp gì so với LLM-only không?"** RAG trích dẫn đúng bài vàng 82–93% câu hỏi. Với 3 câu hỏi ngoài bài học, RAG nói "bài học chưa đề cập" 6/6 lần, LLM-only trả lời như kiến thức thật 3/3 lần (n nhỏ, chỉ mô tả).
- **"Cá nhân hóa có giúp học tốt hơn không?"** Chưa có dữ liệu người học thật. Mô phỏng (giả lập) cho kết quả **trái chiều tùy giả định** (`experiments/README.md` mục 6).
- **"Tham số lấy ở đâu?"** Chọn tạm thời, ghi trong `languages/en.yaml` và `docs/PERSONALIZATION.md`; chưa hiệu chỉnh.
- **"Dashboard này là người dùng thật à?"** Không — tài khoản demo là giả lập (`is_synthetic = true`).
- **"Bị prompt injection thì sao?"** 9/10 ca đối kháng với Gemini thật bị chặn. Ca thất bại (A03) và các lỗ hổng còn lại ghi ở `docs/KNOWN_RISKS.md`.

## Nếu có sự cố

| Triệu chứng | Xử lý |
|---|---|
| Chat/chấm bài trả `429 service_busy` | Hết hạn mức ngày hoặc phút; chạy lại `.\start.bat -Fake` và nói rõ đang dùng LLM giả lập |
| Trang báo không kết nối được backend | `.\stop.bat` rồi `.\start.bat`; kiểm tra `docker compose ps` |
| Câu trả lời có ghi chú "Không truy xuất được tài liệu" | Qdrant chưa chạy hoặc chưa nạp index: `docker compose up -d --wait`, `python scripts/index_corpus.py` |
| Câu trả lời bị đánh dấu "có thể bị cắt" | `LLM_MAX_OUTPUT_TOKENS` trong `.env` còn 1024; đặt 2048 rồi khởi động lại backend |
| Trang Tiến bộ trống | Chưa chạy `seed_demo.py` trên đúng DB (`--target main`) |
