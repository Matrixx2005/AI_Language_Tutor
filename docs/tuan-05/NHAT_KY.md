# Nhật ký kiểm tra — Tuần 5 — Streamlit console, bài tập, chấm bài

Tách nguyên văn từ `docs/ENVIRONMENT_CHECK.md` (bản trước khi sắp xếp lại `docs/` theo tuần).

## Tuần 5 — Phần A: Streamlit console + bộ đánh giá v2 (2026-11-28)

Người dùng cho phép: cài streamlit và pandas; cài cloudflared (bản miễn phí, không tự chạy tunnel); tối đa 3 lời gọi Gemini; commit và push. Không sửa `.env`.

Bảng nghiệm thu: `docs/WEEK5A_ACCEPTANCE.md`.

### Claude đã chạy

- **Cài đặt:**
  - `pip install --dry-run`: 15 gói, tải khoảng 71 MB.
  - Đã cài `streamlit 1.67.0`, `pandas 3.1.1`; `pip check` sạch. Phiên bản ghim trong `streamlit_app/requirements.txt` (backend không phụ thuộc file này).
  - `winget install Cloudflare.cloudflared` → 2026.11.2. **Chưa chạy tunnel.**
- **Backend:**
  - Thêm `GET /api/v1/system/status` (nhà cung cấp LLM, RAG_MODE, các giới hạn, PostgreSQL/Qdrant; không có secret; có test).
  - `ChatMessageRead` trả thêm `invalid_citations`.
- **Streamlit:** `streamlit_app/` gồm `app.py` (cổng mã, điều hướng 7 trang), `api.py` (client httpx duy nhất), `logic.py` (hàm thuần), `ui.py`, `lab.py`, và 7 trang.
- **Kiểm chứng thật:**
  - Headless: `/_stcore/health` → `ok`, `/` → 200.
  - `AppTest` với uvicorn trên **DB test** (fake, hybrid, Qdrant và model thật): đăng ký → chat có 3 nguồn → Hệ thống → Retrieval Lab → Placement, Thí nghiệm, Corpus: 0 exception.
  - Lỗi thật đã sửa: trang Thí nghiệm lỗi `TypeError` (pandas 3 không cho nhân chuỗi với cột); đã thay `use_container_width` (lỗi thời) bằng `width="stretch"`.
  - Đã dọn DB test (0 user, 0 tin nhắn, 0 lượt placement); đã dừng các tiến trình 8012 và 8501.
- **Bộ đánh giá v2:**
  - `scripts/build_eval_v2.py` tạo `rag_queries_v2.json` (109 truy vấn: 30 v1 giữ nguyên + 79 mới) và `split_manifest_v2.json`. Split băm cố định, seed `rag-v2-2026-11-28`, gán trước khi đánh giá.
  - Validator v2 cùng 2 test mới.
  - Kết quả eval dev v2: xem `experiments/README.md` mục 3. Hybrid không hơn Dense, khác biệt không có ý nghĩa thống kê.
  - `--split test` bị từ chối (đã thử).
- **Gemini (2/3 lời gọi):** 0 dấu `*`, bản dịch trong ngoặc tròn, 0 ngoặc vuông ngoài trích dẫn, 0 trích dẫn sai.
- **Làm hỏng có chủ đích (5 chỗ, khôi phục xong đều `cmp` khớp):** bỏ cổng mã, cho đọc test split, bỏ escape, bật `unsafe_allow_html`, public mode không chặn Gemini → mỗi chỗ 1 failed.
  - Lần đầu, chỗ "bỏ escape" không áp dụng được do lỗi trích dẫn ký tự trong shell; đã chạy lại và test đỏ.
- **Kiểm tra cuối:**
  - `pytest` 412 passed, 5 skipped; `npm test` 21/21; build đạt.
  - Validator v1 và v2 đạt; `alembic check` không lệch trên cả hai DB.
  - Quét secret sạch (gồm `streamlit_app/`).

### Người dùng tự báo

- Chưa có báo cáo cho Tuần 5A.

### Chưa kiểm chứng

- Thao tác Streamlit trên trình duyệt thật: hiển thị, đếm ngược, cổng mã khi chia sẻ qua cloudflared.
- 79 truy vấn mới và nhóm none: **CHƯA DUYỆT BỞI NGƯỜI**; chưa có 30 truy vấn do người viết.
- Ngưỡng từ chối cho nhóm none: mới đo, chưa đặt.

## Tuần 5B — Bài tập, chấm bài, phân tích lỗi, cải tiến truy xuất (2026-11-28)

Người dùng cho phép: migration DB chính; tối đa 250 lời gọi Gemini; tải CEFR-J; commit (không push). Không sửa `.env`.

Bảng nghiệm thu: `docs/WEEK5B_ACCEPTANCE.md`. Số đo: `experiments/README.md` mục 4–5.

### Claude đã chạy

- **Commit riêng trước:** `d524de9` (start/stop scripts).
- **CEFR-J:** tải CSV (72 272 byte) vào `data/external/` (Git bỏ qua). `coverage_audit.py` → `docs/COVERAGE_AUDIT.md`: 106/136 mục A1–B1 khớp, 30 mục chưa phủ. Ánh xạ bằng luật từ khóa, gần đúng.
- **Migration `f5bf4a121058`:** thêm bảng `exercises`, `exercise_attempts`, `error_events` và cột `chat_messages.rag_low_confidence`.
  - DB test: upgrade → check → downgrade → upgrade → check, đều đạt.
  - **DB chính: upgrade + check**, không lệch.
- **Mã nguồn:**
  - Danh mục lỗi và cấu hình bài tập trong YAML.
  - Gói `app/exercises/` (chuẩn hóa, bộ kiểm tra, chấm, phân tích).
  - Các service bài tập; API `/exercises/*` và `/errors/summary`.
  - `app/retrieval/rewrite.py` và `confidence.py`; tùy chọn mới trong chat.
  - 5 prompt mới; script ngân sách LLM, sinh bài, đánh giá; 4 trang Streamlit.
- **Lỗi thật đã gặp và sửa:**
  - Script sinh bài dừng khi Gemini trả JSON sai schema ở 1 bài học → bắt lỗi theo từng bài học. Giữ nguyên schema để không mất cache của 18 lời gọi trước.
  - Đo độ trễ rewrite sai (tính cả thời gian chờ giới hạn tần suất) → sửa cách đo, chạy lại và ghi lại cả hai lần.
  - `RAG_MIN_CONFIDENCE=` (trống) làm backend không khởi động → chuỗi rỗng nay được hiểu là "tắt" (có test).
  - Luật lộ đáp án mcq tách từ sai ("an:") → sửa.
  - Phát hiện qua làm hỏng code: test không phủ trường hợp đáp án mcq xuất hiện hai lần → bổ sung test.
- **Kết quả chính:**
  - 119 bài validated / 160.
  - B1: rewrite không bật (p95 +2,4 s); ngưỡng tin cậy không bật (từ chối nhầm 51%).
  - Bộ chấm LLM: chính xác hai mức 0,974, chấp nhận nhầm 0.
  - Smoke test: 2/2.
- **Làm hỏng có chủ đích (8 chỗ, khôi phục xong đều `cmp` khớp):**

  | Chỗ làm hỏng | Kết quả |
  |---|---|
  | Lộ answer_key trong GET | 1 failed |
  | Bỏ owner check | 1 failed |
  | Đúng 1 đáp án mcq | lần đầu **0 failed** → thêm test → 1 failed |
  | error_type ngoài taxonomy | 3 failed |
  | Bỏ xóa dấu phân cách trong prompt chấm | 1 failed |
  | Đảo dấu hiệu số paired bootstrap | 1 failed |
  | AUC đảo chiều | 1 failed |
  | Không kẹp điểm theo verdict | 2 failed |
- **Kiểm tra cuối:**
  - `pytest` không mạng, không key: **517 passed, 7 skipped**; `npm test` 21/21; build đạt.
  - Validator dataset, eval v1 và v2, taxonomy + grading đều đạt; `alembic check` không lệch trên cả hai DB.
- **Gemini:** **119 lời gọi thật** (bảng trong `WEEK5B_ACCEPTANCE.md`).

### Người dùng tự báo

- Chưa có báo cáo cho Tuần 5B.

### Chưa kiểm chứng

- 4 trang Streamlit mới trên trình duyệt.
- Chưa người nào duyệt: bài tập (0/160), taxonomy, nhãn `grading_v1`, 79 truy vấn v2.
- Độ trễ rewrite với lời gọi 1 câu (dùng trong chat): chưa đo.

### Tuần 5B — rà soát và sửa lỗi sau nghiệm thu (2026-11-29)

**Claude đã chạy:**
- Thử thật 4 trang Streamlit mới với backend trên **DB test** (`LLM_PROVIDER=fake`, `EXERCISE_ADMIN_ENABLED=true`; tạm chép 15 bài tập validated từ DB chính sang, DB chính chỉ được đọc).
- **Lỗi thật đã sửa:**
  1. **Trang Duyệt bài tập bị sập** (`StreamlitDuplicateElementKey`) ngay khi danh sách có bài: ô sửa JSON và nút "Sửa và duyệt" cùng dùng key `edit_<id>`. Sửa bằng key riêng (`edits_json_` / `btn_<quyết định>_`). Thêm test hồi quy với danh sách giả; đưa key trùng cũ trở lại → test đỏ; khôi phục, `cmp` khớp. Test cũ không bắt được lỗi này vì trang bị ẩn khi chưa có mã truy cập.
  2. **Cờ `rag_low_confidence` không hiển thị** ở React và Streamlit. Đã thêm dòng thông báo ở cả hai.
  3. **Bộ đếm báo cáo sai:** bài trùng trong cùng lần chạy bị đếm vào `skipped_existing`. Nay đếm riêng vào `duplicates_in_run`. Thêm `test_generate_script.py` (FakeLLM, DB test, cache tạm): kiểm tra đếm trùng, bài hỏng được lưu kèm lý do, chạy lại không vi phạm UNIQUE, dry-run không gọi API, dừng khi hết `--max-calls`.
- **Không phải lỗi code:** container PostgreSQL/Qdrant đã dừng (Docker khởi động lại) nên backend báo 500. Đã chạy `docker compose up -d --wait`.
- **Sau khi sửa:**
  - Trang Bài tập: mcq chấm bằng quy tắc; bài dịch gặp lỗi AI → báo `llm_invalid_response`, bài làm vẫn được giữ.
  - Trang Lỗi của tôi: có nút "Chấm lại".
  - Trang Duyệt: 14 bài, bấm "Duyệt" ghi người duyệt và thời gian.
  - Trang Chất lượng: số liệu khớp báo cáo.
  - Không trang nào sập. Đã dọn DB test (0 dòng) và dừng tiến trình thử.
- **Kiểm tra cuối:**
  - `pytest` không mạng, không key: **520 passed, 7 skipped**; `npm test` 21/21; build đạt.
  - Các validator đạt; `alembic check` không lệch trên cả hai DB; quét secret sạch.
  - Không dùng thêm lời gọi Gemini nào (tổng tuần vẫn 119).

**Chưa kiểm chứng:** thao tác trên trình duyệt thật (AppTest chạy app trong tiến trình, không phải trình duyệt).
