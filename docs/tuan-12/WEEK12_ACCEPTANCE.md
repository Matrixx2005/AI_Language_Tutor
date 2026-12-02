# Nghiệm thu Tuần 12 & 12B — Hoàn thiện chức năng học và nối ra giao diện (sau đăng ký)

> Trạng thái đóng băng Tuần 7: `python scripts/eval_freeze.py --check` → **`KHỚP manifest`** (0 thay đổi đối với `languages/en.yaml`, `data/processed/grammar_lessons_v1.json`, `prompts/en/tutor*.md` đóng băng, test split và bộ truy vấn eval).
> Ngân sách Gemini thật: **`0 / 40` lời gọi** (`experiments/week12_llm_budget.json`) — toàn bộ Tuần 12 & 12B chạy tất định 0 LLM.

## 1. Hạng mục đã hoàn thiện theo commit (phân biệt rõ 12A và 12B)

### Phần 12A (nền tảng backend & thành phần khởi đầu)
1. `e0a66db` (**Bước 0**): Vá an toàn `scripts/review_exercises_csv.py` (chặn bài `validation_status != "validated"`, dừng nguyên tử nếu có bất kỳ dòng lỗi, đếm riêng `"Sửa"` vào `needs_edit`).
2. `c2be815` (**Mục 2**): Đồ thị tiên quyết 33 bài `data/processed/lesson_graph_v1.json` (`"thứ tự do leader đề xuất, CHƯA DUYỆT bởi giáo viên"`), `recommend_lessons`, `GET /api/v1/learn/recommendations`.
3. `ca316b7` & `02ad0c6` (**Mục 3**): Validator + rule grader 5 dạng trẻ em (`kids_types.py`), thẻ học nhanh 2–3 phút (`lesson_cards.py` + `GET /api/v1/lessons/{lesson_id}/card`), `data/extended/kids_topics_v1.json` (8 chủ đề `unreviewed`, CC BY 4.0), `TopicBlockSvg.tsx` (12 hình khối SVG).
4. `3e07bc0` (**Mục 5**): `languages/en_week12_ext.yaml` (19 gợi ý lỗi nhẹ nhàng), `error_hints.py`, migration Alembic `f7d2b4e81c09` (`attempt_index`, `age_group`), `POST /api/v1/exercises/{id}/retry-attempt` (che PII, lịch ôn ngắn 10p→1→3→7 ngày trần 10 thẻ lỗi/ngày).
5. `5156c90` (**Mục 6**): `practice_sets.py`, `POST /api/v1/practice/sets` (chống lặp 24h, `20/giờ/người`, `extra="forbid"`, CSRF), `scripts/simulate_practice_sets.py`.
6. `9065e65` (**Mục 4**): `prompts/en/tutor_child.md`, `GET /api/v1/chat/quick-replies` (0 LLM), `POST /api/v1/chat/not-understood` (3 tầng rơi về thẻ học nhanh tất định).
7. `79317f7` (**Giao diện bước đầu**): `QuickLessonCard.tsx`, gợi ý học ở `LearnPage`, nút `"Chưa hiểu"` ở `ChatPage`, chọn `age_group` ở `ProfilePage`.

### Phần 12B (MỚI nối đầu–cuối ra giao diện & dữ liệu tất định)
8. `82b88bb` (**12B Mục 1 — Luồng sửa lỗi thử lại**): Nối `POST /api/v1/exercises/{id}/retry-attempt` vào `useAttemptFlow.submitRetry`, `ExerciseRunner` (banner gợi ý cấp 1 → cấp 2 với `aria-live="polite"`, số lần thử còn lại, nút `"Thử lại"` đưa focus về ô nhập/nút chọn, chưa lộ đáp án trước lần cuối) và `ResultPanel` (nút mở thẻ học nhanh); bổ sung giới hạn tốc độ `exercise_submit_minute` (429) trên endpoint `retry-attempt`.
9. `0a69045` (**12B Mục 2a & 2c — Sinh dữ liệu 5 dạng mới & chọn bài đa dạng**): Script `scripts/build_kids_exercises.py` (0 LLM, idempotent theo `content_hash`, `--dry-run`, bộ lọc an toàn trẻ em, `generation_meta.generator = "template_v1"`, `review_status = "unreviewed"`, tôn trọng `SHOW_UNREVIEWED_CONTENT`). Đã sinh **88 bài `template_v1`** từ 33 bài ngữ pháp (`true_false`: 42, `word_order_kids`: 18, `listen_choose`: 17, `fix_the_sentence`: 11; 0 bài `match_pairs` từ `kids_topics_v1.json` vì cờ `SHOW_UNREVIEWED_CONTENT=false`) và xuất lại **250 dòng** (`162` Gemini + `88` `template_v1`) ra `docs/tuan-11/EXERCISES_REVIEW.csv`. Nối `arrange_diverse_session` và lọc `is_kids_topic_exercise_allowed` vào `/exercises/next`, `/practice/sets`, `get_exercise`.
10. `a032e13` (**12B Mục 2b — Giao diện 5 dạng bài mới**): Hoàn thiện 5 dạng trong `ExerciseRunner.tsx` (`true_false`, `match_pairs`, `listen_choose` kèm TTS + tự hiện chữ khi thiếu giọng, `word_order_kids`, `fix_the_sentence`), `TYPE_LABELS` / `TYPE_HINTS`, dùng `Brick*` và `TopicBlockSvg` cho các từ mẫu có icon.
11. `5daa35e` (**12B Mục 3 — Phiên Luyện 5 câu**): Trang mới `PracticeSetPage.tsx` (`/practice`) chạy tuần tự đúng bộ bài trả về từ `POST /api/v1/practice/sets`, tiến độ `x/N` (`ProgressBar`), dùng luồng thử lại 2 lần, hiện `notice_vi` trung thực khi kho thiếu/rỗng, cuối phiên tóm tắt đúng `x/N` + lỗi còn lại + gợi ý từ `recommend_lessons` + cập nhật mục tiêu ngày. Nút `"Luyện 5 câu về lỗi này"` ở `ErrorsPage.tsx` điều hướng trực tiếp sang `/practice`.
12. `a91cd3d` (**12B Mục 4 — Cờ nội dung trẻ em**): Endpoint `GET /api/v1/kids-topics` chỉ trả chủ đề khi `review_status == "approved"` hoặc `SHOW_UNREVIEWED_CONTENT=true`; khi ẩn trả `{"items": []}` và giao diện `LearnPage` tự rút gọn, không lỗi 500, không ô trống. `TopicBlockSvg` được dùng thật ở cả `ExerciseRunner` (`match_pairs`, `listen_choose`) và khối chủ đề trẻ em trên `LearnPage`.
13. `b1d4a5f` (**12B Mục 5 — Test mở rộng**): `backend/tests/test_week12b_integration.py` và `frontend/tests/components/week12b.test.tsx`.

## 2. Sai lệch minh bạch so với đề bài

- **Tệp gợi ý lỗi (`languages/en_week12_ext.yaml`):** tách khỏi `languages/en.yaml` để giữ nguyên manifest đóng băng Tuần 7 (`eval_freeze.py --check` = `KHỚP manifest`).
- **Số bài `match_pairs` trong DB hiện tại = 0:** vì `data/extended/kids_topics_v1.json` đang ở trạng thái `unreviewed` và `SHOW_UNREVIEWED_CONTENT=false` mặc định, `scripts/build_kids_exercises.py` đã bỏ qua các bài dựa trên `kids_topics` theo đúng quy tắc an toàn nội dung. Khi chủ dự án duyệt `kids_topics_v1.json` (`approved`) hoặc bật cờ dev, chạy lại `build_kids_exercises.py` sẽ chèn thêm `match_pairs` + `listen_choose` chủ đề trẻ em (idempotent).

## 3. Kết quả kiểm thử, build & Mutation thật (Tuần 12B)

- **Đóng băng Tuần 7:** `python scripts/eval_freeze.py --check` → **`KHỚP manifest`**.
- **Backend FULL (`pytest -q`):** **`815 passed, 0 failed, 8 skipped`** (94.04s trên PostgreSQL thật `ai_language_tutor_test`).
- **Frontend FULL (`npm test`):** **`61 / 61`** node tests (gồm kiểm tra 0 `"chưa duyệt"`/`"AI soạn"`, 0 `[#hex]`) + **`10 / 10` file Vitest (`49 / 49` tests passed)**.
- **Build (`tsc -b && vite build`):** **0 lỗi**, 1760 modules, hoàn tất trong 4.28s.
- **Mutation testing:**
  - Tuần 12A: **10 / 10** đột biến KILLED (ĐỎ) và khôi phục byte-for-byte SHA-256.
  - Tuần 12B: **8 / 8** đột biến KILLED (ĐỎ) (5 backend + 3 frontend) và khôi phục byte-for-byte SHA-256.

## 4. Hạng mục CHƯA KIỂM CHỨNG (cần mở trình duyệt thật & điện thoại)

- [ ] **CHƯA KIỂM CHỨNG** bố cục thực tế ở 360 px / 768 px / 1280 px (đặc biệt `match_pairs` 2 cột, `fix_the_sentence`, `QuickLessonCard`, `PracticeSetPage`).
- [ ] **CHƯA KIỂM CHỨNG** điều hướng bàn phím đầy đủ (Tab/Shift+Tab/Enter/phím 1–4, trả focus khi bấm `"Thử lại"`) trên trình duyệt thật.
- [ ] **CHƯA KIỂM CHỨNG** Web Speech TTS (`listen_choose`) trên trình duyệt có giọng tiếng Anh cục bộ và trình duyệt không có giọng tiếng Anh.
- [ ] **CHƯA KIỂM CHỨNG** chế độ giảm chuyển động (`prefers-reduced-motion` / nút bật tắt trong Hồ sơ) trên thiết bị thật.
- [ ] **CHƯA KIỂM CHỨNG** luồng học liên hoàn trực quan trên trình duyệt thật: làm sai lần 1 → gợi ý 1 → thử lại lần 2 → gợi ý 2 → lần 3 hiện đáp án & thẻ học nhanh → sang phiên Luyện 5 câu → tổng kết cuối phiên.
