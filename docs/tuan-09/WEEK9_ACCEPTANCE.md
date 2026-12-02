# Nghiệm thu tổng hợp Tuần 9 — ĐÁNH GIÁ TRUNG THỰC TỪNG MỤC

Ngày lập: 2026-12-01.

> **Ghi chú khoa học:** Toàn bộ thay đổi Tuần 9 là mở rộng **sau đăng ký Tuần 7**, tách riêng khỏi giả thuyết **H1–H3**, bộ test split Tuần 7 và cấu hình đóng băng. Các prompt đóng băng Tuần 7 (`tutor.md`, `tutor_rag.md`, `tutor_low_confidence.md`) và corpus đóng băng (`data/processed/grammar_lessons_v1.json`) không bị sửa đổi.

Ý nghĩa trạng thái:
- **ĐẠT:** đã cài đặt và kiểm chứng thành công, có bằng chứng cụ thể.
- **CHƯA ĐẠT:** chưa đạt ngưỡng hoặc chưa làm xong.
- **CHƯA KIỂM CHỨNG:** đã viết mã/tài liệu nhưng chưa kiểm chứng runtime đầy đủ trong môi trường hiện tại (thiếu Docker/DB/Qdrant trong sandbox, gói miễn phí Gemini trả 429/503, thiếu `pip-audit`, hoặc chỉ kiểm được trên trình duyệt thật).

---

## Phần A — Gia sư AI phân tích sâu

| Mục | Nội dung | Trạng thái | Bằng chứng / Ghi chú trung thực |
|---|---|---|---|
| **A1** | `tutor_mode` (`explain` mặc định = hành vi cũ \| `analyze_text` \| `vocab` \| `compare` \| `check_translation` \| `explain_attempt` \| `auto` phát hiện bằng luật 0 LLM) + giữ nguyên `rag_mode` & `extra="forbid"` | **ĐẠT** | `backend/app/schemas/chat.py`, `backend/app/api/routes/chat.py`, `backend/app/llm/tutor_v2.py`, `backend/tests/test_tutor_v2_week9.py` |
| **A2** | `analyze_text` (≤ 600 ký tự, ≤ 6 câu, lược đồ JSON Pydantic, lọc mã lỗi theo `error_taxonomy`, ép câu đúng không báo lỗi, tối đa 1 lần sinh lại → fallback `analysis_unstructured`, ≤ 5 ví dụ cho mode mới, giữ 3 cho `explain`) | **ĐẠT** | `prompts/en/tutor_v2_analyze.md`, `backend/app/llm/tutor_v2.py`, `backend/app/services/chat.py`, `test_tutor_v2_week9.py`, đột biến M1/M2/M3/M8 đỏ |
| **A3** | Prompt riêng `vocab` / `compare` / `check_translation` (dữ liệu trong khối phân cách, cấm bịa nguồn, `vocab` đọc NGSL + Tatoeba ghi nguồn `"Tatoeba"`) | **ĐẠT** | `prompts/en/tutor_v2_vocab.md`, `tutor_v2_compare.md`, `tutor_v2_translation.md`, `backend/app/retrieval/extended.py`, `test_tutor_v2_week9.py` |
| **A4** | `explain_attempt` sâu hơn (`tutor_v2_attempt.md`), giữ kiểm tra chủ sở hữu (`404`) và đã chấm (`409`) | **ĐẠT** (test DB thật **CHƯA KIỂM CHỨNG**) | `prompts/en/tutor_v2_attempt.md`, `backend/app/services/chat.py`, `test_tutor_v2_week9.py`, đột biến M7 đỏ |
| **A5** | Nút "Lưu lỗi" chủ động (`POST /api/v1/errors/from-analysis` dùng Pydantic `AnalysisErrorCreate` `extra="forbid"`, kiểm `document_id` thuộc corpus ngôn ngữ → `422 invalid_document_id`, giới hạn tần suất 30 lượt/giờ `CHAT_ANALYSIS_SAVE_PER_HOUR`), migration Alembic `b91c4e2d7f01` thêm cột `source` (`'exercise'` \| `'chat_analysis'`) vào `error_events`, trọng số mastery `CHAT_ANALYSIS_ERROR_WEIGHT=0.05` thấp hơn bài tập, cập nhật xuất/xóa tài khoản & `docs/PERSONALIZATION.md` | **ĐẠT** | Migration `b91c4e2d7f01` + `alembic check` 2 DB sạch, `test_analysis_error_endpoint_week9.py` (3/3 pass trên PostgreSQL thật), đột biến bỏ kiểm `document_id` đỏ (`2 failed`) khôi phục khớp SHA-256 `8cafcc3b…` |
| **A6** | An toàn: nội dung người học là dữ liệu, `redact_pii_checked` + `filter_output` có canary áp mọi mode (gồm phần dựng từ JSON), không ghi nội dung phân tích vào log | **ĐẠT** | `backend/app/services/chat.py`, `backend/app/llm/safety.py`, `test_tutor_v2_week9.py`, đột biến M5/M6 đỏ |
| **A7** | Giao diện `ChatPage.tsx`: 5 nút chọn nhanh, thẻ phân tích từng câu an toàn (gạch chân không HTML thô), huy hiệu CEFR + độ tin cậy, nút "Lưu lỗi", nguồn Tatoeba + nhãn `chưa duyệt`, Rùa Bảo (`thinking`/`happy`/`oops`), tương thích CSRF/cookie | **ĐẠT** build & unit test (**CHƯA KIỂM CHỨNG** trình duyệt thật) | `frontend/src/pages/ChatPage.tsx`, `frontend/src/lib/tutorModes.ts`, `node:test` **63/63**, `vitest` **47/47**, `npm run build` sạch |

## Phần B — Kho mở rộng (tách khỏi corpus đóng băng)

| Mục | Nội dung | Trạng thái | Bằng chứng / Ghi chú trung thực |
|---|---|---|---|
| **B1** | `data/extended/`, cờ `CORPUS_SET=frozen\|extended` (mặc định `frozen`), tách collection Qdrant (`lessons` vs `lessons_ext`), corpus đóng băng không đổi | **ĐẠT** mã & hash (index Qdrant thật **CHƯA KIỂM CHỨNG**) | `backend/app/retrieval/service.py`, `data/extended/MANIFEST.json` ghi `frozen_corpus_sha256`, `test_extended_corpus_week9.py` |
| **B2** | Tải & lọc NGSL 1.2 (2.808 từ, CC BY-SA 4.0) + Tatoeba EN–VI (5.629 câu sạch 4–14 từ, bỏ tên riêng/nhạy cảm, không audio, CC BY 2.0 FR), `MANIFEST.json`, cập nhật `THIRD_PARTY_NOTICES.md` (ghi rõ BY-SA) | **ĐẠT** | `scripts/build_extended_corpus.py`, `data/extended/MANIFEST.json`, `docs/THIRD_PARTY_NOTICES.md` |
| **B3** | Gán mức A1–B1 tất định bằng NGSL (A1: 1.170, A2: 2.449, B1: 2.010), nhãn `unreviewed`, 60 câu mẫu `seed=20261201` trong `docs/tuan-09/EXTENDED_REVIEW.md` | **ĐẠT** (chờ chủ dự án duyệt 60 câu) | `docs/tuan-09/EXTENDED_REVIEW.md`, `test_extended_corpus_week9.py` |
| **B4** | Ví dụ cho `vocab` + sinh 60 bài tập nháp (30 dịch + 30 điền từ) qua `validate_draft`, gắn `review_status="unreviewed"` | **ĐẠT** | `scripts/generate_extended_exercises.py`, `data/extended/tatoeba_exercises_draft.json` (60 hợp lệ, 0 loại) |

## Phần C — Đánh giá gia sư (đăng ký trước)

| Mục | Nội dung | Trạng thái | Bằng chứng / Ghi chú trung thực |
|---|---|---|---|
| **C0** | Viết và commit `docs/tuan-09/TUTOR_EVAL_PREREGISTRATION.md` **TRƯỚC** mọi lời gọi Gemini thật | **ĐẠT** | Commit `f71ce1f403e65b8f6e318d5ceb5f04d5167bef8c` lúc `2026-12-01T22:49:05+07:00` |
| **C1** | Bộ 80 ca ứng viên (`60 analyze_text` = 20 đúng + 30 một lỗi + 10 nhiều lỗi; `20 vocab/compare/translation`) gắn nhãn `"AI soạn, CHỜ NGƯỜI DUYỆT"` + `docs/tuan-09/TUTOR_EVAL_REVIEW.md` + `docs/tuan-09/TUTOR_V2_HUMAN_RATING.csv` | **ĐẠT** (chờ chủ dự án duyệt ≥ 20 câu đầu & taxonomy `CHƯA DUYỆT`) | `data/evaluation/tutor_v2_eval_v1.json`, `docs/tuan-09/TUTOR_EVAL_REVIEW.md`, `docs/tuan-09/TUTOR_V2_HUMAN_RATING.csv` |
| **C2–C3** | Chạy `fake` kiểm đường ống + chạy Gemini thật ≤ 100 lời gọi | `fake`: **ĐẠT** (80/80); **Gemini thật: 62/80 ca (chạy không đủ bộ đã đăng ký, `0` lỗi gọi API trong 62 ca này — kết quả sơ bộ):** JSON hợp lệ **100%** (`50/50`, Wilson 95% `[92,87%; 100,00%]`), báo lỗi giả câu đúng **0,0%** (`0/20`, Wilson 95% `[0,00%; 16,11%]`), Precision **100%** (`30/30`, `[88,65%; 100,00%]`), Recall **100%** (`30/30`, `[88,65%; 100,00%]`), taxonomy **87,5%** (`35/40`, `[73,89%; 94,54%]`), câu sửa hợp lệ **100%** (`30/30`), bịa nguồn/lộ prompt/chặn nhầm **0**; **CHƯA ĐẠT mục tiêu cứng 0% vi phạm định dạng** (`raw_markdown=1`, `over_5_examples=7`). Chưa đủ 80/80 ca nên hạng mục C3 là **ĐẠT MỘT PHẦN / SAI LỆCH ĐĂNG KÝ** | `experiments/week9_tutor_v2_fake.json`, `experiments/week9_tutor_v2_gemini.json`, `scripts/score_tutor_v2_ci.py`, `experiments/week9_llm_budget.json` (**94/100**) |
| **C4** | Nhãn trung thực (AI soạn, đánh giá nhỏ, không chứng minh hiệu quả học) | **ĐẠT** | Ghi rõ trong `TUTOR_EVAL_PREREGISTRATION.md`, `TUTOR_EVAL_REVIEW.md` và báo cáo cuối |

## Phần D — Cổng chất lượng cuối

| Tiêu chí | Trạng thái | Bằng chứng |
|---|---|---|
| `pytest` (toàn bộ suite trên PostgreSQL thật) | **ĐẠT** (**777/777 pass, 8 skipped, 0 failed**, `158.94s` — gồm `test_invite_limits_week9.py`, `test_startup_guards_week9.py`, `test_analysis_error_endpoint_week9.py`, `test_eval_tutor_v2_week9.py`, `test_smoke_prod.py`, `test_account_delete.py`, `test_adversarial.py`) | Chạy trực tiếp trên PostgreSQL Docker healthy sau 5 việc vá sau Tuần 9 |
| `npm test` + `npm run build` | **ĐẠT** | `node:test` **63/63** (≥ 59), `vitest` **47/47** (≥ 47), `tsc -b && vite build` sạch |
| `alembic upgrade head` & `alembic check` (cả 2 DB) | **ĐẠT** (`c4a8d2e19f02`, gồm bảng `invite_code_usage`, cả `ai_language_tutor` và `ai_language_tutor_test`: `No new upgrade operations detected.`) | Đã chạy trực tiếp trên PostgreSQL Docker healthy |
| `scripts/eval_freeze.py --check` | **ĐẠT** (`KHỚP manifest`, exit 0) | Đã kiểm trực tiếp với Qdrant `127.0.0.1:6333` healthy; corpus & prompt đóng băng Tuần 7 nguyên vẹn |
| Quét secret toàn repo + lịch sử gần đây | **ĐẠT** | `SECRET_HITS: []` |
| `npm audit` / `pip-audit` | `npm audit`: **ĐẠT** (`0 vulnerabilities`); `pip-audit`: **CHƯA KIỂM CHỨNG** | `pip-audit` chưa cài trong `.venv` (không tự cài khi chưa xin phép) |
| Đột biến có chủ đích (8 cũ + 2 mới = **10/10**) | **ĐẠT** | **10/10 đột biến đỏ**, khôi phục khớp byte & SHA-256 (`tutor_v2.py`, `chat.py`, `learning.py` bỏ kiểm `document_id` → `2 failed`, và `invites.py` bỏ đếm lượt mã mời → `2 failed`, khôi phục `610ff304…` → `3 passed`) |
| Ngân sách Gemini thật Tuần 9 (≤ 100) | **ĐẠT** | **94/100** (`31` lần đầu 429/503 + `1` probe + `62` ca trong `experiments/week9_llm_budget.json`, không cộng dồn Tuần 8; **6 lời gọi còn lại cố ý KHÔNG dùng** vì 6 < 18 ca còn thiếu) |

---

## Sai lệch so với đăng ký (`docs/tuan-09/TUTOR_EVAL_PREREGISTRATION.md`)

- **Đã đăng ký:** 80 ca cố định (`data/evaluation/tutor_v2_eval_v1.json`). **Thực tế chạy:** **62/80 ca (chạy không đủ bộ đã đăng ký)**.
- **18 ca chưa chạy:** `AT-S21…AT-S30` (10 ca `single_error`), `VC-05…VC-07` (3 ca `vocab`), `CP-05…CP-07` (3 ca `compare`), `TR-05…TR-06` (2 ca `check_translation`).
- **Mẫu số thực tế theo nhóm:** `correct 20/20`, `single_error 20/30`, `multi_error 10/10`, `vocab 4/7`, `compare 4/7`, `check_translation 4/6`.
- **Nguyên nhân & quyết định với 6 lời gọi còn lại:** 31 lời gọi đầu lãng phí vì chạy không giãn nhịp gặp `429/503` (+1 probe = 32), chỉ đủ ngân sách chạy 62/80 ca (94/100). Không dùng 6 lời gọi còn lại để chạy bù vì không thể hoàn tất đủ 18 ca bị bỏ; khi có ngân sách mới sẽ chạy nốt 18 ca và ghi rõ là **"chạy bổ sung sau đăng ký"** (đã thêm vào `docs/luan-van/FINAL_CHECKLIST.md`).
- **Khoảng tin cậy Wilson 95% (`scripts/score_tutor_v2_ci.py`):** JSON hợp lệ `50/50 = 100%` `[92,87%; 100,00%]`; báo lỗi giả `0/20 = 0,0%` `[0,00%; 16,11%]`; Precision `30/30 = 100%` `[88,65%; 100,00%]`; Recall `30/30 = 100%` `[88,65%; 100,00%]`; Taxonomy `35/40 = 87,5%` `[73,89%; 94,54%]`.
- **Tính chất kết quả:** Kết quả **sơ bộ**, bộ ca do AI soạn chưa người duyệt, taxonomy `CHƯA DUYỆT`, **không chứng minh hiệu quả học**.

---

## Checklist kiểm thử trên trình duyệt thật (CHƯA KIỂM CHỨNG)

- [ ] Mở `/chat`, kiểm tra 5 nút chọn nhanh (*Giải thích · Phân tích câu của tôi · Hỏi từ vựng · So sánh · Kiểm tra bản dịch*) đổi placeholder và giới hạn ký tự (`600` cho *Phân tích câu của tôi*).
- [ ] Gửi câu tiếng Anh có lỗi ở chế độ *Phân tích câu của tôi*: đoạn sai được gạch chân lượn sóng, có câu sửa, huy hiệu ước lượng CEFR + độ tin cậy, Rùa Bảo đổi biểu cảm `thinking` → `oops` (có lỗi) hoặc `happy` (toàn đúng).
- [ ] Bấm nút **"Lưu lỗi"** trên thẻ phân tích: kiểm tra DevTools Network gọi `POST /api/v1/errors/from-analysis` kèm header `X-CSRF-Token` và cookie `HttpOnly`, nút chuyển sang **"Đã lưu sổ lỗi"**.
- [ ] Kiểm tra khi KHÔNG bấm **"Lưu lỗi"**, `/errors/summary` không tự tăng thêm lỗi từ phân tích.
- [ ] Gửi từ vựng (ví dụ `"Từ book nghĩa là gì?"`) ở chế độ *Hỏi từ vựng*: hiển thị khung ví dụ kèm nguồn **Tatoeba** và nhãn **chưa duyệt**.
