# PROJECT MASTER PLAN — AI Language Tutor

Phiên bản: 0.4 · Cập nhật: 2026-12-01 (bảng lộ trình và mục J). Bản 0.3: nghiệm thu Tuần 1, 2026-11-18.
Bản đầy đủ có bình luận: tài liệu Claude Doc "AI Language Tutor — Master Plan & Hướng dẫn từng buổi".

## A. Tóm tắt và mục tiêu nghiên cứu

Hệ thống gia sư tiếng Anh A1–B1 cho người Việt (website, giao diện tiếng Việt).

**Câu hỏi nghiên cứu:** Hybrid RAG (BM25 + BGE-M3 + RRF) có truy xuất và trả lời tốt hơn LLM-only và Dense RAG hay không?

- Ba cấu hình so sánh: LLM-only, LLM + Dense, LLM + Hybrid.
- Thước đo: Recall@K, MRR, factual correctness, faithfulness, citation accuracy, latency.
- Không kết luận trước khi có số liệu thật. Tách tập dev (tối ưu) và test (báo cáo, chạy một lần).
- Cá nhân hóa (mastery score + spaced repetition) là phần phụ, chưa claim hiệu quả học tập.

## B. Kiến trúc

Monorepo: React + TypeScript + Vite + Tailwind / FastAPI + Pydantic + SQLAlchemy + Alembic / PostgreSQL / Qdrant / Docker Compose.

Luồng RAG: Query → BM25 + Dense (bật/tắt độc lập) → RRF → chọn ngữ cảnh → prompt → Gemini Flash → câu trả lời + trích dẫn.

| Thành phần | Rủi ro cần kiểm tra thật | Kết quả kiểm tra Tuần 1 |
| --- | --- | --- |
| Gemini Flash | Model ID/SDK đổi; hạn mức gói miễn phí. Model ID đặt trong `.env`. | Chưa kiểm tra SDK, model ID hoặc gọi dịch vụ. |
| BGE-M3 | Nặng; PyTorch trên Windows + Python 3.13; chạy CPU, không CUDA. | `pip install --dry-run torch sentence-transformers` tìm được bản tương thích Python 3.13; chưa cài, chưa tải model, chưa kiểm tra runtime/hiệu năng. |
| BM25 | Truy vấn tiếng Việt vs tài liệu tiếng Anh. | `rank_bm25` giải quyết được bằng dry-run; chất lượng retrieval chưa đo. |
| Qdrant | Chạy local bằng Docker. | `qdrant-client` giải quyết được bằng dry-run; Docker/Compose chưa có nên chưa chạy Qdrant. |
| FastAPI/Pydantic | Tương thích và kiểm thử trong môi trường dự án. | Chưa cài trong `.venv`; có mặt ở Python hệ thống nhưng chưa dùng làm bằng chứng tương thích của venv. |

Kết quả dry-run chỉ xác nhận package resolver tìm được bản phân phối, không xác nhận import/runtime, hiệu năng hay chất lượng. Chi tiết môi trường được ghi tại `docs/ENVIRONMENT_CHECK.md`.

## C. Phạm vi

- **MVP:** auth, placement test, AI Tutor (LLM-only rồi RAG + trích dẫn), bài tập + chấm + phân tích lỗi, mastery + lịch ôn + gợi ý, dashboard, thí nghiệm so sánh.
- **Mở rộng (nếu dư thời gian):** Scenario Conversation, reranking.
- **Ngoài phạm vi:** luyện giọng nói, fine-tune LLM, ngôn ngữ khác tiếng Anh.

## D. Nghiên cứu và thực nghiệm

Baseline: LLM-only, Dense RAG. Đề xuất: Hybrid. Ablation: bật/tắt sparse/dense, đổi top-k. Cấu hình, phiên bản model, truy vấn và kết quả lưu trong `experiments/`.

## E. Lộ trình 8 tuần và nghiệm thu

| Tuần | Nội dung | Nghiệm thu | Trạng thái |
| --- | --- | --- | --- |
| 1 | Thiết kế, repo, môi trường, dataset v1, bộ đánh giá nháp | Repo chạy được; schema DB có `language_code`; ≥ 15 bài ngữ pháp đủ metadata; 30 truy vấn đánh giá nháp | Hoàn thành (2026-11-18): đạt 6/6 tiêu chí nghiệm thu; ERD đã duyệt; 15 bài chốt CC BY 4.0; bộ đánh giá đã rà soát (`docs/tuan-01/EVALUATION_REVIEW.md`); 9 test pass, validator 0 lỗi. Git khởi tạo cuối Tuần 1; Docker chuyển sang điều kiện của Tuần 2. |
| 2 | Auth, REST API, PostgreSQL, giao diện nền | Đăng ký/đăng nhập từ UI; có test API | Hoàn thành (nghiệm thu 2026-11-21): đạt 5/5 tiêu chí. PostgreSQL 18 (Docker), migration đầu tiên, JWT + Argon2id, frontend React; 86 test pass, build pass; README đã thử trên bản sạch; luồng giao diện do người dùng tự kiểm chứng. Hoãn sang Tuần 3: test frontend (vitest), httpx → httpx2. Chi tiết: `docs/ENVIRONMENT_CHECK.md` |
| 3 | Gemini, chat API, placement test | Chat LLM-only lưu lịch sử; placement ra A1–B1 | Hoàn thành: `docs/tuan-03/WEEK3_ACCEPTANCE.md` |
| 4 | RAG | 3 chế độ truy xuất; trích dẫn đúng tài liệu đã truy xuất; test retrieval | Hoàn thành: `docs/tuan-04/WEEK4_ACCEPTANCE.md`; corpus mở rộng lên 33 bài |
| 5 | Bài tập, phân tích lỗi | Sinh → validate → làm → chấm → giải thích → lưu lỗi | Hoàn thành: 5A Streamlit console + bộ đánh giá v2; 5B bài tập, chấm, lỗi (`docs/tuan-05/WEEK5_ACCEPTANCE.md`) |
| 6 | Cá nhân hóa, dashboard, E2E | MVP chạy liền mạch | Hoàn thành: `docs/tuan-06/WEEK6A_ACCEPTANCE.md` (mastery, Leitner, `/next` v2, dashboard; mô phỏng là giả lập) |
| 7 | Thí nghiệm | Bảng số thật, biểu đồ, phân tích lỗi | Hoàn thành: `docs/tuan-07/WEEK7_ACCEPTANCE.md`, `docs/tuan-07/EVALUATION_REPORT.md`. H1 không đủ bằng chứng (Dense ≥ Hybrid). Còn chờ người chấm `docs/tuan-07/HUMAN_RATING.csv` |
| 8 | Triển khai, báo cáo | Demo chạy, README, báo cáo, slide | Hoàn thành phần mã & tài liệu (`docs/tuan-08/WEEK8_ACCEPTANCE.md`): UI 2D/3D nhẹ, xóa tài khoản đầu-cuối, lọc đầu ra/PII, script xóa pilot, khung báo cáo (`docs/luan-van/THESIS_DRAFT.md`), 15 slide (`docs/luan-van/SLIDES_OUTLINE.md`). Còn việc của chủ dự án: chấm `HUMAN_RATING.csv`, checklist trình duyệt, quyết định triển khai online (P2) |

Nếu trễ quá 2 ngày: cắt tính năng mở rộng trước, không cắt thí nghiệm.

## F. Rủi ro chính

Thiếu dữ liệu có giấy phép; bộ đánh giá nhỏ/lệch; Hybrid không hơn Dense; BGE-M3 chậm trên CPU; Gemini đổi model/quota; bài tập AI sinh sai; trích dẫn bịa; scope creep; lộ API key. Phương án chi tiết xem Claude Doc.

## G. Quyết định (đề xuất mặc định, chờ xác nhận)

- Dữ liệu tối thiểu: 30 bài ngữ pháp, 300 từ vựng, 15 bài đọc, 120 câu hỏi, 100 truy vấn đánh giá.
- Nội dung chủ yếu tự biên soạn (LLM soạn nháp, người duyệt); ghi `source` + `license`.
- Qdrant chạy local bằng Docker.
- BGE-M3 trên CPU; đổi model chỉ khi đo được là quá chậm và phải xin phép.
- Truy vấn hỗ trợ tiếng Việt và tiếng Anh.
- Chấm câu trả lời: thủ công trên mẫu + LLM-as-judge có nêu hạn chế.

## Đa ngôn ngữ (điểm mở rộng tối thiểu)

Xem `docs/MULTILINGUAL_EXTENSION.md` (phác thảo Tuần 1). Sáu điểm: `language_code` trong DB; cấu hình trình độ theo ngôn ngữ (`languages/<code>.yaml`); RAG lọc theo `language_code` và `level_code`; `prompts/<code>/`; registry loại bài tập; module dùng chung không hardcode tiếng Anh/CEFR. Không triển khai dữ liệu hay tính năng tiếng Trung, Nhật, Hàn trong 8 tuần.

## Quy tắc làm việc

Không cài dependencies, tải dataset, commit hay push, dùng dịch vụ trả phí khi chưa được cho phép. Không chuyển tuần khi chưa được yêu cầu.

## H. Cập nhật nghiệm thu Tuần 1 (2026-11-18)

- Môi trường: Python 3.13.11 trên Windows 11; `.venv` dùng Python 3.13.11; pytest 9.2.0 được cài sau khi người dùng cho phép; thêm `pytest.ini` để lệnh `pytest` trực tiếp import được `scripts.*`. Node v24.15.0 và npm 11.12.1 có (lần kiểm tra đầu báo sai npm do lỗi script, đã sửa); Docker và Docker Compose không tìm thấy. Thư mục workspace chưa phải Git repository.
- Thiết kế: tài liệu kiến trúc và schema logic 12 bảng đã tạo; người dùng đã duyệt ERD logic. Chưa tạo/chạy migration. `language_code` và `level_code` được thiết kế dạng chuỗi; không dùng enum CEFR.
- Dataset: 15 bài ngữ pháp A1–B1 (nội dung soạn mới, mức nháp). License **CC BY 4.0 đã được người quản lý dự án chốt ngày 2026-11-18**. Sửa 2 lỗi nội dung (plurals-004, relative-clauses-015 → `v1.1-draft`).
- Đánh giá: 30 câu placement và 30 truy vấn RAG, truy vấn khóa theo ID ở tỷ lệ 20 dev / 10 test. Đã rà soát chất lượng ngày 2026-11-18 (Claude rà soát theo yêu cầu người dùng, chưa phải giáo viên bản ngữ): cân bằng vị trí đáp án placement, thay 1 câu sai cấp độ, viết lại 10 truy vấn trùng ý; chi tiết trong `docs/tuan-01/EVALUATION_REVIEW.md`.
- Kiểm chứng lần cuối: `pytest` — 9 passed; dataset validator — 15 records, 0 errors; evaluation validator — 30 câu placement, 30 truy vấn, 20 dev / 10 test.
- Chưa xác nhận nghiệm thu toàn bộ Tuần 1: thiếu sơ đồ thư mục chi tiết của Master Prompt trong workspace; repo chưa có frontend/manifests và không ở trong Git; Docker chưa cài; ngưỡng placement 40%/70% chỉ là tạm thời, cần hiệu chuẩn bằng pilot. Không có số liệu nghiên cứu hay hiệu năng nào được tạo/khẳng định.

## I. Kế hoạch hạn mức LLM (ghi 2026-11-23)

- **Hiện tại (phát triển):** gói miễn phí Gemini, một key chung cho cả app. Hạn mức theo trang Rate limits của AI Studio (người dùng xác minh): `gemini-3.5-flash-lite` 15 RPM và **500 RPD** (người dùng xác minh 2026-11-23), `gemini-3.8-flash` 5 RPM (RPD chưa biết), TPM 250K. App giới hạn toàn hệ thống `LLM_GLOBAL_PER_MINUTE=10`; khuyến nghị `LLM_GLOBAL_PER_DAY=200` = 500 × 0,8 ÷ (1 + `LLM_MAX_RETRIES`) (người dùng tự đặt trong `.env`). RPD của Google đặt lại lúc 0h giờ Thái Bình Dương (~15h giờ Việt Nam), còn trần của app tính theo `USER_TIMEZONE` → hai mốc lệch nhau; khi Google trả 429, app tạm khóa và trả `service_busy`.
- **Việc của người dùng, CHƯA làm — trước Tuần 7:** bật billing cho Cloud project, đặt **ngân sách tối đa** và **cảnh báo chi phí**. Lưu ý: dữ liệu gói miễn phí có thể được Google dùng và người đánh giá đọc; thử với người học thật phải dùng gói trả phí.
- **Việc của Tuần 7:** chạy thí nghiệm phải có **cache phản hồi theo hash đầu vào** (model, system prompt, tin nhắn, tham số) để không gọi lại API cho cùng một đầu vào và để kết quả lặp lại được.

## J. Phạm vi dữ liệu thực tế so với mục G (ghi 2026-12-01)

| Hạng mục | Mục tiêu đề xuất | Thực tế | Ghi chú cho báo cáo |
| --- | --- | --- | --- |
| Bài ngữ pháp | 30 | **33** (11 A1, 11 A2, 11 B1) | Đạt |
| Truy vấn đánh giá | 100 | **109** (bộ v2) + 30 (v1) | Đạt; do AI soạn, chưa có người duyệt |
| Câu hỏi placement | 120 | 30 | Cắt phạm vi |
| Từ vựng | 300 | 0 | Cắt phạm vi: hệ thống tập trung vào ngữ pháp |
| Bài đọc | 15 | 0 | Cắt phạm vi |

Các mục bị cắt phải được ghi rõ là **ngoài phạm vi đã thực hiện** trong luận văn, không trình bày như đã có.

## Cập nhật sau đăng ký — Tuần 10 (2026-12-02)

- **Phạm vi hoàn thành (tách khỏi corpus đóng băng Tuần 7):** Bài hôm nay (`DailyPlan` 5–10 phút), Thẻ từ vựng NGSL + ví dụ Tatoeba (`vocab_progress`, lặp lại ngắt quãng), Chép chính tả an toàn trẻ em (Web Speech API, không thu âm, chấm tất định, báo xấu ẩn câu), Gói bài ngắn (`StoryPack` + phiếu in `@media print`), Khu vực phụ huynh tối giản, và tích hợp đủ 5 bảng mới vào Export/Delete tài khoản.
- **Nội dung mở rộng (`data/extended/`, mặc định `unreviewed`):** 510/600 nghĩa Việt NGSL và 4/12 gói bài ngắn đạt kiểm tất định (56/60 lời gọi Gemini thật; đã xóa 8 gói giả, chưa sinh bù 8 gói còn thiếu).
- **Còn chờ chủ dự án duyệt/kiểm chứng:** duyệt 3 phiếu (`VOCAB_REVIEW.md`, `PACKS_REVIEW.md`, `DICTATION_REVIEW.md`) và kiểm tra trình duyệt/giọng đọc/360 px/máy in thật theo `docs/tuan-10/WEEK10_ACCEPTANCE.md`.
