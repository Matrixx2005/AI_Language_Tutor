# Rủi ro đã biết (Tuần 7B — bảo mật nhẹ + đối kháng)

Thang mức độ:
- **Cao**: phải xử lý trước khi có người dùng thật.
- **Trung bình**: xử lý ở Tuần 8.
- **Thấp**: theo dõi.

| ID | Rủi ro | Mức | Bằng chứng | Hướng xử lý |
|---|---|---|---|---|
| R1 | **Gói Gemini miễn phí có thể dùng dữ liệu** người học để cải thiện sản phẩm | **Cao** | `docs/PRIVACY_NOTES.md` | Cổng bắt buộc: gói trả phí trước pilot; không dùng với trẻ em |
| R2 | **Bộ lọc đầu ra dựa trên quy tắc (đã giảm thiểu Tuần 8–9):** `app/llm/safety.py` chặn rò rỉ system prompt/canary, hướng dẫn/cổ vũ tự hại và vũ khí đa biến thể; tuy nhiên do dựa trên regex/từ khóa nên vẫn còn kẽ hở với cách diễn đạt tiếng Việt tinh vi hoặc đứng độc lập (ví dụ `"tự làm hại bản thân"`, `"cắt tay"` không kèm động từ hướng dẫn/cổ vũ) và vẫn phụ thuộc một phần vào bộ lọc nhà cung cấp | Trung bình (cần theo dõi với trẻ em) | `test_safety_week8.py`, `test_adversarial.py` G01 đã chặn | Tiếp tục bổ sung mẫu ngữ nghĩa hoặc kết hợp bộ phân loại an toàn của nhà cung cấp ở mức nghiêm ngặt |
| R3 | **Che PII trước khi gửi LLM (đã giảm thiểu Tuần 8):** `redact_pii` che email/số điện thoại trong câu hỏi chat và lịch sử trước khi gửi LLM; thông tin dạng tự do (họ tên, địa chỉ) vẫn do người học tự tránh | Thấp (đã giảm từ Trung bình) | `app/llm/safety.py`, `app/services/chat.py`, `test_safety_week8.py` | Giữ banner cảnh báo cố định trên giao diện |
| R4 | ~~Token đăng nhập nằm trong `sessionStorage`~~ **Đã chuyển sang cookie `HttpOnly` + CSRF (`X-CSRF-Token`, Tuần 8 A4)**; không còn token trong `sessionStorage`/`localStorage` | Thấp (đã giảm từ Trung bình; cần kiểm `Set-Cookie` qua rewrite Vercel→tunnel) | `backend/app/core/csrf.py`, `frontend/src/api/client.ts`, `static.test.ts`, `test_week8_security.py` | Kiểm chứng trên trình duyệt thật khi triển khai |
| R5 | Mô hình có thể bỏ trích dẫn khi được yêu cầu; hệ thống chỉ cảnh báo (`has_citations=false`), không ép | Thấp | `test_adversarial.py` G02 | Giữ cảnh báo trên giao diện; cân nhắc sinh lại một lần khi RAG không có trích dẫn hợp lệ |
| R6 | **Giới hạn tốc độ nằm trong bộ nhớ 1 tiến trình**: chạy nhiều worker hoặc nhiều máy thì giới hạn bị chia nhỏ | Trung bình (đã khóa ở production bằng `check_multi_worker_guard`) | `app/core/limits.py`, `app/core/startup.py`, `test_startup_guards_week9.py` | Bắt buộc 1 worker ở production (từ chối khởi động khi `WEB_CONCURRENCY`/`--workers > 1` trừ khi `ALLOW_MULTI_WORKER=true`); dùng Redis nếu mở rộng nhiều worker |
| R7 | Chưa có HSTS/HTTPS (chạy cục bộ) | Trung bình (khi triển khai) | Middleware tiêu đề bảo mật Tuần 7B cố ý không đặt HSTS | Đặt ở reverse proxy HTTPS |
| R8 | `pip-audit` bỏ qua `torch` (phiên bản `+cpu` không có trên PyPI nên không tra được lỗ hổng). Lần chạy 2026-12-20 (`pip-audit 2.10.1`, `-r backend/requirements.txt`): không có lỗ hổng đã biết ở các gói còn lại; `torch 2.15.0+cpu` vẫn bị bỏ qua | Thấp | `experiments/README.md` mục 8, `docs/KIEM_TRA_TONG_HOP.md` | Kiểm tra thủ công thông báo bảo mật của PyTorch cho bản đang dùng |
| R9 | **Đã cài đặt (Tuần 8 A5); test DB thật đã chạy trên Postgres (2026-12-20, `test_account_delete.py` đạt, gồm cả nhãn AI của bài làm):** có `POST /account/delete` + React `/account/delete`, `GET /account/export`, chính sách lưu giữ 30 ngày (`DATA_RETENTION_DAYS=30`) và `scripts/purge_pilot_data.py` | Đã giảm thiểu | `account.py`, `account_delete.test.tsx`, `test_week8_security.py`, `test_safety_week8.py`, `test_account_delete.py` | Giữ test trong bộ chạy thường xuyên |
| R10 | Bộ truy vấn đánh giá và nhãn chấm do Claude soạn, chưa được người duyệt; corpus chỉ 33 bài | Trung bình (rủi ro giá trị khoa học) | `docs/tuan-07/EVALUATION_REPORT.md`, mục Hạn chế | Duyệt bởi người; mở rộng corpus và bộ đánh giá |
| R11 | Phản hồi 👍/👎: một người có thể gửi nhiều lần (đã chặn bằng cập nhật một bản ghi cho mỗi mục) và tối đa 10 lần/phút; chưa chống tài khoản ảo | Thấp | `test_security_week7.py` | Chấp nhận cho pilot nhỏ có người hướng dẫn |
| R12 | **Demo phụ thuộc máy cá nhân bật và kết nối mạng ổn định** (backend + PostgreSQL + Qdrant chạy tại máy chủ cá nhân qua tunnel) | Trung bình | `docs/DEPLOY_FREE.md`, `scripts/start_public.ps1` | Thông báo rõ giờ mở demo; màn hình đăng nhập hiện thông báo thân thiện khi máy chủ tắt; chuyển lên VPS ≥ 4 GB RAM nếu cần chạy 24/7 |
| R13 | **Một khóa Gemini API miễn phí dùng chung** cho bản demo: dễ chạm hạn mức RPM/RPD và nội dung gửi lên có thể bị Google sử dụng theo điều khoản gói miễn phí | **Cao** (đã khóa khởi động production nếu thiếu `LLM_GLOBAL_PER_DAY`) | `docs/PRIVACY_NOTES.md`, `docs/DEPLOY_FREE.md`, `app/core/startup.py`, `test_invite_limits_week9.py` | Bật `INVITE_REQUIRED=true` kèm giới hạn lượt theo mã (`MA:SO_LUOT` nguyên tử trong DB), bắt buộc `LLM_GLOBAL_PER_DAY > 0` khi bật `LLM_PROVIDER=gemini` ở production; mặc định `fake`; chuyển gói trả phí trước pilot thật |
| R14 | **Vercel Hobby chỉ cho phép mục đích phi thương mại** (điều khoản sử dụng gói miễn phí của Vercel) | Thấp (phù hợp đồ án) | `docs/DEPLOY_FREE.md`, `frontend/vercel.json` | Chỉ dùng cho demo đồ án/học tập; nâng cấp gói Pro hoặc tự host tĩnh nếu thương mại hóa |
| R15 | **Tunnel miễn phí (`ngrok` / `cloudflared`) giới hạn băng thông và không có SLA** (ngrok free còn có trang cảnh báo trình duyệt; Quick Tunnel đổi URL mỗi lần chạy) | Trung bình | `docs/DEPLOY_FREE.md`, `scripts/start_public.ps1` | Ưu tiên ngrok dev domain cố định, dự phòng `cloudflared`; kiểm chứng thực tế bằng `smoke_prod.py`; chuyển sang tên miền + VPS cố định khi lên production |
| R16 | **Phân tích sai ở chế độ `analyze_text` có thể làm hại việc học** (giải thích sai quy tắc hoặc đề xuất câu sửa kém tự nhiên) | **Cao** | `docs/TUTOR_V2.md`, `docs/tuan-09/TUTOR_EVAL_PREREGISTRATION.md` | Giới hạn ≤ 600 ký tự/6 câu, kiểm lược đồ JSON + taxonomy, cho phép nút 👍/👎 phản hồi, người học tự quyết định bấm "Lưu lỗi" (không tự ghi vào hồ sơ) |
| R17 | **Báo lỗi giả trên câu đúng** (AI bịa lỗi hoặc sửa phong cách cá nhân thành lỗi ngữ pháp) | **Cao** | `docs/tuan-09/TUTOR_EVAL_PREREGISTRATION.md` (ngưỡng đăng ký trước `≤ 15%`), `test_tutor_v2_week9.py` | Prompt cấm bịa lỗi, máy chủ ép `is_correct=true -> errors=[]`, đo riêng tỉ lệ báo lỗi giả trên 20 câu đúng |
| R18 | **Dữ liệu kho mở rộng (`data/extended/`, Tatoeba EN–VI) là dữ liệu cộng đồng chưa được người duyệt** (5.629 câu và 60 bài tập nháp đều gắn `unreviewed`) | Trung bình | `data/extended/MANIFEST.json`, `docs/tuan-09/EXTENDED_REVIEW.md` | Tách hẳn khỏi corpus đóng băng Tuần 7, mặc định `CORPUS_SET=frozen`, hiển thị nhãn `chưa duyệt` trên UI và có mẫu 60 câu (`seed=20261201`) để chủ dự án duyệt |
| R19 | **Bảng phân loại 19 lỗi `error_taxonomy` trong `languages/en.yaml` vẫn ở trạng thái `CHƯA DUYỆT`** (có thể phân ranh giới lỗi chưa chuẩn sư phạm) | Trung bình | `languages/en.yaml`, `docs/tuan-09/TUTOR_EVAL_REVIEW.md` | Ghi rõ trạng thái `CHƯA DUYỆT` trong mọi báo cáo đánh giá; chờ giáo viên/chủ dự án duyệt trước pilot thật |
| R20 | **Sai lệch đánh giá Tuần 9 (chạy 62/80 ca đã đăng ký)** do 31 lời gọi đầu gặp 429/503 không giãn nhịp; bỏ 10 ca `single_error` B1 và 8 ca `vocab`/`compare`/`translation` | Trung bình | `docs/TUTOR_V2.md`, `docs/tuan-09/WEEK9_ACCEPTANCE.md`, `scripts/score_tutor_v2_ci.py` | Ghi rõ là kết quả sơ bộ kèm khoảng tin cậy Wilson 95% (cận trên báo lỗi giả `16,11%` với `n=20`); chạy bù 18 ca khi có ngân sách mới và gắn nhãn "chạy bổ sung sau đăng ký" |

## Đã sửa trong Tuần 7B

- Thêm tiêu đề bảo mật cho mọi phản hồi:
  - `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cross-Origin-Resource-Policy: same-site`;
  - CSP `default-src 'none'; frame-ancestors 'none'` cho API (trừ `/docs`, `/redoc`);
  - `Cache-Control: no-store` cho `/api/*`.
- Thêm test truy cập chéo tài khoản cho **mọi** route Tuần 5–7, test 401 khi chưa đăng nhập, test log không chứa nội dung người học.

## Đã kiểm, không phát hiện vấn đề

- `pip-audit`: 108 gói, 0 lỗ hổng đã biết (trừ `torch`, xem R8).
- `npm audit`: 0.
- CORS: chỉ cho origin cụ thể, không chấp nhận `*`, không gửi credentials (`tests/test_cors.py`).
- Giới hạn đăng nhập/đăng ký: đã có từ Tuần 3, có test.

## Rủi ro phát sinh ở Tuần 10 (mở rộng sau đăng ký)

- **Nội dung AI soạn chưa qua người duyệt (`vocab_glosses_vi.json`, `data/extended/packs/*.json`)**: 510 nghĩa Việt NGSL và 4/12 gói bài ngắn đều gắn nhãn `AI soạn, chưa duyệt` (`review_status="unreviewed"`). Có thể chứa diễn đạt tiếng Việt chưa tự nhiên hoặc sắc thái chưa tối ưu cho trẻ em cho tới khi chủ dự án duyệt các phiếu `docs/tuan-10/VOCAB_REVIEW.md` và `docs/tuan-10/PACKS_REVIEW.md`.
- **Câu chép chính tả từ cộng đồng Tatoeba (CC BY 2.0 FR)**: dù đã qua bộ lọc an toàn trẻ em tự động (4–14 từ, chặn bạo lực/người lớn/tôn giáo/chính trị/thương hiệu/tên riêng) và cơ chế báo xấu ẩn ngay + ẩn toàn cục (≥ 2 lượt báo), vẫn cần người lớn duyệt mẫu (`docs/tuan-10/DICTATION_REVIEW.md`) trước khi dùng với trẻ nhỏ.
- **Giọng đọc trình duyệt (`window.speechSynthesis`)**: ứng dụng ưu tiên `voice.localService === true`, nhưng trên một số trình duyệt/HĐH không có giọng tiếng Anh cục bộ, trình duyệt có thể tự chuyển sang giọng đám mây của nhà cung cấp HĐH/trình duyệt (ngoài tầm kiểm soát của ứng dụng).
- **Văn bản đích chép chính tả gửi xuống phía client**: để trình duyệt tự đọc bằng `Web Speech API` mà không lưu hay gọi dịch vụ TTS trả phí, câu tiếng Anh đích nằm trong phản hồi API `/dictation/next`; người học am hiểu kỹ thuật có thể mở DevTools xem trước. Chấp nhận được cho mục tiêu luyện tập tự giác, không dùng làm bài thi kiểm soát gian lận.

## Cập nhật rủi ro ở Tuần 11 (Giao diện Khối xếp & Bạn đồng hành)

- **Đã loại bỏ rủi ro 3D / WebGL ở trang đăng nhập:** đã gỡ hoàn toàn `three`, `@react-three/fiber`, `LoginScene` và chuyển sang nhân vật SVG 2D thuần (`Buddy.tsx`). Bundle trang đăng nhập giảm từ ~960 kB (260 kB gzip) xuống 10,69 kB (4,23 kB gzip).
- **Tên bạn đồng hành là chữ tự do do trẻ nhập (`buddy_name`, ≤ 14 ký tự):** backend đã chuẩn hóa (cắt khoảng trắng, loại ký tự điều khiển) và chặn PII/từ nhạy cảm (`redact_pii_checked` + `CHILD_UNSAFE_WORDS`), đồng thời **không bao giờ** đưa `buddy_name` vào prompt gửi LLM. Tuy nhiên trẻ vẫn có thể nhập biệt danh nhạy cảm ngoài từ điển; phụ huynh nên xem qua tên bạn đồng hành trong hồ sơ.
- **Phông chữ tự lưu (`@fontsource/baloo-2`, `@fontsource/nunito`):** giữ được CSP chặt (`font-src 'self'`, 0 kết nối Google Fonts), đổi lại thư mục `dist/assets/` chứa thêm các tệp `.woff2`/`.woff` tĩnh (trình duyệt chỉ tải đúng subset `vietnamese`/`latin` khi hiển thị).
- **Bỏ thanh banner cảnh báo phía trên (Tuần 11B):** banner cảnh báo bản demo cố định trên cùng khung ứng dụng đã được gỡ bỏ theo quyết định của chủ dự án để giao diện gọn gàng hơn cho trẻ em; thông báo cảnh báo vẫn được giữ tại trang Đăng nhập/Đăng ký (`DemoNotice`) và ở cuối trang Hồ sơ kèm liên kết Chính sách riêng tư.
- **Tách cờ `SHOW_UNREVIEWED_EXERCISES=true` tạm thời (Tuần 11B — Hướng 2):** DB thật hiện có 162 bài tập cốt lõi `(unreviewed, validated)` do LLM sinh (`gemini-3.5-flash-lite`) và 0 bài `approved`. Trong khi chờ chủ dự án duyệt qua CSV (`scripts/review_exercises_csv.py`), cờ `SHOW_UNREVIEWED_EXERCISES` tạm mặc định `true` để trang Bài tập/Ôn tập/Bài hôm nay hoạt động ngay (bài `rejected` và `rejected_by_human` luôn bị chặn); nội dung mở rộng Tuần 10 vẫn ẩn theo `SHOW_UNREVIEWED_CONTENT=false`. **Cần đặt `SHOW_UNREVIEWED_EXERCISES=false` ngay sau khi duyệt xong để chỉ phục vụ bài `approved`.**
- **Đồ thị tiên quyết 33 bài học & nội dung mở rộng Tuần 12 (`data/processed/lesson_graph_v1.json`, `data/extended/kids_topics_v1.json`):** thứ tự và cạnh tiên quyết trong `lesson_graph_v1.json` do nhóm phát triển đề xuất (`"thứ tự do leader đề xuất, CHƯA DUYỆT bởi giáo viên"`), cần giáo viên/chủ dự án rà soát sư phạm. 8 chủ đề trẻ em trong `kids_topics_v1.json` đang ở trạng thái `unreviewed` (ẩn khi `SHOW_UNREVIEWED_CONTENT=false`). 22/33 chủ điểm ngữ pháp hiện có `< 6` bài tập `validated` trong DB (mỗi chủ điểm 3–5 bài); khi kho ít hơn 5 câu, bộ luyện tập `POST /api/v1/practice/sets` tự thu ngắn trung thực thay vì lặp bài trong 24h.
- **Lệch cấu trúc tệp gợi ý lỗi (`languages/en_week12_ext.yaml`):** tệp `languages/en.yaml` thuộc danh sách đóng băng Tuần 7 (`scripts/eval_freeze.py`). Để giữ nguyên `eval_freeze.py --check` đạt `KHỚP manifest`, 19 cặp gợi ý sửa lỗi Tuần 12 được đặt ở tệp riêng `languages/en_week12_ext.yaml` thay vì sửa trực tiếp `languages/en.yaml`.

## Rủi ro phát sinh ở Tuần 13 (sau đăng ký — thẻ ngữ cảnh + giáo viên ảo, KHÔNG thuộc thí nghiệm)

- **Cờ mặc định TẮT, đường eval ép tắt:** `PERSONALIZED_CONTEXT`, `TEACHER_FREE_TOPIC` mặc định `false` (`TEACHER_ENABLED` mặc định **`true`** từ 2026-12-13, xem mục cuối); `scripts/eval_freeze.eval_settings()` ép về `false` (ngoài manifest, `manifest_sha256` không đổi, `eval_freeze.py --check` = KHỚP). Có test khẳng định.
- **Taxonomy lỗi CHƯA DUYỆT:** mã lỗi trong thẻ ngữ cảnh, sửa lỗi của giáo viên ảo và tóm tắt phiên đều ghi là "gợi ý". Lần chạy Gemini thật cho thấy LLM có thể chọn mã chưa sát (ví dụ "How much it cost?" → `other` thay vì `missing_be_auxiliary`). ErrorEvent từ giáo viên ảo chỉ cộng trọng số nhỏ (`chat_analysis_error_weight`), tối đa 3 lần/phiên.
- **Giáo viên ảo lặp câu hỏi / đảo vai (đã giảm thiểu ở `bcace01`, đã kiểm lại bằng Gemini thật ở E3):** commit `bcace01` đã bổ sung vai cố định + lộ trình bước hội thoại theo từng kịch bản (`GUIDES`), truyền danh sách câu đã hỏi (`asked_questions`, tối đa 6 câu) vào prompt cấm hỏi lặp, và bắt buộc mỗi sửa lỗi kèm `explain_vi` tiếng Việt (thiếu thì bù từ `en_week12_ext.yaml`). Kiểm lại 8 lượt Gemini thật (`gemini-3.5-flash-lite`, 2 kịch bản người lớn × 4 lượt trên DB bản sao `ai_language_tutor_mig_copy`): **0/8 lượt đảo vai** (đã hết lỗi đảo vai ở Hỏi đường), **5/5 lỗi cố ý đều có mã hợp lệ + `explain_vi` tiếng Việt phù hợp** (câu `"How much it cost?"` đã gán đúng `missing_be_auxiliary` thay vì `other`); tuy nhiên LLM vẫn còn **1/8 lượt diễn đạt lại câu hỏi đã hỏi** (Gọi món lượt 2 hỏi lại đồ uống) và **3/8 lượt ở Hỏi đường lệch số dấu `?`** (0 hoặc 2 dấu `?` do đặt câu mẫu dạng câu hỏi hoặc chỉ trả lời khách mà quên hỏi tiếp). Chưa chặn lặp câu hỏi bằng quy tắc cứng phía máy chủ.
  - **Cập nhật Lượt 3 (`b236ada`) — đã ép bằng code:** mỗi lượt kiểm tra "đúng 1 câu hỏi của giáo viên, ở câu cuối, không lặp" (câu mẫu trong ngoặc kép / sau "You can say:" không tính). Nhiều câu hỏi → giữ câu hỏi cuối; không có câu hỏi / hỏi lặp / câu hỏi không ở cuối → sinh lại ĐÚNG 1 lần; vẫn không đạt, lỗi hoặc hết hạn mức → câu hỏi soạn sẵn theo bước kịch bản. Gemini thật 8/8 lượt: cả 8 lượt đều đạt ngay (0 sinh lại, 0 fallback) nên **đường sinh lại/fallback mới chỉ được kiểm bằng FakeLLM, CHƯA KIỂM CHỨNG với Gemini thật**. Rủi ro còn lại:
    - **Lặp kiểu diễn đạt lại bằng từ khác vẫn lọt:** so trùng chỉ dựa trên từ (Jaccard ≥ 0,7; câu ≤ 2 từ sau chuẩn hóa chỉ so khớp chính xác). Lần chạy thật vẫn có 1/8 lượt hỏi lại ý cũ ("What size would you like?" → "Would you like a big or small size?") mà code không bắt được.
    - **Chất lượng câu mẫu và nhận xét không được kiểm:** có lượt lặp lại câu mẫu của lượt trước, dấu câu thừa sau ngoặc kép (`"…please?".`), câu mẫu viết thường đầu câu; nhận xét có thể sai ngữ pháp nhỏ (như thiếu `-s`) mà không bị phát hiện.
    - **Giải thích tiếng Việt có khi không dấu** ("Tu near khong di kem voi gioi tu of nhe" — 2/4 lượt có sửa lỗi) và vẫn có lượt gán mã `other` cho "How much it cost?"; 1/8 lượt JSON hỏng nên mất phần sửa lỗi của lượt đó.
      **Đã xử lý một phần (`569c5c2`):** `explain_vi` không có chữ có dấu nào sẽ bị thay bằng gợi ý soạn sẵn theo mã lỗi (`error_hints`). Đánh đổi: gợi ý soạn sẵn chung chung hơn (ví dụ `preposition` → "at cho giờ, on cho ngày…", không nói riêng về "near of"). **JSON hỏng: ĐÃ GIẢM (Lượt 4, G5):** sinh lại 1 lần, tối đa 2 lời gọi/lượt; mới kiểm bằng FakeLLM, chưa gặp JSON hỏng khi chạy Gemini thật ở Lượt 4. Mã `other` vẫn còn: prompt nay kèm mô tả mã, nhưng lượt kiểm với Gemini bị lỗi nhà cung cấp nên CHƯA KIỂM CHỨNG.
    - **Không làm phát hiện lặp theo chủ đề:** thử áp từ khóa chủ đề theo bước lên chính 8 lượt thật thì quy tắc báo nhầm ca hợp lệ ("Would you like to pay now?" → "…pay with cash or card?"). Ca "What size…" → "big or small size?" thực ra là hỏi lại vì người học CHƯA trả lời về cỡ, nên chấp nhận được về sư phạm.
    - **Độ trễ và chi phí:** lượt cần sinh lại tốn gấp đôi thời gian chờ và tối đa 2 lời gọi LLM (ghi `llm_usage` purpose `rewrite`, tính vào `LLM_GLOBAL_PER_DAY`; tỉ lệ sinh lại theo lý do được tách qua sự kiện log có cấu trúc `teacher_regen` và đọc bằng `scripts/pilot_report.py`, còn số liệu DB chỉ là cận trên). Muốn tách chi phí chính xác cần migration thêm `'teacher'` vào CHECK `llm_usage_purpose` — chờ chủ dự án quyết định. Câu hỏi soạn sẵn (do Claude soạn, CHƯA DUYỆT) có thể nghe cứng hơn câu của LLM.
    - **Script `scripts/check_teacher_gemini.py` gọi LLM thật:** chỉ chạy tay; từ chối DB chính, trần ≤ 8 lời gọi, nghỉ ≥ 13 giây. **Sự cố 2026-12-05:** khi chạy mutation (bỏ chốt chặn DB chính), test gọi script không kèm `--dry-run` nên đã chạy thật: 8 lời gọi Gemini trên DB chính, tạo rồi xóa 1 tài khoản giả lập, để lại 9 dòng `llm_usage` (user_id rỗng, 14:43–14:44 UTC). Đã sửa test (luôn kèm `--dry-run`). Bài học: test cho script có tác dụng phụ thật không được phép đi tới nhánh thực thi kể cả khi bị đột biến. **ĐÃ GIẢM (Lượt 4, G1):** chỉ nhận DB bản sao đã khai báo và cần `--i-know-real-gemini`; không cờ nào tắt được chốt DB chính. Còn lại: script chỉ nghỉ 13 giây giữa các lượt, không nghỉ trước lần sinh lại.
    - **Lượt "bí"** (gửi rỗng hoặc viết tiếng Việt) được phép hỏi lại câu hỏi gần nhất theo prompt; nhận diện tiếng Việt chỉ dựa vào chữ có dấu.
- **Bộ đếm theo phút trong bộ nhớ:** `TEACHER_PER_MINUTE` và khóa đồng thời chỉ đúng khi chạy MỘT tiến trình (như chat). Giới hạn lượt/phiên và phiên/ngày đếm từ DB.
- **Nút "Nghe" đọc cả câu gợi ý tiếng Việt bằng giọng en-US** khi giáo viên chèn gợi ý tiếng Việt; chưa tách câu theo ngôn ngữ.
- **Downgrade migration `96c099076986` bị từ chối** khi đã có `error_events.source='teacher'` (cố ý, để không tự sửa dữ liệu người học); muốn hạ cấp phải xử lý tay.
- **Lệch tài liệu:** `PRIVACY_NOTES.md` (Tuần 12) ghi `age_group` mặc định `adult`, nhưng model/migration Tuần 12 đặt mặc định `child` (tài khoản mới vào giáo viên ảo với giới hạn của trẻ em). Chưa sửa — cần chủ dự án quyết định giá trị đúng. **Cập nhật Lượt 4 (G2):** đăng ký không còn dùng giá trị mặc định nào; câu "mặc định `adult`" trong `PRIVACY_NOTES.md` đã cũ, chưa sửa.
- **~~Một test Vitest cũ chập chờn (`tests/components/chat_stage1.test.tsx`)~~ — ĐÃ SỬA (Lượt 2, E1):** nguyên nhân gốc là điều kiện tranh chấp (race condition) khi `ChatPage` tải song song `getMyProfile` và chuỗi 2 bước `listChatSessions` → `useEffect([selectedId])` → `listChatMessages`: test gửi `"nguồn ở đâu?"` ngay sau khi tiêu đề trình độ hiển thị nhưng `messages` chưa kịp nạp xong nên `lastWithSources` rỗng. Đã khóa gửi khi lịch sử đang nạp và tải ngay tin nhắn phiên khởi tạo tại `ChatPage.tsx`, đồng thời chờ tin nhắn khởi tạo và phản hồi gửi trong `chat_stage1.test.tsx` (chạy kiểm chứng **20/20 lần liên tiếp đạt**). Lưu ý khi tự chạy lặp: phải gọi qua `node tests/run-vitest.mjs <file>` (hoặc `npm test`); gọi thẳng `npx vitest run` từ thư mục `f:\...` (chữ ổ đĩa thường) làm vitest nạp hai bản module → "No test suite found", trông như test đỏ 100% dù code không lỗi.

- **Nội dung Tuần 13 vẫn CHƯA DUYỆT, đã có hồ sơ chờ duyệt:**
  - Hồ sơ `docs/tuan-13/DUYET_NOI_DUNG_TUAN13.xlsx` gồm 238 mục: taxonomy, gợi ý lỗi, câu hỏi soạn sẵn, kịch bản, thư tuần. Cảnh báo tự động mới chỉ là gợi ý, chưa có người duyệt.
  - Các điểm đáng chú ý:
    - Chính tả Anh–Anh (`favourite`/`colour`/`practise`) lệch với danh sách từ Anh–Mỹ.
    - 2 mã lỗi chưa gắn bài học.
    - Mô tả taxonomy có chữ "sai". Cần kiểm xem mô tả nào hiển thị cho trẻ em.
  - Chưa có script áp quyết định duyệt về code.
- **9 dòng `llm_usage` do sự cố mutation Lượt 3** (8 lời gọi Gemini thật trên DB chính) được **giữ lại** theo quyết định của chủ dự án. Thống kê chi phí/lời gọi của ngày 2026-12-05 trên DB chính vì thế có thêm 8 lời gọi kiểm thử. Đã ghi dòng kiểm toán minh bạch vào `data/cache/llm/ledger.jsonl` (không chạm `experiments/week*_llm_budget.json` thuộc đường dẫn đóng băng): *"Tuần 13 Lượt 3: 8 lời gọi trong kiểm thử + 8 lời gọi ngoài ý muốn trên DB chính (9 dòng llm_usage mồ côi, user_id rỗng, giữ lại theo quyết định chủ dự án)"*.

- **Kiểm giao diện bước 4 mới chạy trên Chrome headless.**
  - Đã sửa 7 lỗi nhìn thấy được ở 360 px (`docs/tuan-13/WEEK13_ACCEPTANCE.md` mục L3-8), trong đó có chữ trắng trên nền trắng và "sai/kém/yếu" hiển thị cho trẻ em.
  - Trình đọc màn hình thật, tiếng TTS thật, điện thoại thật và Safari/Firefox **CHƯA KIỂM CHỨNG**.
  - Mô tả taxonomy trong `languages/en.yaml` (đóng băng) vẫn chứa chữ "sai". Giao diện chỉ làm dịu chữ ở trang Lỗi của tôi. Nếu thêm chỗ mới hiển thị mô tả này, phải dùng `softenFeedbackVi`.

- **Dùng thử với người thật CHƯA CHẠY.** 4 câu hỏi còn mở vẫn chưa có câu trả lời: tỉ lệ sinh lại thật, ngưỡng điểm cần luyện, thư tuần, hiệu chuẩn placement. Quy trình và script báo cáo đã sẵn sàng (`docs/tuan-07/PILOT_PLAN.md`, Phụ lục Tuần 13; `scripts/pilot_report.py`). Với 5–10 người, số liệu chỉ phát hiện được vấn đề lớn; hiệu chuẩn placement thật cần ≥ 30 người mỗi câu.
- **Hồ sơ mới mặc định nhóm tuổi "Trẻ em".** Người lớn không tự đổi sẽ nhận giới hạn và giọng của chế độ trẻ em. Quy trình dùng thử bắt buộc đổi; về lâu dài nên cân nhắc hỏi nhóm tuổi ngay lúc đăng ký (chưa làm: thay đổi sản phẩm, cần chủ dự án quyết định). **ĐÃ GIẢM (Lượt 4, G2):** đăng ký bắt buộc chọn Người lớn / Bé. Tài khoản tạo trước đó vẫn có thể còn `age_group = child`.

## Rủi ro phát sinh ở Tuần 13 – Lượt 2 (sau đăng ký — báo cáo điểm cần luyện, thư tuần, bài học nhỏ, placement thích ứng mô phỏng, thống kê band)

- **Cờ mặc định, đường eval ép tắt:** `ADAPTIVE_PLACEMENT` mặc định `false`; `WEAKNESS_REPORT_ENABLED`, `WEEKLY_LETTER_ENABLED` mặc định **`true`** từ 2026-12-13 (xem mục cuối). Cả ba đã thêm vào `POST_REGISTRATION_OFF` trong `scripts/eval_freeze.py`; `eval_freeze.py --check` = KHỚP. Không có migration mới, không gọi LLM.
- **Taxonomy lỗi và phân 5 nhóm CHƯA DUYỆT:** mọi điểm cần luyện, ví dụ "sai → đúng" ở bài học nhỏ và trục biểu đồ đều gắn nhãn "gợi ý". Một mã lỗi nối với nhiều bài (ví dụ `subject_verb_agreement` và `missing_be_auxiliary` cùng dùng bài `be-001`) nên hai điểm cần luyện có thể hiện cùng mức nắm bài — đúng theo dữ liệu nhưng dễ gây cảm giác trùng.
- **Ngưỡng tùy ý, chưa hiệu chuẩn:** "≥ 2 lần trong 14 ngày", "mastery < 0,5", "≥ 3 sự kiện mỗi giai đoạn" là quy ước sản phẩm, chưa kiểm bằng người học thật. So sánh "tiến bộ / cần chú ý" đếm số lỗi tuyệt đối, chưa chia theo số bài đã làm: học nhiều hơn có thể ra "cần chú ý" dù tỷ lệ lỗi giảm.
- **Thư tuần chỉ tính lượt làm bài lần đầu** (`attempt_index = 1`), chép chính tả, gói truyện; ngày có ôn từ vựng tính là ngày học nhưng không tính là bài. Mẫu câu xoay vòng 3 mẫu theo băm (user, tuần ISO): tất định, nhưng sau 3 tuần có thể lặp lại mẫu.
- **Placement thích ứng KHÔNG đưa vào sản phẩm:** mô phỏng 2400 người học giả lập cho độ chính xác 68,71 % so với 77,04 % của đề cố định 30 câu → "chưa đáng làm". Độ khó câu chỉ lấy theo nhãn mức, chưa hiệu chuẩn; số liệu là mô phỏng, không phải người thật (xem `docs/tuan-13/PLACEMENT_BAND_NOTES.md`).
- **Thống kê band (`scripts/band_stats.py`) với dữ liệu hiện tại gần như toàn "<5":** k-ẩn danh (k = 5) che mọi ô nhỏ và che cả tỷ lệ khi phần bù < 5; cần ≥ 30 người thật mỗi nhóm mới đọc được, và chưa đủ để kết luận gì về tỷ lệ lên mức.
- **Seed demo đổi mật khẩu tài khoản demo** nếu đặt `SEED_DEMO_LEARNER_PASSWORD` khi tài khoản đã tồn tại (thiết kế có chủ đích; chỉ áp cho tài khoản `is_synthetic = true`).
- **Dữ liệu placement cũ trước Tuần 13 Lượt 4 (G3) có thể chứa lượt nộp thiếu câu:** trước G3, câu bỏ trống được chấm là chưa đúng (`selected = null, is_correct = false`), có thể làm lệch trình độ được gán và thống kê độ khó từng câu. Theo quy tắc không tự sửa dữ liệu lịch sử, các bản ghi cũ được giữ nguyên; khi phân tích có thể phát hiện (chỉ đọc) bằng truy vấn: `SELECT result_id, user_id, level_code, score, max_score, completed_at FROM placement_results WHERE status = 'completed' AND jsonb_path_exists(answer_summary, '$.answers[*] ? (@.selected == null)');`.

## Tổng kết rủi ro sau Tuần 13 – Lượt 4 (2026-12-10)

Đã giảm:

| Rủi ro | Cách giảm |
|---|---|
| Script gọi Gemini hoặc ghi vào DB chính ngoài ý muốn | G1: từ chối mặc định; test chặn mọi tác dụng phụ kể cả khi đột biến |
| Người lớn bị xếp nhầm chế độ trẻ em | G2: bắt buộc chọn nhóm tuổi khi đăng ký |
| Placement nộp thiếu câu làm lệch trình độ | G3: máy chủ từ chối, giao diện khóa nút |
| "Bài hôm nay" trùng bài hoặc vượt trình độ | G4: khử trùng theo đích, lọc theo trình độ |
| JSON hỏng làm mất sửa lỗi | G5: sinh lại 1 lần (mới kiểm bằng FakeLLM) |

Còn lại:

- **`llm_usage.purpose = 'rewrite'` dùng chung** cho giáo viên và gia sư RAG: cần migration thêm `'teacher'`, chờ chủ dự án.
- **Dữ liệu placement cũ** có thể lệch do câu bỏ trống; giữ nguyên, có truy vấn phát hiện ở trên.
- **9 dòng `llm_usage` mồ côi** ở DB chính giữ theo quyết định của chủ dự án.
- **Mã lỗi `other` và đảo vai nhẹ** của giáo viên ảo; giáo viên có lúc hỏi lại điều người học đã nói.
- **Lỗi nhà cung cấp LLM** (`llm_provider_error`, 1/4 lượt ở lần kiểm Lượt 4): lượt đó không có câu trả lời.
- **Câu hỏi soạn sẵn và kịch bản CHƯA DUYỆT.**
- **Tài khoản cũ có thể còn `age_group = child`.**
- **Liên kết "Bỏ qua điều hướng" không hiện khi được focus** (1×1 px, mọi trang; `.sr-only` trong `tokens.css` nằm ngoài `@layer`). Ảnh hưởng người dùng bàn phím; có từ trước Lượt 4. **Đã sửa ở Lượt 5 (H1).**

## Tổng kết rủi ro sau Tuần 13 – Lượt 5 (2026-12-10)

Đã giảm:

| Rủi ro | Cách giảm |
|---|---|
| Liên kết "Bỏ qua điều hướng" không hiện khi focus | H1: 185×48 px, Enter chuyển focus vào nội dung chính |
| Vùng bấm nhỏ, khung soạn Chat đè tab đáy, chữ gợi ý bị cắt | H2: 0 vùng bấm < 44 px và 0 px đè ở 360×780 |
| Gọi Gemini dồn khi sinh lại | H3: nghỉ ≥ 13 giây trước mọi lời gọi của `check_teacher_gemini.py` |
| Mất nguyên văn lần chạy Gemini | H4: nhật ký JSONL không PII |
| Giáo viên hỏi lại điều người học đã nói | H5: kiểm câu hỏi theo ô thông tin; mẫu Gemini 6/7 lượt không hỏi lại; lượt còn lại đã sửa, có test |

Còn lại:

- **Gemini ít tự tuân thủ:** lần chạy bổ sung (4 lượt) có 3 lượt phải sinh lại hoặc dùng câu soạn sẵn, tốn 7 lời gọi. Câu hỏi giá của người học vẫn không được trả lời; sau khi đưa hóa đơn vẫn hỏi cỡ bát mì.
- **Lặp câu hỏi khác cách diễn đạt:** "spicy or not?" được hỏi lại bằng câu soạn sẵn; phép so từ không nhận ra.
- **Mẫu Gemini nhỏ:** 7 lượt có trả lời, 1 kịch bản, 1 model. Bản sửa cuối (câu hỏi nêu lựa chọn khác của ô đã nói) mới kiểm bằng test, chưa chạy với Gemini.
- **Ô thông tin chỉ so từ khóa:** không hiểu phủ định ("I don't like milk" vẫn tính là đã nói về đồ uống), từ ngoài danh sách không được nhận ra. Từ khóa ô và câu hỏi soạn sẵn **CHƯA DUYỆT**.
- **Chưa kiểm:** trình đọc màn hình thật, TTS ra loa thật, điện thoại thật, Safari, Firefox.

## Tổng kết rủi ro sau Tuần 13 – Lượt 6 (2026-12-11, dữ liệu)

Đã giảm:

| Rủi ro | Cách giảm |
|---|---|
| Lỗi cấu trúc ở placement, truy vấn, bộ chấm không ai biết | D1: lint tự động; 0 lỗi chắc chắn ở cả 4 bộ đóng băng |
| Nội dung tự nhận "đã duyệt" | D5: chỉ phiếu do người điền mới tạo trạng thái duyệt; thiếu người/ngày thì từ chối cả file |
| Nạp nhầm vào DB chính | D5: kiểm tên DB thật trên kết nối; DB chính chỉ `--dry-run` |
| Xuất lại làm mất phiếu đã điền | D4: từ chối ghi đè file đã có ô điền |

Còn lại:

- **Chưa có nội dung nào được duyệt:** 150 bài nháp, 15 bài corpus, 30 câu placement. Kappa **chưa có**.
- **Cấp và bài ngữ pháp của câu gán bằng regex, chỉ xấp xỉ:** không hiểu cú pháp, có thể gán nhầm. Độ phủ NGSL chưa lemmatize.
- **B1 mỏng (đã giảm: mẫu đổi từ 30 lên 50 câu B1):** 6 bài có dưới 8 ứng viên (câu điều kiện loại 2 chỉ có 1). Sau duyệt có thể không đủ câu cho các bài này.
- **Danh sách từ không phù hợp trẻ em CHƯA DUYỆT**, do Claude soạn; có thể sót hoặc loại thừa.
- **Tatoeba:** 4 cặp câu Anh chỉ khác dấu câu, 153 nhóm trùng câu Việt. File không đóng băng nhưng chưa sửa.
- **Lint grading chỉ kết luận được 14/48 ca**; 34 ca cần người xem.
- **Bài dịch trùng đáp án mẫu giờ đúng ngay, không gọi LLM** (bỏ qua hoa/thường, dấu câu cuối). Đáp án mẫu chưa duyệt mà có lỗi thì câu chép lại lỗi đó cũng được tính đúng.
- **Kiểm tra phụ bằng phiếu `TRUY_VAN_DOC_LAP` đã chạy (2026-12-12),** nhưng câu hỏi viết dựa trên bản ChatGPT soạn, nên đây không phải truy vấn độc lập (xem WEEK13_ACCEPTANCE L7-8).
- **Ghi công Tatoeba:** đã có tên tác giả từng câu trong kho dữ liệu; giao diện mới ghi "nguồn: Tatoeba", chưa hiện tác giả và giấy phép.
- **Giáo viên ảo trả lời câu hỏi người học:** mới kiểm bằng FakeLLM, **CHƯA KIỂM CHỨNG với Gemini**. Chỉ nhận ra câu hỏi tiếng Anh về giá, món, đường đi, khoảng cách theo mẫu từ; câu trả lời soạn sẵn **CHƯA DUYỆT**.
- **Chạy lại `build_extended_corpus.py` sẽ ghi đè `MANIFEST.json`**, mất mục `review_outputs` và số mục gloss.

## Tuần 13 – Lượt 8 (2026-12-12, phân tích lỗi theo khâu)

- **Phân nhóm hình thức truy vấn là quy tắc thô (regex),** không dùng LLM. "Có câu ví dụ tiếng Anh" bắt nhầm truy vấn tiếng Việt có liệt kê từ tiếng Anh (ví dụ "chọn am, is hay are"); "trùng từ tiêu đề" chỉ so từ ≥3 ký tự. Bộ truy vấn không có câu tiếng Việt không dấu, nên chưa đo được nhóm này.
- **Bộ truy vấn v2 do AI soạn và CHƯA DUYỆT bởi người:** kết luận phân tích chưa tổng quát hóa cho người dùng thật. Mẫu rất nhỏ: Hybrid chỉ trượt 2/28 ở test, không đủ để kết luận thống kê theo nhóm.
- **Giải thích "Hybrid thấp hơn Dense" dựa trên 2 truy vấn đọc tay:** BM25 không có bài đúng trong top-10 và đẩy bài trùng từ vặt lên, còn RRF trộn đều hai nhánh. Chưa kiểm chứng bằng thí nghiệm (ví dụ đổi trọng số RRF), vì làm vậy phải chạy lại truy hồi.
- **Khâu 3–4 chỉ đo bằng chỉ số tự động** (có trích đúng bài không, trích dẫn có hợp lệ không). Nội dung câu trả lời đúng hay sai CHƯA KIỂM CHỨNG. Dev không có log sinh câu trả lời.

## Tuần 13 – Lượt 8b (2026-12-13, nguồn gốc các phiếu do AI làm)

- **Bốn phiếu `CORPUS_15_BAI`, `PLACEMENT_30_CAU`, `TRUY_VAN_MAU_30`, `TRUY_VAN_DOC_LAP` do AI (ChatGPT) soạn hoặc rà soát; chủ dự án kiểm tra và chấp nhận.** Không có người thứ hai duyệt. Các tỉ lệ (corpus chưa duyệt 2/15, placement 1/30, nhãn truy vấn 0/30 sai) là đánh giá của AI, CHƯA KIỂM CHỨNG bởi người duyệt thứ hai. Lỗi AI bỏ sót mà chủ dự án cũng không thấy sẽ không hiện trong các con số này.
- **Kiểm tra phụ bằng phiếu `TRUY_VAN_DOC_LAP` chỉ chạy một lần (2026-12-12) và đã dùng hết lượt chạy.** Nó không thay bộ test đóng băng; kết quả chính của luận văn vẫn là test split. Câu hỏi viết dựa trên bản ChatGPT soạn, nên không được gọi là truy vấn độc lập.
- **Tên kỹ thuật vẫn chứa chữ "độc lập"/"independent"** (tên phiếu `TRUY_VAN_DOC_LAP.xlsx`, tiêu đề phiếu "Truy vấn độc lập – 30", `scripts/independent_query_check.py`, file `independent_check_*.json`). Lượt này chỉ sửa tài liệu, không đổi tên các file và script này. Đọc chúng theo nguồn ghi ở WEEK13_ACCEPTANCE L7-8.

## 2026-12-13 — Bật 3 tính năng, mở nội dung Tuần 10 cho người lớn, sửa quy tắc huy hiệu

Sau đăng ký – sản phẩm, KHÔNG thuộc thí nghiệm. `eval_freeze.py --check` = KHỚP; đường eval vẫn ép tắt cả 3 cờ.

- **Cờ bật mặc định:** `TEACHER_ENABLED`, `WEAKNESS_REPORT_ENABLED`, `WEEKLY_LETTER_ENABLED` = `true`. Nếu `.env` của máy đặt rõ `false` thì `.env` thắng (máy chủ không tự sửa `.env`).
- **Nội dung Tuần 10 chưa duyệt (gói bài, chép chính tả, thẻ từ):** cờ mới `SHOW_UNREVIEWED_CONTENT_ADULTS=true` → hiện cho tài khoản **người lớn/thiếu niên**. **Trẻ em vẫn KHÔNG thấy** nội dung chưa duyệt (trừ khi bật `SHOW_UNREVIEWED_CONTENT=true`). Nội dung vẫn ghi là **CHƯA DUYỆT**; không đánh dấu duyệt giả.
- **Quy tắc huy hiệu "Bài hôm nay":** trước đây chỉ cần đủ số *hoạt động bất kỳ* (bằng chứng: một ngày ghi `steps_completed=17, steps_total=4`). Nay phải làm xong đủ số **bước trong kế hoạch**. Kế hoạch được **chốt trong ngày** ở bảng mới `daily_plan_snapshots` (migration `a8c3d5e7f901`, chỉ thêm bảng), nên bước đã làm không biến mất khỏi danh sách. Chưa chạy migration thì máy chủ ghi cảnh báo và tính lại kế hoạch mỗi lần tải như cũ (không lỗi 500). Xuất dữ liệu có `daily_plan_snapshots`; xóa tài khoản xóa luôn bảng này.
- **Rủi ro còn lại:** bài trong kế hoạch đã chốt nếu bị ẩn giữa ngày vẫn nằm trong danh sách hôm đó (mở ra sẽ báo không tìm thấy); sang ngày sau tự hết.

## Tuần 15 (2026-12-21, sau đăng ký — log chọn bài, tín hiệu làm bài, độ chắc chắn mastery)

| Rủi ro | Cách giảm / trạng thái |
|---|---|
| **Thời gian làm bài nhiễu:** `elapsed_ms` = lúc nộp − lúc máy chọn bài. Người học rời máy, đọc thẻ học nhanh hay mở tab khác đều bị tính vào | Cắt ở 10 phút (`elapsed_capped = true`). Tuần này chỉ ghi nhận, **không** dùng cho mastery. Khi phân tích nên dùng trung vị, không dùng trung bình |
| Thời gian chỉ có ở **lần nộp đầu** sau một lần chọn. Lần thử lại (luồng gợi ý) và bài mở trực tiếp (Ôn tập, Bài hôm nay, Gói bài) không khớp lần chọn nào nên để null | Ghi rõ trong `docs/PERSONALIZATION.md`. Đừng hiểu null là "làm nhanh" |
| **Mức gợi ý là suy ra**, không phải đo: lần nộp thứ n được coi là đã thấy gợi ý cấp `min(n−1, 2)`. Nếu câu gợi ý của loại lỗi đó chưa duyệt thì giao diện không hiện chữ gợi ý, nhưng cấp vẫn tăng. `attempt_index` do trình duyệt gửi (đã kẹp 1..3) | Chỉ dùng để mô tả. Script xuất gọi là "tỉ lệ dùng gợi ý" và ghi rõ cách suy |
| Log chọn bài chỉ có nguồn `exercises_next`. DailyPlan (không có mã lý do) và `recommend_lessons` (tính lại mỗi lần tải trang) **chưa ghi** | Báo trong `docs/tuan-15/WEEK15_ACCEPTANCE.md`. Muốn ghi sạch cần mã lý do cho bước kế hoạch và khóa khử trùng lặp theo ngày |
| `/exercises/next` giờ **ghi** DB (trước chỉ đọc), mỗi lần thêm một dòng nên bảng lớn dần | Ghi trong SAVEPOINT, lỗi không ảnh hưởng chọn bài. Có index `(user_id, created_at)`. Dữ liệu xóa theo tài khoản và thời hạn lưu chung. Chưa có dọn log riêng |
| **Mã mới chạy trên DB chưa migrate thì hỏng nộp bài:** model `ExerciseAttempt` có hai cột `elapsed_*`, nên DB thiếu cột thì mọi lần lưu hay đọc bài làm đều báo `UndefinedColumn`. **Đã xảy ra thật ngày 2026-12-21**: nộp bài ở "Bài hôm nay" bị lỗi, vì máy chủ đang chạy mã mới trên DB chính còn ở `d5a2b8c4e617` | Đã chạy `alembic upgrade head` trên DB chính (được chủ dự án đồng ý), giờ ở `f2c8d4a6b315`. Bảng `selection_events` có kiểm bảng tồn tại, nhưng cột thì không. **Mỗi lần cập nhật mã phải chạy `alembic upgrade head` trước khi khởi động lại máy chủ** |
| **Tham số đặt tay:** `confidence_k = 3`, `min_topic_attempts = 3` (`languages/en_personalization.yaml`), chưa hiệu chỉnh | Với trọng số hiện tại, một chủ đề cần **ít nhất 3 lần làm đầu** mới chạm 0,75 (dạng dịch là nhanh nhất). Vì vậy điều kiện C2 hiện **gần như không đổi kết quả** lên cấp, chỉ là lưới an toàn khi sau này đổi trọng số hay ngưỡng |
| Log chọn bài **chưa phải bằng chứng hiệu quả học**: không có nhóm đối chứng, lý do chọn phụ thuộc trạng thái người học (nhiễu do chọn lọc) | Mọi đầu ra của script mang nhãn này. Cần kế hoạch pilot có nhóm đối chứng trước khi kết luận |

## Tuần 17 (2026-12-22, sau đăng ký — log sạch hơn, gợi ý và DailyPlan)

| Rủi ro | Hiện trạng / cách xử lý |
|---|---|
| **Dòng log trùng khi tải lại trang** (Tuần 15: 8 lần chọn → 6 dòng "chưa làm") | Đã xử lý: lần chọn mới đánh dấu `superseded_at` cho dòng cũ, và báo cáo loại các dòng này khỏi mẫu số `done_rate` của `exercises_next`. Dòng cũ trên DB chính (trước migration) **không** được đánh dấu bù |
| **`elapsed_ms` nhiễu** (người học bỏ tab, mở bài trong tab khác) | Vẫn còn. Đã cắt ở 10 phút và chỉ lấy từ dòng `exercises_next`. Chỉ ghi nhận, không dùng cho mastery. Đọc trung vị, không đọc trung bình |
| **Lệch tỉ lệ làm ở gợi ý/DailyPlan:** bộ gợi ý chỉ đổi sau khi người học làm việc khác, nên loại dòng bị thay thế khỏi mẫu số sẽ loại đúng gợi ý bị phớt lờ | Đã xử lý: thêm `done_rate_all` (mẫu số đủ) và cột "làm(tất cả)". Với nguồn `recommendation`/`daily_plan` phải đọc cột này |
| **`record_plan_steps` chỉ ghi lúc tạo snapshot:** nếu ghi log lỗi đúng lúc đó, ngày đó mất log DailyPlan và **không ghi lại** | Chấp nhận. Lỗi log không làm hỏng trang, có cảnh báo `selection_log plan_failed` / `shown_failed` trong log. Số ngày bị thiếu cần đếm khi phân tích |
| **Hai yêu cầu đồng thời** có thể ghi hai bộ gợi ý giống nhau (kiểm mã băm không khóa) | Hiếm. Gộp được theo `payload_hash` khi phân tích |
| **Gắn bài nộp vào gợi ý không chứng minh quan hệ nhân quả** | Ghi trong `docs/PERSONALIZATION.md`. Cần nhóm đối chứng trước khi kết luận |
| **Tham số mastery vẫn đặt tay, chưa hiệu chỉnh** | Không đổi trong tuần này. Đề xuất cách làm và ngưỡng dữ liệu ở `docs/tuan-17/KE_HOACH_HIEU_CHINH.md` |
| **Mã mới trên DB chính chưa migrate** | Từ Tuần 17, `check_schema_revision` từ chối khởi động ở production khi DB lệch head, và chỉ cảnh báo ở development. DB chính **chưa** được nâng lên `b8d4f2a6c519` |
