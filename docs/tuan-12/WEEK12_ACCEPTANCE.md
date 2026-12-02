# Nghiệm thu Tuần 12 — Hoàn thiện chức năng học (sau đăng ký)

> Trạng thái đóng băng Tuần 7: `python scripts/eval_freeze.py --check` → **`KHỚP manifest`** (0 thay đổi đối với `languages/en.yaml`, `data/processed/grammar_lessons_v1.json`, `prompts/en/tutor*.md` đóng băng, test split và bộ truy vấn eval).
> Ngân sách Gemini thật: **`0 / 40` lời gọi** (`experiments/week12_llm_budget.json`) — toàn bộ tính năng Tuần 12 vận hành tất định không cần LLM.

## 1. Hạng mục đã hoàn thiện theo commit

1. **Bước 0 (`e0a66db`) — Vá an toàn công cụ duyệt CSV (`scripts/review_exercises_csv.py`):**
   - Từ chối đổi trạng thái bài có `validation_status != "validated"`.
   - Nếu CSV có bất kỳ dòng lỗi nào → dừng nguyên tử, không ghi DB, in đủ danh sách lỗi.
   - Đếm riêng hành động `"Sửa"` (`needs_edit`), không tự đổi `review_status`.
2. **Mục 2 (`c2be815`) — Đồ thị tiên quyết 33 bài & Gợi ý học (`GET /api/v1/learn/recommendations`):**
   - `data/processed/lesson_graph_v1.json` (33 bài A1–B1, không vòng lặp, không đảo cấp; ghi rõ `"thứ tự do leader đề xuất, CHƯA DUYỆT bởi giáo viên"`).
   - `backend/app/learning/recommendations.py`: ưu tiên `review_due` → `fix_weak` → `next_in_path` → `challenge` (tối đa 1/ngày), đồng bộ trạng thái Đường xếp khối (`mastered` / `unlocked` / `locked`).
3. **Mục 3A (`ca316b7`) & Mục 3B (`02ad0c6`) — 5 dạng bài trẻ em chấm quy tắc, đa dạng phiên, thẻ học nhanh & 12 hình khối SVG:**
   - `backend/app/exercises/kids_types.py`: `match_pairs`, `true_false`, `listen_choose`, `word_order_kids`, `fix_the_sentence` + `arrange_diverse_session`.
   - `backend/app/learning/lesson_cards.py` + `GET /api/v1/lessons/{lesson_id}/card`: thẻ học nhanh 2–3 phút rút gọn tất định từ corpus.
   - `data/extended/kids_topics_v1.json` (8 chủ đề trẻ em, CC BY 4.0, `unreviewed`) + `TopicBlockSvg.tsx` (12 khối đồ chơi SVG, 0 ảnh ngoài/emoji).
4. **Mục 5 (`3e07bc0`) — Luồng sửa lỗi thử lại 2 lần, 19 gợi ý lỗi & migration Alembic:**
   - Migration `2026_12_02_2230-f7d2b4e81c09_week12_attempt_index_and_age_group.py` (`exercise_attempts.attempt_index`, `learner_profiles.age_group`), đã kiểm `upgrade → downgrade → upgrade` + `alembic check` trên cả `ai_language_tutor_test` và `ai_language_tutor`.
   - `languages/en_week12_ext.yaml` (19 lỗi taxonomy, giọng nhẹ nhàng ≤ 25 từ) + `backend/app/learning/error_hints.py` + `POST /api/v1/exercises/{exercise_id}/retry-attempt` (tối đa 2 lần thử lại, che PII trước khi lưu, chỉ ghi 1 `ErrorEvent` khi chốt sai, lịch ôn ngắn 10 phút → 1 → 3 → 7 ngày, trần 10 thẻ lỗi mới/ngày).
5. **Mục 6 (`5156c90`) — Bộ luyện tập 5 câu (`POST /api/v1/practice/sets`) & Mô phỏng:**
   - `backend/app/learning/practice_sets.py`: 2 dễ + 2 vừa + 1 thử thách, chống lặp 24h, thu ngắn trung thực kèm `notice_vi`, giới hạn 20 lần/giờ/người, `extra="forbid"`, CSRF cookie, cách ly theo chủ tài khoản.
   - `scripts/simulate_practice_sets.py`: so sánh 3 chiến lược (`random`, `weak_only`, `practice_set_v2`) trên 100 phiên mô phỏng — *chỉ chứng minh hành vi hệ thống dưới giả định mô phỏng, KHÔNG chứng minh hiệu quả học*.
6. **Mục 4 (`9065e65`) — Gia sư AI nhóm tuổi, Quick Replies & 3 tầng "Chưa hiểu":**
   - `prompts/en/tutor_child.md` (prompt riêng cho `age_group="child"`, không đụng prompt đóng băng Tuần 7, không chèn `buddy_name`).
   - `GET /api/v1/chat/quick-replies` (2–3 nút cố định, 0 LLM, không lặp lại chữ người dùng).
   - `POST /api/v1/chat/not-understood` (3 tầng; khi hết quota LLM luôn rơi về thẻ học nhanh tất định).
7. **Giao diện (`79317f7`) — Brick*, `copy/vi.ts` & Vitest:**
   - `QuickLessonCard.tsx`, cập nhật `LearnPage.tsx`, `ErrorsPage.tsx`, `ChatPage.tsx`, `ProfilePage.tsx`, `copy/vi.ts`, `tests/components/week12.test.tsx`.

## 2. Sai lệch minh bạch so với đề bài

- **Tệp gợi ý lỗi (`languages/en_week12_ext.yaml`):** đề bài gợi ý thêm vào `languages/en.yaml`, nhưng `languages/en.yaml` nằm trong manifest đóng băng Tuần 7 (`scripts/eval_freeze.py`). Nhóm tách sang `languages/en_week12_ext.yaml` để giữ nguyên `KHỚP manifest`.
- **Không sinh thêm bài bằng Gemini:** giữ 0/40 lời gọi Gemini; 5 dạng bài trẻ em mới đã có bộ kiểm tra & chấm quy tắc hoàn chỉnh trong `kids_types.py`, sẵn sàng nạp dữ liệu đã duyệt khi chủ dự án cho phép.

## 3. Kiểm thử & Mutation

- Backend Tuần 12 + 11B: **16/16 passed** (`pytest` trên PostgreSQL thật `ai_language_tutor_test`).
- Frontend: **61/61 node tests + 46/46 Vitest** (gồm `week12.test.tsx` 3/3) + `npm run build` (0 lỗi TypeScript/Vite).
- Mutation testing: **10/10 đột biến có chủ đích đều làm test ĐỎ (KILLED)** và khôi phục nguyên trạng từng byte (kiểm SHA-256).

## 4. Hạng mục CHƯA KIỂM CHỨNG (cần mở trình duyệt thật)

- [ ] **CHƯA KIỂM CHỨNG** giao diện thực tế ở 360 px / 768 px / 1280 px cho `QuickLessonCard`, khối gợi ý học trên `LearnPage`, nút `"Luyện 5 câu về lỗi này"` trên `ErrorsPage`, nút `"Chưa hiểu"` trên `ChatPage`, và ô chọn `age_group` trên `ProfilePage`.
- [ ] **CHƯA KIỂM CHỨNG** tương tác bàn phím, độ tương phản thị giác thực tế trên trình duyệt thật và phát âm `speechSynthesis` với các dạng bài nghe.
- [ ] **CHƯA KIỂM CHỨNG** hiệu quả học tập với người học thật (mô phỏng chỉ kiểm chứng hành vi thuật toán).
