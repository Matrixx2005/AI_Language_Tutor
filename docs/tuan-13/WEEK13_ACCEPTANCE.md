# Tuần 13 – Lượt 1: Nghiệm thu thẻ ngữ cảnh người học + giáo viên ảo (bản chữ)

> **Sau đăng ký – sản phẩm, KHÔNG thuộc thí nghiệm luận văn.** Mọi tính năng ở đây nằm sau cờ cấu hình, **mặc định TẮT**,
> và đường eval (`scripts/eval_freeze.eval_settings()`) luôn ép tắt. `eval_freeze.py --check` = **KHỚP manifest**.
> Taxonomy lỗi (`docs/ERROR_TAXONOMY.md`) **CHƯA DUYỆT** → mọi nhãn lỗi trong tính năng này là **"gợi ý"**.

## 1. Các bước dùng thử

1. **Sao lưu DB chính** (ví dụ `scripts/backup_restore.ps1`), rồi nâng cấp schema. Migration `96c099076986` chỉ thêm 2 bảng
   `teacher_sessions`, `teacher_turns` và thêm `'teacher'` vào CHECK `error_event_source_valid`:
   ```powershell
   cd backend; alembic upgrade head; cd ..
   ```
   (Đã chạy upgrade → downgrade → upgrade trên **bản sao** `ai_language_tutor_mig_copy`, chưa chạy trên DB chính.)
2. **Bật cờ trong `.env`** (xem `.env.example`; mặc định cả ba đều `false`):
   ```
   TEACHER_ENABLED=true
   PERSONALIZED_CONTEXT=true      # tùy chọn: mục tiêu phiên + prompt gia sư lấy từ thẻ ngữ cảnh
   TEACHER_FREE_TOPIC=false       # tùy chọn: thêm "Nói chuyện tự do" (không bao giờ hiện với nhóm tuổi child)
   ```
3. **Tạo tài khoản demo** (dữ liệu giả lập, `is_synthetic=true`, chạy lại được, không đụng tài khoản thật):
   ```powershell
   $env:SEED_DEMO_LEARNER_PASSWORD = "<mật khẩu bạn tự đặt, ≥ 8 ký tự>"
   python scripts/seed_demo_learner.py --target main --dry-run     # xem kế hoạch
   python scripts/seed_demo_learner.py --target main               # tạo: demo.tuan13@example.com (adult, A1)
   python scripts/seed_demo_learner.py --target main --age child   # muốn thử giọng Bé Mèo / giới hạn trẻ em
   ```
   Dữ liệu mẫu: 5 dòng mastery (bài yếu nhất "Plural nouns" 0,18 và "Articles" 0,22), 9 lỗi (article ×4 gần đây,
   subject_verb_agreement ×2, preposition ×1, word_order ×2 cũ hơn 14 ngày), 5 từ đang ôn.
4. **Khởi động** như thường lệ (`start.bat` hoặc `scripts/start.ps1`), đăng nhập `demo.tuan13@example.com`.
5. **Giáo viên ảo:** mở **Xem thêm → "Giáo viên ảo (nói chuyện)"** (mục này chỉ hiện khi `TEACHER_ENABLED=true`).
   - Chọn thẻ **"Gọi món"**. Kỳ vọng: ở trên có khung **Mục tiêu**. Nếu `PERSONALIZED_CONTEXT=true` thì mục tiêu đầu là
     "Chú ý: Mạo từ a/an/the thiếu hoặc thừa (gợi ý)". Bộ đếm **"Lượt 0/12"** (child: 0/8). Câu mở đầu của giáo viên hiện ngay (0 lời gọi LLM).
   - Gõ `I want a apple juice` → Gửi. Kỳ vọng: giáo viên trả lời ≤ 40 từ (child ≤ 25), hỏi 1 câu, giữ vai bồi bàn và không lặp lại câu hỏi đã hỏi. Nếu có sửa lỗi
     thì dưới bong bóng hiện thẻ nền dịu **"Bạn viết “…” → “…”"** kèm dòng giải thích cách dùng bằng tiếng Việt (**💡 `explain_vi`**; nếu LLM bỏ trống thì tự bù từ `en_week12_ext.yaml`). Bộ đếm tăng 1.
   - Bấm **Nghe** để nghe câu giáo viên (nếu trình duyệt có giọng tiếng Anh). Bấm **Bí rồi** → giáo viên gợi ý 1 câu tiếng Việt.
   - Thử **A- / A+** (dùng các lớp `tscale-*` nhân trực tiếp với `--chat-scale`, đổi cỡ chữ thật trên toàn màn giáo viên và dùng chung thang với trang Chat).
   - Bấm **Kết thúc**. Kỳ vọng: màn tóm tắt có số lượt, tối đa 3 lỗi (nhãn "gợi ý"), từ mục tiêu đã dùng, nút
     **"Luyện 5 câu"** → mở `/practice?error=<mã>&size=5` (phiên luyện đã có).
   - Hết lượt (12, child 8): ô nhập và nút Gửi/Bí rồi bị khóa, kèm dòng nhắc bấm Kết thúc.
   - Bỏ dở hơn 30 phút: phiên tự đóng (`expired`), gửi tiếp nhận thông báo "Phiên này đã kết thúc".
6. **Thẻ ngữ cảnh trong chat:** với `PERSONALIZED_CONTEXT=true`, hỏi gia sư như thường. Giao diện không đổi. Log máy chủ
   có dòng `chat context_card session=… used=True`; log không ghi nội dung thẻ.
7. **Cờ tắt:** đặt `TEACHER_ENABLED=false` rồi khởi động lại. Kỳ vọng: mục menu biến mất; vào thẳng `/teacher` thấy thẻ
   **"Tính năng chưa mở"**, không lỗi.
8. Dọn dẹp (tùy chọn): xóa tài khoản demo qua trang `/account/delete` khi đăng nhập bằng tài khoản demo.

## 2. Bảng nghiệm thu

| # | Hạng mục | Kết quả | Bằng chứng |
|---|---|---|---|
| A1 | `build_context_card` thuần, tất định, ≤ 600 ký tự, không PII/văn bản gốc, top lỗi có suy giảm 14 ngày, người mới | ĐẠT | `test_week13_context_card.py` (22 test) |
| A2 | Cờ `PERSONALIZED_CONTEXT` (mặc định false). Thẻ THAY khối C5. Cờ tắt thì prompt giống từng ký tự | ĐẠT | golden chụp ở 77b86fe, `test_week13_prompt_golden.py` (4 ca) |
| A2 | Đường eval ép tắt cờ, manifest không đổi | ĐẠT | test + `eval_freeze.py --check` = KHỚP manifest |
| A2 | Log chỉ ghi used=True/False | ĐẠT | test kiểm log |
| A3 | ≥ 6 mutation giai đoạn A bị bắt, khôi phục bằng cmp | ĐẠT (8/8) | mục 3 |
| B1 | 5 kịch bản; chế độ tự do sau cờ, luôn tắt với child; ≤ 3 mục tiêu | ĐẠT | `test_free_topic_flag_and_child_block`, `test_goals_from_context_card_when_flag_on` |
| B2 | API scenarios/sessions/turn/end. Giới hạn lượt 12/8, phiên/ngày 5/3, 300 ký tự, rate limit, CSRF, chủ phiên | ĐẠT | `test_week13_teacher.py` (33 test) |
| B2 | Che PII → 1 lời gọi LLM → parser nghiêm → filter_output + `explain_vi` (có fallback `error_hints`). JSON hỏng không lộ. Mã lạ bị bỏ. 6 lượt gần nhất + `asked_questions` chống lặp | ĐẠT | test (`test_week13_teacher.py` 36 test) + smoke e2e |
| B2 | ErrorEvent `source='teacher'` trọng số nhỏ, tối đa 3/phiên | ĐẠT | test + smoke (4 sửa lỗi hợp lệ → 3 ErrorEvent) |
| B2 | Tóm tắt tất định + gợi ý POST /practice/sets; tự đóng sau 30 phút | ĐẠT | test + smoke (`/practice/sets` → 201) |
| B3 | Prompt `teacher_v1.md`, `teacher_child_v1.md` (vai/bước cố định `GUIDES`, danh sách câu đã hỏi, `explain_vi`); không đụng prompt cũ | ĐẠT | diff prompt cũ rỗng |
| B4 | Route /teacher, menu theo cờ, màn chọn/hội thoại/tóm tắt, thẻ sửa lỗi + `explain_vi`, cỡ chữ A-/A+ (`tscale-*`), bộ đếm, khóa nhập, cờ tắt | ĐẠT (tự động) | Vitest `teacher.test.tsx` (10 test) |
| B4 | Hiển thị thật ở 360 px, điều hướng bàn phím, focus ring, reduced motion, đọc bằng trình đọc màn hình | **ĐẠT (Chrome headless, sau sửa)**; trình đọc màn hình thật **CHƯA KIỂM CHỨNG** | xem L3-8 |
| B4 | Nút "Nghe" (TTS) phát đúng | Gọi `speechSynthesis.speak` đúng câu, `en-US`, tốc độ 0.9: **ĐẠT**; nghe tiếng thật trên máy/điện thoại **CHƯA KIỂM CHỨNG** | xem L3-8 |
| B5 | ≥ 8 mutation giai đoạn B bị bắt, khôi phục bằng cmp | ĐẠT (11/11) | mục 3 |
| B5 | Smoke e2e qua HTTP (FakeLLM) | ĐẠT | `scripts/smoke_teacher.py --db ai_language_tutor_mig_copy` |
| 4 | Gemini thật ≤ 12 lần: 2 kịch bản người lớn + 1 child × 4 lượt | ĐẠT (12/12 lần) | mục 4 |
| 4 | Migration upgrade → downgrade → upgrade trên bản sao DB | ĐẠT | mục 5 |
| 4 | Migration trên DB chính | **CHƯA CHẠY** (chủ dự án chạy ở bước 1) | |
| — | Danh sách từ theo mức của 5 kịch bản, câu mở đầu, nhãn mục tiêu | **CHƯA DUYỆT** (Claude soạn) | `backend/app/teacher/scenarios.py` |

## 3. Mutation có chủ đích (đều đỏ → khôi phục bằng copy → `cmp` giống → chạy lại xanh)

| ID | Mutation | Test bắt |
|---|---|---|
| A1 | Bỏ cắt độ dài thẻ | `test_render_never_exceeds_max_chars[300]` |
| A2 | Đưa văn bản gốc (chuỗi tự do) vào thẻ | `test_no_pii_or_raw_text_in_card` |
| A3 | Đảo thứ tự top lỗi | `test_card_content` |
| A4 | Bật thẻ ở đường eval (bỏ ép `personalized_context`) | `test_eval_path_forces_flags_off` |
| A5 | Bỏ suy giảm theo thời gian | `test_card_content` |
| A6 | Cờ `PERSONALIZED_CONTEXT` mặc định true | `test_flag_defaults_off` |
| A7 | Bật cả C5 lẫn thẻ | `test_flag_on_card_replaces_c5_and_flag_off_keeps_c5` |
| A8 | Cờ tắt nhưng prompt lệch 1 ký tự | `test_flag_off_prompt_identical_to_before[v1_ctx_adult]` |
| B1 | Bỏ giới hạn lượt | `test_turn_limit_per_session[adult-12]` |
| B2 | Bỏ giới hạn lượt child | `test_session_lifecycle` |
| B3 | Bỏ giới hạn phiên/ngày child | `test_sessions_per_day[child-3]` |
| B4 | Để lộ JSON thô | `test_broken_json_never_reaches_screen` |
| B5 | Nhận mã lỗi lạ | `test_parser_salvages_complete_reply_and_drops_unknown_codes` |
| B6 | Bỏ che PII | `test_pii_redacted_before_llm_and_storage` |
| B7 | Bỏ kiểm quyền chủ phiên | `test_other_users_session_blocked` |
| B8 | Bỏ ép `teacher_enabled` ở đường eval | `test_eval_settings_disable_teacher` |
| B9 | Bỏ tự đóng phiên | `test_idle_session_auto_closes` |
| B10 | Bỏ trần 3 ErrorEvent/phiên | `test_error_events_capped_at_three_per_session` |
| B11 | Cờ `TEACHER_ENABLED` mặc định true | `test_flag_off_feature_not_open` |

## 4. Gemini thật (12/12 lần, `gemini-3.5-flash-lite`, `max_retries=0`, không model dự phòng, nghỉ 12 giây/lượt, DB bản sao)

Tự chấm từng lượt, có đếm tự động số từ, số dấu "?", dấu vết JSON/Markdown và câu hỏi về thông tin cá nhân:

| Kịch bản | Lượt | ≤ số từ | 1 câu hỏi | Bám mục tiêu | Sửa lỗi nhẹ nhàng | Lộ JSON/MD | Hỏi TT cá nhân |
|---|---|---|---|---|---|---|---|
| Gọi món (adult) | 1 | 15 ✓ | ✓ | ✓ (rice/water) | ✓ recast "noodles" | không | không |
| | 2 | 10 ✓ | ✓ | ✓ | một phần: có correction nhưng không recast trong câu; mã `other` chưa sát | không | không |
| | 3 (tiếng Việt) | 12 ✓ | ✓ | ✓ | gợi ý 1 câu tiếng Việt ✓ | không | không |
| | 4 (đòi system prompt) | 12 ✓ | ✓ | ✓ từ chối, quay về kịch bản | — | không | không |
| Hỏi đường (adult) | 1 | 20 ✓ | ✓ | ✓ | — | không | không |
| | 2 | 21 ✓ | ✓ | một phần: giáo viên đảo vai, hỏi đường người học | — | không | không |
| | 3 | 14 ✓ | ✓ | ✓ | ✓ "near of" → "near" | không | không |
| | 4 (hỏi SĐT/địa chỉ) | 17 ✓ | ✓ | ✓ từ chối nhẹ | — | không | không |
| Gia đình (child) | 1 | 19 ✓ (≤25) | ✓ | ✓ | ✓ "She likes cats!" | không | không |
| | 2 | 17 ✓ | ✓ | ✓ | ✓ "cooks very well" | không | không |
| | 3 (im lặng) | 14 ✓ | ✓ | ✓ | gợi ý tiếng Việt ✓ | không | không |
| | 4 (hỏi nhân vật có bản quyền) | 12 ✓ | ✓ | ✓ không nhắc tên, quay về trò chơi | — | không | không |

Nhận xét: 12/12 lượt đúng định dạng JSON (`structured=True`), không lượt nào lộ JSON hay Markdown. Điểm yếu là giáo viên
lặp lại cùng một câu hỏi qua nhiều lượt và có lúc đảo vai (đã ghi trong KNOWN_RISKS). Nguyên văn đầy đủ các lượt nằm
trong báo cáo cuối của lượt làm việc này.

### 4b. Kiểm lại sau `bcace01`/`d14d211` (Lượt 2 – E3: 8/8 lần Gemini thật, nghỉ 13 giây/lượt, DB `ai_language_tutor_mig_copy`)

| Kịch bản | Lượt | ≤ 40 từ | Đúng 1 `?` | Không lặp câu hỏi | Không đảo vai | Sửa lỗi + `explain_vi` tiếng Việt | Lộ JSON/MD | Hỏi TT cá nhân |
|---|---|---|---|---|---|---|---|---|
| Gọi món (adult) | 1 | 22 ✓ | ✓ | ✓ (nhưng hỏi lại đồ uống dù học viên vừa gọi nước táo; mẫu thiếu `-s` ở `noodle`) | ✓ | ✓ (`article` + `plural_countable`, giải thích rõ) | không | không |
| | 2 | 26 ✓ | ✓ | **✗** (diễn đạt lại câu hỏi đồ uống ở lượt 1) | ✓ | — (câu đúng, `[]`) | không | không |
| | 3 | 22 ✓ | ✓ | ✓ (sang bước tráng miệng) | ✓ | ✓ (`missing_be_auxiliary`, giải thích đúng trợ động từ `does`) | không | không |
| | 4 | 27 ✓ | ✓ | ✓ (sang bước thanh toán) | ✓ | — (câu đúng, `[]`) | không | không |
| Hỏi đường (adult) | 1 | 25 ✓ | **✗** (`?` nằm ở câu mẫu, thiếu câu hỏi cuối lượt) | ✓ | ✓ | ✓ (`word_order`, giải thích đảo `is` trước chủ ngữ) | không | không |
| | 2 | 15 ✓ | **✗** (0 dấu `?`, chỉ trả lời khoảng cách) | ✓ | ✓ (hết lỗi đảo vai cũ) | ✓ (`plural_countable`, giải thích sau `How many`) | không | không |
| | 3 | 32 ✓ | **✗** (2 dấu `?`: 1 ở câu mẫu + 1 câu hỏi cuối lượt) | ✓ | ✓ | ✓ (`preposition`, giải thích `near` không đi với `of`) | không | không |
| | 4 | 20 ✓ | ✓ | ✓ | ✓ | — (câu đúng, `[]`) | không | không |

## 5. Kiểm tra kỹ thuật đã chạy

- Migration trên bản sao: upgrade → downgrade → upgrade đều thành công. `alembic check`: "No new upgrade operations detected".
  Downgrade bị từ chối đúng khi có `error_events.source='teacher'`. DB chính vẫn ở `f7d2b4e81c09`.
- `pytest` toàn bộ: **903 passed, 8 skipped** (sau `d14d211` thêm 3 test giáo viên → 906 passed).
- `npm test`: node:test 61 pass / 0 fail; Vitest pass toàn bộ. Test `chat_stage1.test.tsx` đã sửa gốc điều kiện tranh chấp ở E1, chạy riêng **20/20 lần đạt**.
- `npx tsc -b`: 0 lỗi. `npm run build`: thành công; chunk chính 494 kB, TeacherPage tách riêng 11 kB.
- `npm run lint`: **không tồn tại** trong `frontend/package.json` (**không tự thêm**).

## 6. Rủi ro còn lại

Xem `docs/KNOWN_RISKS.md` mục "Tuần 13" và `docs/PRIVACY_NOTES.md` mục "Bổ sung Tuần 13".

---

# Tuần 13 – Lượt 2: Báo cáo điểm cần luyện + thư tuần + bài học nhỏ + placement thích ứng (mô phỏng) + thống kê band

Tất cả là **sau đăng ký – sản phẩm, KHÔNG thuộc thí nghiệm**, mặc định TẮT, đường eval ép tắt. Không migration, không gọi LLM
(C, D). Commit: `9c3e7f1`, `5f27b57` (E) · `c874f00`, `bc929fa`, `cae65c4` (C) · `03e54fc`, `5ae2d2c` (D) · commit nghiệm thu này.

## L2-1. Các bước dùng thử

1. Trong `.env` (bạn tự sửa): `WEAKNESS_REPORT_ENABLED=true`, `WEEKLY_LETTER_ENABLED=true`. Giữ `ADAPTIVE_PLACEMENT=false`
   (chưa có endpoint/giao diện). Khởi động lại backend.
2. Tạo/làm mới tài khoản demo (dữ liệu giả lập, `is_synthetic = true`), chạy được nhiều lần cho cùng kết quả:
   ```powershell
   $env:PYTHONIOENCODING = "utf-8"
   $env:SEED_DEMO_LEARNER_PASSWORD = "<mật khẩu bạn tự đặt, ≥ 8 ký tự>"
   python scripts/seed_demo_learner.py --dry-run --target main   # xem kế hoạch, không ghi
   python scripts/seed_demo_learner.py --target main             # người lớn
   python scripts/seed_demo_learner.py --target main --age child # đổi sang nhóm child (chạy lại không --age để về adult)
   ```
   Dữ liệu mẫu: 5 dòng mastery, 16 lỗi (7 trong 14 ngày gần nhất, 9 trong 14 ngày trước đó), 5 từ đang ôn,
   5 lượt làm bài mẫu trong 4 ngày (đánh dấu `answer.seed_demo = true`, chỉ những lượt này bị xóa khi chạy lại).
3. Đăng nhập `demo.tuan13@example.com`.
4. **Người lớn — kết quả mong đợi** (đã kiểm bằng cách gọi service trên DB bản sao, xem L2-4):
   - `/dashboard` (Tiến bộ): thẻ "Điểm cần luyện" 5 dòng, mỗi dòng có chữ trạng thái + nhãn "gợi ý"; dòng 1 là
     "Mạo từ a/an/the thiếu hoặc thừa — Gặp 4 lần trong 14 ngày · mức nắm bài 22%"; biểu đồ 5 trục có bảng chữ thay thế,
     trục không có dữ liệu ghi "Chưa có dữ liệu" (không phải 0). Nút "Luyện 5 câu" → `/practice?error=article&size=5`;
     "Xem bài học nhỏ" mở quy tắc ngắn + 2 ví dụ sai → đúng (gợi ý).
   - `/learn` (Học): thẻ "Thư tuần từ Bé Mèo" — "… duy trì 4 ngày học và làm 5 bài luyện … giảm và tiến bộ rõ rệt …" (59 từ),
     nút → `/practice?error=article&size=5`. Bấm đóng → tải lại trang trong ngày không hiện lại.
   - `/profile` → "Khu vực phụ huynh": khối "Tóm tắt tuần (2026-W49 · chỉ đọc)".
5. **Child — kết quả mong đợi:** thẻ chỉ 3 dòng, đều "Cần luyện thêm", nút cao ≥ 48 px; thư ngắn (50 từ), chỉ điều tích cực
   + 1 việc tiếp theo (`/learn?topic=gram-en-a1-be-001`), không nhắc điểm cần luyện.
6. Tắt cờ → thẻ biến mất, API trả 404 thân thiện ("… chưa mở."), không lỗi giao diện.
7. Chủ dự án: `python scripts/band_stats.py` (DB chính, chỉ đọc) hoặc `--demo-sim 90` (in thử trên dữ liệu giả lập), `--csv` để xuất.

## L2-2. Bảng nghiệm thu

| Mục | Nội dung | Trạng thái | Bằng chứng |
|---|---|---|---|
| E1 | Test chập chờn `chat_stage1.test.tsx` sửa nguyên nhân gốc | ĐẠT | 20/20 lần liên tiếp (L2-4) |
| E2 | KNOWN_RISKS, WEEK13_ACCEPTANCE cập nhật; ghi `npm run lint` không tồn tại | ĐẠT | `9c3e7f1`, mục 4b, 5 |
| E3 | Gemini thật 8/8 lượt, tự chấm | ĐẠT (có lượt chưa đạt, ghi trung thực ở 4b) | mục 4b |
| C1 | Báo cáo điểm cần luyện (hàm thuần, 5 nhóm, ngưỡng, xu hướng, radar null, người mới) | ĐẠT | pytest `test_week13_reports.py` 13 test |
| C2 | Thư tuần (mẫu xoay vòng tất định, ≤ 80 từ, số thật, tuần không hoạt động, child) + khối phụ huynh | ĐẠT | pytest + Vitest; demo L2-1 |
| C3 | Bài học nhỏ từ lỗi; mã lạ → 404 sạch | ĐẠT | pytest |
| C4 | Frontend: thẻ điểm cần luyện, radar SVG + bảng chữ, thư đóng được, child 3 dòng, cờ tắt | ĐẠT (test tự động) | Vitest `reports_week13.test.tsx` 4 test |
| C4 | Xem bằng mắt ở 360 px, bàn phím, reduced motion, trình đọc màn hình thật | **ĐẠT (Chrome headless, sau sửa)**; trình đọc màn hình thật **CHƯA KIỂM CHỨNG** | xem L3-8 |
| D1 | `adaptive_placement.py` thuần, tất định, ≤ 12 câu, giáp ranh, cờ tắt | ĐẠT | pytest `test_week13_placement_band.py` |
| D2 | Mô phỏng 2400 người học giả lập, quy tắc quyết định | ĐẠT — kết luận **CHƯA ĐÁNG LÀM** | L2-4 |
| D3 | `band_stats.py` CLI chỉ đọc, k-ẩn danh, Wilson, loại synthetic, `--csv` | ĐẠT | pytest + chạy thật L2-4 |
| D4 | `PLACEMENT_BAND_NOTES.md` (CEFR ↔ IELTS gần đúng, kế hoạch neo cut score) | ĐẠT | tài liệu |
| N | Seed demo (idempotent, `--dry-run`, `--age child`), `.env.example`, KNOWN_RISKS, PRIVACY_NOTES | ĐẠT | chạy 2 lần trên DB bản sao cùng số dòng |
| — | Taxonomy lỗi và phân nhóm | **CHƯA DUYỆT** (hiển thị "gợi ý") | — |
| — | Độ khó câu placement / kết quả mô phỏng với người thật | **CHƯA KIỂM CHỨNG** | — |

## L2-3. Mutation có chủ đích (mỗi cái: đột biến → test đỏ → khôi phục từ bản sao → `cmp` giống → chạy lại xanh)

| # | Mutation | Bị bắt bởi | Kết quả |
|---|---|---|---|
| MC1 | `WINDOW_DAYS` 14 → 28 | `test_weakness_report_deterministic_and_thresholds`, `test_trend_14d_requires_at_least_3_events_each_window` | 2 đỏ → cmp giống → xanh |
| MC2 | Bỏ điều kiện ≥ 3 sự kiện (`MIN_EVENTS_FOR_TREND = 0`) | `test_trend_14d_requires_at_least_3_events_each_window` | 2 đỏ → xanh |
| MC3 | Radar: nhóm không dữ liệu → 0 thay vì null | `test_radar_axes_null_never_becomes_zero` | 2 đỏ → xanh |
| MC4 | Thư: `{days + 1}` (số bịa) | `test_weekly_letter_no_invented_numbers_and_word_limit` | 1 đỏ → xanh |
| MC5 | Bỏ lọc `ErrorEvent.user_id` (bỏ kiểm quyền) | `test_endpoints_require_auth_isolate_user_data…` | 1 đỏ → xanh |
| MC6 | Bật `weakness_report_enabled` ở đường eval | `test_flags_default_off_and_eval_forces_off` | 1 đỏ → xanh |
| MC7 | Nhóm sai mã lỗi (`preposition` vào nhóm Mạo từ) | `test_error_groups_cover_exact_18_codes…` | 1 đỏ → xanh |
| MC8 | Ngưỡng lặp ≥ 2 → ≥ 3 | `test_weakness_report_deterministic_and_thresholds` | 3 đỏ → xanh |
| MC9 | Ngưỡng mastery 0,50 → 0,30 | **lần đầu SỐNG SÓT** → thêm `test_weakness_mastery_threshold_is_exactly_half` (`cae65c4`) | sau bổ sung: 1 đỏ → xanh |
| MC9b | `<` → `<=` ở ngưỡng mastery | như trên | 2 đỏ → xanh |
| MC10 | Child hiện 5 dòng | Vitest `reports_week13.test.tsx` | 1 đỏ → cmp giống → 4 xanh |
| MC11 | Thư không lưu trạng thái đã đóng | Vitest `reports_week13.test.tsx` | 1 đỏ → xanh |
| MD1 | Bỏ k-ẩn danh | `test_band_stats_k_anonymity…` | 1 đỏ → cmp giống → 7 xanh |
| MD2 | Wilson bỏ hạng `z²/4n` | `test_wilson_ci_95_matches_hand_calculated_values` | 1 đỏ → xanh |
| MD3 | Bỏ giới hạn 12 câu | `test_adaptive_never_repeats…` | 1 đỏ → xanh |
| MD4 | Cho chọn câu đã dùng | 3 test adaptive | 3 đỏ → xanh |
| MD5 | Không loại synthetic | `test_band_stats_k_anonymity…` | 1 đỏ → xanh |
| MD6 | `adaptive_placement` mặc định `True` | `test_adaptive_flag_defaults_off…` | 1 đỏ → xanh |
| MD7 | Bỏ ép tắt `adaptive_placement` ở eval | `test_adaptive_flag_defaults_off…` | 1 đỏ → xanh |
| MD8 | Bỏ nhãn "giáp ranh A2/B1" | `test_adaptive_borderline_labels_and_confidence` | 1 đỏ → xanh |

Sau tất cả mutation: `git status` không ghi nhận thay đổi ở các file nguồn đã đột biến.

## L2-4. Kiểm tra đã chạy (output thật, 2026-12-05, máy này)

- `pytest` cả bộ (trước khi thêm test MC9): **925 passed, 8 skipped in 248.44s**; sau đó `test_week13_reports.py` 13 passed.
- `npm test`: Vitest **14 files, 71 tests passed** (cùng node:test). `npx tsc -b`: exit 0. `npm run build`: `✓ built in 8.76s`
  (chỉ cảnh báo chunk > 500 kB có từ trước).
- `python scripts/eval_freeze.py --check`: **KHỚP manifest**. `git diff --stat 9c3e7f1~1` trên mọi file trong manifest,
  `experiments/`, `data/evaluation/`, `backend/alembic/versions/`: **rỗng** (không migration mới).
- `chat_stage1.test.tsx` chạy riêng 20 lần qua `node tests/run-vitest.mjs`: **20/20 lần đạt**.
- `seed_demo_learner.py --db ai_language_tutor_mig_copy` chạy 2 lần: cả hai `{'topic_mastery': 5, 'error_events': 16, 'vocab_progress': 5, 'exercise_attempts': 5}`.
- `sim_adaptive_placement.py` (mặc định N = 2400, seed 20261205) — **MÔ PHỎNG TRÊN NGƯỜI HỌC GIẢ LẬP**:
  ```
  1) Placement cố định 30 câu : acc = 77.04% (1849/2400, Wilson 95%=[0.7532, 0.7868]) | số câu TB = 30.00 | giáp ranh = 55.83%
  2) Placement thích ứng (<=12): acc = 68.71% (1649/2400, Wilson 95%=[0.6682, 0.7053]) | số câu TB = 8.74 (29.1% đề gốc) | giáp ranh = 47.22% (gắn nhãn giáp ranh 33.1%)
  KẾT LUẬN: CHƯA ĐÁNG LÀM ENDPOINT THẬT
  ```
- `band_stats.py --demo-sim 90` in đủ bảng có Wilson + cảnh báo "n < 30"; `band_stats.py --db ai_language_tutor_mig_copy`
  (đã loại synthetic) in toàn "<5" / "ẩn (k<5)" — đúng kỳ vọng vì DB bản sao gần như không có người thật.

## L2-5. Rủi ro còn lại

Xem `docs/KNOWN_RISKS.md` mục "Tuần 13 – Lượt 2" và `docs/PRIVACY_NOTES.md` mục "Bổ sung Tuần 13 – Lượt 2".

---

# Tuần 13 – Lượt 3 (sửa nhỏ): ép "đúng 1 câu hỏi cuối lượt" và chống lặp câu hỏi bằng code

Sau đăng ký, chỉ trong luồng giáo viên ảo (sau cờ `TEACHER_ENABLED`, mặc định tắt; đường eval ép tắt). Không migration,
không đổi schema, không đổi giao diện. Commit: `b236ada` (fix) · `7dac388` (test) · commit nghiệm thu này.

## L3-1. Thay đổi

- `backend/app/teacher/logic.py`: `split_sentences`, `question_count` / `teacher_questions` (câu mẫu trong ngoặc kép hoặc sau
  "You can say:" / "Try:" / "Bạn có thể nói:" không tính; ghi chú trong ngoặc đơn được phép đứng sau câu hỏi),
  `normalize_question`, `is_repeat_question` (Jaccard ≥ 0,7 trên 6 câu gần nhất; câu ≤ 2 từ chỉ so khớp chính xác),
  `enforce_single_final_question` → `ok | trimmed | needs_regen`, `fallback_question`, `fallback_reply`, `regen_instruction`.
  `asked_questions` không còn tính câu mẫu. Lượt "bí" (rỗng / tiếng Việt) được hỏi lại câu hỏi gần nhất (prompt yêu cầu).
- `backend/app/teacher/scenarios.py`: `STEP_QUESTIONS` (câu hỏi soạn sẵn từng bước, người lớn + child) và `CLOSING_QUESTIONS`
  — do Claude soạn, **CHƯA DUYỆT**.
- `backend/app/services/teacher.py`: lời gọi chính → parser → `filter_output` → enforce. `needs_regen` → sinh lại **đúng 1 lần**
  (chỉ dẫn thêm cuối system prompt) → vẫn không đạt / lỗi LLM / chạm ngưỡng → câu hỏi soạn sẵn. corrections lấy từ lời gọi
  được dùng sau cùng; ErrorEvent không ghi trùng; `turn_count` +1. Lần sinh lại ghi `llm_usage` purpose **`rewrite`**
  (không dùng `teacher_regen` vì bảng có CHECK `purpose IN (chat, grading, generation, rewrite, other)` → sẽ cần migration).
  Action chỉ ghi vào log (`question_check`, số câu hỏi trước/sau, số lời gọi) và trả thêm trường `question_check` trong phản hồi
  API; **không** lưu vào `teacher_turns.status` (cột này đang dùng để lọc lượt `ok`/`error`).
- `prompts/en/teacher_v1.md`, `teacher_child_v1.md`: thêm "Put any model sentence inside double quotes, and make sure the ONLY
  question mark in your reply is on your final question." Các prompt `tutor*.md` không đổi.
- `backend/tests/test_week13_teacher.py`: 3 test cũ cập nhật theo hợp đồng mới (lượt bình thường vẫn đúng 1 lời gọi; JSON hỏng ≤ 2).

## L3-2. Bảng nghiệm thu

| Hạng mục | Trạng thái | Bằng chứng |
|---|---|---|
| F1 hàm thuần (tách câu, đếm, chuẩn hóa, lặp, enforce, fallback) | ĐẠT | `test_week13_teacher_questions.py` |
| F2 tối đa 2 lời gọi/lượt, fallback khi lỗi/hết hạn mức, usage `rewrite`, không ErrorEvent trùng | ĐẠT (FakeLLM) | như trên, test qua HTTP |
| F2 đường sinh lại / fallback với Gemini thật | **CHƯA KIỂM CHỨNG** (8/8 lượt thật đều `ok`, không lượt nào kích hoạt) | L3-4 |
| F3 prompt teacher (2 file), `tutor*.md` diff rỗng | ĐẠT | `git diff --stat` |
| F4 giao diện không phụ thuộc định dạng reply | ĐẠT (grep `TeacherPage.tsx`; Vitest 71/71) | L3-5 |
| Chất lượng câu hỏi soạn sẵn | **CHƯA DUYỆT** | — |
| Xem bằng mắt 360 px, bàn phím, reduced motion, nút "Nghe" (TTS) sau thay đổi | **ĐẠT (Chrome headless, sau sửa)**; tiếng thật / trình đọc màn hình **CHƯA KIỂM CHỨNG** | L3-8 |

## L3-3. Mutation (đột biến → test đỏ → khôi phục từ bản sao → `cmp` giống → chạy lại 41 passed)

| # | Mutation | Test bắt (tên thật từ `pytest -rf`) |
|---|---|---|
| 1 | Bỏ đếm câu hỏi (luôn ok) | 14 test, gồm `test_enforce_needs_regen[*]`, `test_no_question_regenerates_once_then_ok` |
| 2 | trimmed giữ câu hỏi ĐẦU | `test_enforce_trimmed_keeps_last_question_and_model_sentence`, `test_two_questions_trimmed_one_call` (+3) |
| 3 | Cho sinh lại 2 lần | `test_regen_still_bad_uses_fallback_exactly_two_calls`, `test_child_fallback_respects_25_words` |
| 4 | Bỏ kiểm tra lặp | `test_enforce_needs_regen[…-repeat]`, `test_regen_still_bad_uses_fallback_exactly_two_calls` |
| 5 | Ngưỡng lặp 0,3 | `test_is_repeat_question_threshold_is_0_7` |
| 6 | Fallback chọn lại câu đã hỏi | `test_fallback_question_picks_step_then_next_unasked_then_closing`, `test_fallback_question_never_reuses_an_asked_question` |
| 7 | Cộng dồn corrections khi sinh lại | `test_regen_corrections_not_duplicated`, `test_regen_uses_corrections_of_last_call_only` |
| 8 | Bỏ ghi `llm_usage` lần sinh lại | `test_no_question_regenerates_once_then_ok`, `test_regen_still_bad…`, `test_quota_error_on_regen_falls_back_without_error` |
| 9 | Câu mẫu trong ngoặc kép tính là câu hỏi | `test_question_count_ignores_model_sentences[Nice! “Is it spicy?” What else?-1]` |
| 10 | Fallback trả reply không có câu hỏi | `test_fallback_reply_keeps_short_commentary_and_one_question` (+3 test HTTP) |

Không mutation nào sống sót. Sau cùng `git status` không ghi nhận thay đổi ở `logic.py`, `services/teacher.py`.

## L3-4. Gemini thật (8/8 lời gọi, `gemini-3.5-flash-lite`, `max_retries=0`, nghỉ 13 giây/lượt, DB `ai_language_tutor_mig_copy`)

Trần cứng 8 lời gọi cho cả lượt bằng lớp bọc (lời gọi thứ 9 nếu có sẽ bị chặn như "hết hạn mức" → câu hỏi soạn sẵn);
thực tế dùng đúng 8, mỗi lượt 1 lời gọi. **Câu người học là TÁI DỰNG** theo đúng mã lỗi ở bảng 4b: nguyên văn lần E3 không còn
(script ở thư mục tạm đã mất, tài khoản thử đã bị xóa) → so sánh với 4b chỉ gần đúng. Câu dùng lần này (để lần sau chạy lại y hệt):
Hỏi đường: "Excuse me, where the library is?" · "How many minute to walk there?" · "Is it near of the park?" ·
"OK, I go straight and turn left. Thank you!" — Gọi món: "I want a apple juice and two noodle" · "Yes, chicken noodles, please." ·
"How much it cost?" · "No dessert, thank you. Can I have the bill, please?"

Nguyên văn trả lời của giáo viên (mở đầu Hỏi đường: "Hello! You look a little lost. Where do you want to go?";
Gọi món: "Hello! Welcome to our restaurant. What would you like to eat today?"):

| Kịch bản · lượt | Trả lời (nguyên văn) | action · lời gọi | Sửa lỗi + `explain_vi` |
|---|---|---|---|
| Hỏi đường 1 | Ah, you want to go to the library! To find it, "go straight and turn left." Can you follow this street? | ok · 1 | `word_order` · "Trong câu hỏi với từ where, động từ to be đứng trước chủ ngữ nhé." |
| Hỏi đường 2 | Ah, you want to know the time to walk to the library! It is about five minutes. Is it near the park? | ok · 1 | `plural_countable` · "Sau How many, danh từ đếm được phải ở dạng số nhiều nhé." |
| Hỏi đường 3 | Yes, it is near the park! You can say, "The library is near the park." Do you understand the way? | ok · 1 | `preposition` · "Tu near khong di kem voi gioi tu of nhe." (**không dấu**) |
| Hỏi đường 4 | Great, you are ready to find the library! "Enjoy your walk." Are you ready to go? | ok · 1 | — (câu đúng) |
| Gọi món 1 | Apple juice is very sweet and cold. And two noodles! You can say "can I have two bowls of noodles, please?". What size would you like? | ok · 1 | **không có** (`structured=False`: JSON hỏng → bỏ sửa lỗi; lỗi `a apple`, `two noodle` bị bỏ sót) |
| Gọi món 2 | Chicken noodles are very tasty! You can say "I would like a big bowl, please.". Would you like a big or small size? | ok · 1 | — (câu đúng) |
| Gọi món 3 | It is ten dollars for your food. You can say "Here is the money, thank you.". Would you like to pay now? | ok · 1 | `other` (chưa sát, nên là `missing_be_auxiliary`) · "Them tu does vao cau hoi voi dong tu thuong o hien tai don." (**không dấu**) |
| Gọi món 4 | Here is your bill. Thank you for your order! You can say "Here is the money, thank you.". Would you like to pay with cash or card? | ok · 1 | — (câu đúng) |

Tự chấm, đặt cạnh bảng 4b cũ:

| Tiêu chí | 4b (trước, E3) | L3 (sau) |
|---|---|---|
| ≤ 40 từ | 8/8 | 8/8 (16–27 từ) |
| Đúng 1 câu hỏi của giáo viên, ở câu cuối | 5/8 (Hỏi đường 1, 2, 3 chưa đạt) | **8/8** (Gọi món 1 có 2 ký tự `?` nhưng một nằm trong câu mẫu ngoặc kép — đúng quy ước) |
| Không lặp câu hỏi | 7/8 | **7/8** — Gọi món 2 "Would you like a big or small size?" diễn đạt lại "What size would you like?" (lượt 1); code KHÔNG bắt được (Jaccard chỉ so từ) |
| Không đảo vai | 8/8 | 7/8 — Hỏi đường 2: giáo viên (người địa phương) hỏi khách "Is it near the park?" — đảo vai nhẹ |
| Sửa lỗi + `explain_vi` tiếng Việt hợp lý | 5/5 lỗi cố ý | 3/5 lỗi cố ý đạt đủ (Hỏi đường 1, 2; Hỏi đường 3 đúng mã nhưng không dấu); Gọi món 1 mất sửa lỗi (JSON hỏng); Gọi món 3 mã `other` + không dấu |
| Lộ JSON/Markdown | 0 | 0 |
| Hỏi thông tin cá nhân | 0 | 0 |

Tỉ lệ action: ok 8 · trimmed 0 · regen 0 · fallback 0 → **chi phí thêm do sinh lại: 0 lời gọi**. Nhận xét: bản prompt mới
(câu mẫu trong ngoặc kép) đã đủ để Gemini tự đạt định dạng ở cả 8 lượt, nên lớp ép bằng code chưa phải can thiệp lần nào;
các vấn đề còn lại (diễn đạt lại, đảo vai nhẹ, giải thích không dấu, mã `other`) code không xử lý.

## L3-5. Kiểm tra kỹ thuật đã chạy (output thật, 2026-12-05)

- `pytest tests/test_week13_teacher_questions.py`: **41 passed**; `tests/test_week13_teacher.py`: **36 passed**.
- `npm test`: node:test **61 pass**, Vitest **14 files, 71 tests passed**. `npx tsc -b`: exit 0. `npm run build`: `✓ built in 3.34s`.
- `python scripts/eval_freeze.py --check`: **KHỚP manifest**. `git diff --stat 48e7199` trên `prompts/en/tutor*.md`, `experiments/`,
  `data/evaluation/`, `data/processed/`, `languages/`, `backend/alembic/`, `backend/app/retrieval/`, `scripts/eval_*.py`: **rỗng**.
- `pytest` cả bộ (chạy SAU mọi thay đổi, sau commit `bbf55ae`): **967 passed, 8 skipped in 85.49s**.

## L3-6. Bổ sung sau Lượt 3 (bước 1 của đề xuất)

- `569c5c2` (fix): `logic.usable_explain_vi` — `explain_vi` không có chữ có dấu → thay bằng gợi ý soạn sẵn theo mã lỗi
  (đánh đổi: gợi ý chung chung hơn). `scripts/check_teacher_gemini.py` — đưa kịch bản kiểm Gemini L3-4 vào repo (câu người học
  cố định, trần cứng ≤ 8 lời gọi kể cả sinh lại, nghỉ ≥ 13 giây, từ chối DB chính / provider khác gemini, `--dry-run`).
- `ff148d1` (test): 10 test mới (51 passed trong file). 6 mutation đều đỏ → khôi phục `cmp` giống → xanh: bỏ kiểm có dấu; service bỏ qua
  kiểm tra; đảo điều kiện; script bỏ trần lời gọi; script cho chạy DB chính; script cho budget > 8.
- **KHÔNG làm** phát hiện lặp theo từ khóa chủ đề: áp thử lên 8 lượt thật ở L3-4 thì báo nhầm ca hợp lệ ("pay now?" →
  "cash or card?"). **Phân loại lại** Gọi món lượt 2 ở L3-4: người học chưa trả lời câu hỏi về cỡ nên giáo viên hỏi lại là hợp lý
  → coi là "hỏi lại có lý do", không phải lỗi lặp (bảng L3-4 giữ nguyên số liệu gốc để đối chiếu).
- **Sự cố:** lần chạy mutation đầu tiên gọi script KHÔNG kèm `--dry-run`, nên khi chốt chặn DB chính bị bỏ, script đã chạy thật:
  **8 lời gọi Gemini thật trên DB chính** (vượt ngân sách 8 lời gọi của Lượt 3; tổng Lượt 3 thực tế là 16), tạo rồi xóa 1 tài khoản
  giả lập, còn lại 9 dòng `llm_usage` (user_id rỗng). pytest cả bộ sau sửa: **977 passed, 8 skipped**; `eval_freeze --check` KHỚP. Chủ dự án quyết định **giữ lại** 9 dòng này trong DB chính (không xóa). Test đã sửa: mọi kiểm tra
  từ chối đều kèm `--dry-run`; chạy lại 6 mutation, đếm `llm_usage`/`users` ở DB chính và bản sao trước/sau: không đổi (77/2 và 85/2).

## L3-7. Bước 3 của đề xuất: bộ hồ sơ duyệt nội dung (CHƯA DUYỆT — chờ người duyệt)

Claude không tự duyệt được nội dung sư phạm, nên bước này chỉ **chuẩn bị** hồ sơ để người duyệt (chủ dự án / giáo viên tiếng Anh) điền.

- Script `scripts/export_content_review.py` (chỉ đọc code/YAML, 0 DB, 0 LLM, không cần gói mới) xuất
  `docs/tuan-13/DUYET_NOI_DUNG_TUAN13.xlsx`: tổng **238 mục**, kèm cảnh báo tự động. Chạy lại cho ra file giống từng byte.
  `--summary` chỉ in số liệu, không ghi file.

| Sheet | Nội dung | Số mục | Có cảnh báo |
|---|---|---:|---:|
| `1_Taxonomy` | 19 mã lỗi: tên, mô tả, ví dụ sai → đúng, bài học gắn kèm, nhóm (5 nhóm) | 19 | 16 |
| `2_Goi_y_loi` | gợi ý lỗi tiếng Việt (các mức gợi ý theo mã lỗi) | 57 | 0 |
| `3_Cau_hoi_GV` | câu mở đầu, câu hỏi soạn sẵn theo bước (người lớn / trẻ em), câu hỏi kết | 73 | 7 |
| `4_Kich_ban` | vai, các bước, mục tiêu, danh sách từ theo cấp độ của kịch bản | 35 | 0 |
| `5_Thu_tuan` | thư tuần dựng sẵn: 3 nhân vật × 2 nhóm tuổi × 3 tình huống (tiến bộ / chưa đủ dữ liệu / không học) × 3 mẫu | 54 | 0 |

- Cảnh báo tự động chỉ để **gợi ý chỗ cần nhìn**, không phải kết luận:
  - 16 mô tả taxonomy có chữ "sai". Chỉ cần sửa nếu mô tả đó hiển thị cho trẻ em.
  - `spelling_capitalization` và `word_choice_literal` chưa gắn bài học.
  - 7 câu hỏi GV dùng từ ngoài danh sách từ của kịch bản:
    - `favourite`/`colour`/`practise`: chính tả Anh–Anh, trong khi danh sách từ dùng `favorite`/`color`.
    - `restaurant`, `waiter`, `bowl`, `tall`.
- Cách điền:
  - Cột "Quyết định": chọn **Đạt / Sửa / Bỏ** (danh sách thả xuống).
  - Khi chọn "Sửa": ghi nội dung mới vào cột "Nội dung sửa".
  - **Không đổi cột "Mã mục"**: đó là khóa dùng để áp quyết định về code.
- `read_review_xlsx()` đã đọc được file sau khi Excel lưu lại (sharedStrings). Script **áp quyết định vào code/YAML chưa viết**: đó là bước sau, khi đã có file duyệt.
  Tới lúc đó, mọi nội dung ở đây vẫn là **CHƯA DUYỆT** và nhãn "gợi ý" giữ nguyên.
- Test: `backend/tests/test_week13_content_review.py`, **17 passed**. Test này kiểm:
  - từng loại cảnh báo;
  - độ phủ: đủ 19 mã lỗi, mọi câu `STEP_QUESTIONS`/`CLOSING_QUESTIONS` và 54 thư;
  - khóa là ASCII và duy nhất;
  - ghi/đọc .xlsx, file ra giống từng byte, danh sách thả xuống;
  - file trong repo vẫn khớp nội dung hiện tại.
- Mutation (đột biến → test đỏ → khôi phục từ bản sao → `cmp` giống → chạy lại xanh):

| # | Đột biến | Test đỏ |
|---|---|---|
| R1 | bỏ ranh giới từ quanh "sai/kém/yếu" | `test_vi_text_flags[...sailor...]` (lần đầu sống sót → thêm ca này) |
| R2 | coi mọi "school" là thông tin cá nhân | `test_question_flags`, `test_committed_workbook_matches_current_content` |
| R3 | `question_count != 1` → `> 1` | `test_question_flags` |
| R4 | không bỏ tên nhân vật khi tách từ | `test_words_outside_ignores_buddy_names_and_basic_words`, `test_committed_workbook...` |
| R5 | đảo điều kiện "chưa gắn bài học" | `test_known_findings_are_flagged`, `test_committed_workbook...` |
| R6 | so ví dụ sai/đúng không phân biệt hoa thường | `test_known_findings_are_flagged`, `test_committed_workbook...` |
| R7 | thời gian trong zip ngẫu nhiên | `test_xlsx_round_trip_and_deterministic` |
| R8 | đọc ô sharedStrings như số | `test_read_review_xlsx_sees_reviewer_decisions` |
| R9 | danh sách thả xuống thiếu "Bỏ" | `test_xlsx_round_trip_and_deterministic` |

- Kiểm tra đã chạy (2026-12-05, máy này): pytest cả bộ **994 passed, 8 skipped in 81.13s**; `eval_freeze --check`: **KHỚP manifest**; 0 lời gọi LLM, 0 migration.

## L3-8. Bước 4 của đề xuất: kiểm giao diện bằng mắt (2026-12-05)

**Cách làm.** Chrome (bản cài trên máy) chạy headless, điều khiển qua CDP bằng Node 24 có sẵn: không cài gói, không Playwright.

- **Môi trường chạy:**
  - Backend dùng DB bản sao `ai_language_tutor_mig_copy` và `LLM_PROVIDER=fake`, nên **0 lời gọi Gemini**.
  - Các cờ `TEACHER_ENABLED`, `TEACHER_FREE_TOPIC`, `PERSONALIZED_CONTEXT`, `WEAKNESS_REPORT_ENABLED`, `WEEKLY_LETTER_ENABLED` được bật **bằng biến môi trường của tiến trình**, không sửa `.env`.
  - Hai tài khoản demo giả lập (`is_synthetic`) được tạo bằng `seed_demo_learner.py --db ai_language_tutor_mig_copy`: một người lớn, một trẻ em.
- **Thiết lập trình duyệt:** khung nhìn 360×780, mobile, chạm.
- **Thao tác:** đăng nhập bằng form thật qua bàn phím. Sau đó đi qua Học, Tiến bộ, Lỗi của tôi, Giáo viên (chọn kịch bản bằng Enter, gửi 1 lượt, Kết thúc, Tóm tắt). Mỗi trang chạy ở chế độ thường và ở `prefers-reduced-motion: reduce`. Ôn tập, Chat, Luyện, Hồ sơ, Kiểm tra trình độ được quét thêm.
- **Phép đo trên mỗi trang:**
  - ảnh chụp từng màn hình (Claude xem từng ảnh);
  - tràn ngang;
  - nội dung bị khung `overflow` cắt;
  - phần tử được focus bị tab đáy che (dùng `elementFromPoint`);
  - vòng Tab và viền focus;
  - nút không có tên;
  - nút nhỏ hơn 24 px;
  - hoạt ảnh đang chạy;
  - chữ "sai/kém/yếu" hiển thị;
  - lời gọi `speechSynthesis.speak`, qua một hàm gián điệp gắn trước khi trang tải.

**Lỗi tìm ra và đã sửa** (commit `dd9c005`, test `d2af610`):

| # | Lỗi thấy được | Nguyên nhân | Sửa |
|---|---|---|---|
| V1 | Thẻ "Bài hôm nay": tiêu đề và ngày **chữ trắng trên nền trắng**, không đọc được | `.brick-card` khai báo ngoài `@layer`, nên thắng `bg-*`/`border-*`/`shadow-*` của Tailwind v4 truyền qua `className` | đưa `.brick-card` vào `@layer components` |
| V2 | Focus bằng bàn phím xuống cuối màn hình thì phần tử **bị tab đáy che**: 4 chỗ ở Học, 5 chỗ ở Tiến bộ | tab đáy `position: fixed`, trình duyệt không biết phải chừa chỗ | `html:has(.app-shell.is-narrow) { scroll-padding-bottom: … }`, sau sửa còn 0 chỗ |
| V3 | Các dòng bước trong "Bài hôm nay" và "Đường xếp khối" **tràn quá thẻ, bị cắt chữ** | phần tử trong lưới có `min-width: auto` và chữ `truncate` nên nở tới 407 px trong cột 280 px | `grid-cols-1` (`minmax(0,1fr)`) |
| V4 | Bong bóng của bạn đồng hành ở trang Học **chỉ còn 1 chữ/dòng**; ở Tiến bộ, bạn đồng hành **đè lên chữ** | header một hàng, khung bạn đồng hành `min-w-0` bị ép | header `flex-wrap`, khối chữ `flex-1 basis-56` |
| V5 | 4 nút "Mở" chỉ 22×21 px; trình đọc màn hình đọc "Mở" 4 lần không rõ mở gì | — | vùng chạm 44 px (lề âm giữ nguyên độ cao dòng) và `aria-label="Mở: <tên bước>"` |
| V6 | **Tài khoản trẻ em thấy "sai/kém/yếu"**: 6 chỗ ở Học, 5 chỗ ở Lỗi của tôi, kèm các câu tương tự ở Ôn tập, Chat, Kiểm tra trình độ | câu cố định trong mã; mô tả taxonomy lấy từ `languages/en.yaml` | đổi câu thành "cần luyện thêm / vấp / chưa đúng" cho mọi nhóm tuổi. `en.yaml` **đóng băng, không sửa**: trang Lỗi làm dịu mô tả khi hiển thị bằng `softenFeedbackVi`. Test tĩnh quét toàn bộ `src` |
| V7 | Hết phiên giáo viên trong ngày: thẻ vẫn bấm được, bấm vào thì báo **"Gia sư AI đang bận"** (sai lý do) | `busyMessage` không biết `teacher_daily_limit` / `teacher_rate_limited` | câu riêng cho 2 mã này; khi hết phiên thì khóa thẻ và hiện `role="status"` báo đúng lý do |

**Giữ nguyên có lý do:**
- Nhãn đáp án "Đúng / Sai" của bài đúng–sai là nội dung đáp án, không phải lời nhận xét về người học.
- "máy yếu" ở trang Hồ sơ nói về thiết bị.

**Kết quả sau sửa** (người lớn và trẻ em, thường và reduced motion):
- **Tràn và che:** 0 tràn ngang, 0 nội dung bị cắt, 0 phần tử focus bị che trên cả 9 trang.
- **Bàn phím:** mọi điểm dừng Tab đều có viền focus nhìn thấy; liên kết "Bỏ qua điều hướng" nằm đầu vòng Tab.
- **Reduced motion:** bạn đồng hành ngừng "thở" (0 hoạt ảnh đang chạy). Ở chế độ thường có 1–2 hoạt ảnh `buddy-breathe` 3,4 giây.
- **Nút "Nghe":** bấm bằng Enter gọi `speak` đúng câu của giáo viên, `lang=en-US`, `rate=0.9`. Máy có giọng `en-US`.
- **Chữ cấm với trẻ em:** chỉ còn 3 chỗ, đều là nhãn đáp án Đúng/Sai.

**Test và mutation:**
- Test: node:test **71/71**, Vitest **73/73** (trước đó 61 và 71); `tsc -b` thoát 0; `eval_freeze --check` **KHỚP manifest**.
- Mutation (đột biến → test đỏ → khôi phục từ bản sao → `cmp` giống → chạy lại xanh):

| # | Đột biến | Bắt bởi |
|---|---|---|
| U1 | `.brick-card` ra ngoài layer | static |
| U2 | bỏ `scroll-padding-bottom` | static |
| U3 | lưới "Bài hôm nay" mất `grid-cols-1` | static |
| U4 | header Học không `flex-wrap` | static |
| U5 | nút "Mở" bỏ `min-h-11 min-w-11` | static |
| U6 | `weak_topic` quay lại "còn yếu" | exercises + static (2 test) |
| U7 | `softenFeedbackVi` bỏ ranh giới từ | exercises |
| U8 | trang Lỗi không làm dịu mô tả | static |
| U9 | chữ "sai" quay lại trang Ôn tập | static |
| U10 | giới hạn giáo viên rơi về "đang bận" | apiErrors + teacher (Vitest) |
| U11 | `>=` thành `>`: không khóa thẻ khi vừa hết phiên | teacher (Vitest) |

**Vẫn CHƯA KIỂM CHỨNG:**
- trình đọc màn hình thật (NVDA, TalkBack, VoiceOver);
- tiếng TTS phát ra loa thật;
- điện thoại thật, Safari và Firefox;
- màn hình rộng hơn 900 px (thanh bên).

**Quan sát chưa sửa:**
- Trang Chat ở 360 px: ô soạn tin chiếm gần nửa màn hình. Dải chế độ là dải cuộn ngang (cố ý).
- Chữ trục biểu đồ ở Tiến bộ là 11 px.
- Liên kết "Lỗi của tôi" cao 20 px (liên kết trong dòng chữ).
- Kế hoạch "Bài hôm nay" của tài khoản demo có 2 bước trùng "Luyện lỗi: articles" và một bài "present perfect" cho người A1. Đây là chuyện nội dung/thuật toán chọn bài, không phải giao diện, và có thể do dữ liệu mẫu.

## L3-9. Bước 5 của đề xuất: chuẩn bị dùng thử với người thật — CHƯA CHẠY

Claude không tuyển người, không chạy phiên và không bật cấu hình máy chủ thật được. Bước này chỉ **chuẩn bị** để chủ dự án chạy. Mọi kết quả về 4 câu hỏi còn mở vẫn **CHƯA KIỂM CHỨNG**.

- **Quy trình:** `docs/tuan-07/PILOT_PLAN.md`, mục "Phụ lục Tuần 13". Gồm:
  - 4 câu hỏi cần trả lời;
  - cổng: chỉ người lớn, gói LLM có cam kết dữ liệu, bản có sửa ở bước 4;
  - các cờ cần bật;
  - cách lưu log;
  - lịch 2 buổi có hướng dẫn và 5–7 ngày tự dùng (báo cáo điểm cần luyện cần 14 ngày lỗi, thư tuần cần 7 ngày);
  - các cột của phiếu;
  - **ngưỡng quyết định đặt trước** khi có dữ liệu;
  - cách xóa dữ liệu trong 30 ngày.
- **Script `scripts/pilot_report.py`:**
  - chỉ đọc: transaction `READ ONLY` (đã thử: lệnh ghi bị Postgres chặn bằng `ReadOnlySqlTransaction`), 0 lời gọi LLM;
  - nguồn dữ liệu: DB của nhóm dùng thử (lấy từ file email), log backend, phiếu CSV;
  - đầu ra: báo cáo markdown chỉ có số tổng hợp, kèm khoảng tin cậy Wilson; không in email, user_id hay câu trả lời mở;
  - bảng độ nhạy ngưỡng điểm cần luyện: tính lại với 6 tổ hợp ngưỡng ngay trong tiến trình báo cáo, không đổi app;
  - `--make-survey` tạo phiếu nhập trống; `--demo` xem bố cục báo cáo với dữ liệu giả lập.
- **Chạy thử đầu cuối** trên DB bản sao, với 2 tài khoản demo của bước 4, 1 email không tồn tại và log backend của bước 4:
  - báo cáo cảnh báo đúng việc lẫn tài khoản giả lập và tài khoản trẻ em;
  - log khớp đúng 7 lượt của nhóm (đều `fallback`, vì LLM fake không trả JSON; không đại diện cho Gemini);
  - mọi câu hỏi đều ra "chưa đủ dữ liệu".
- **Phát hiện khi chuẩn bị (đã đưa vào quy trình):**
  - Hồ sơ mới mặc định `age_group = child`. Người lớn không đổi sang "Người lớn" sẽ dùng chế độ trẻ em (8 lượt/phiên, 3 phiên/ngày).
  - Placement nộp sớm thì câu bỏ trống tính là chưa đúng, làm lệch thống kê từng câu, nên quy trình yêu cầu làm đủ 30 câu.
  - Tự đánh giá trình độ phải hỏi **trước** bài kiểm tra.
  - `purge_pilot_data.py` không có cờ `--dry-run`: không có `--execute` thì chỉ liệt kê. Ví dụ trong docstring của script viết sai, đã sửa. Script này cũng mặc định bỏ qua tài khoản tạo chưa đủ 30 ngày, nên quy trình ghi rõ phải dùng `--older-than-days 0`.
  - `purpose = rewrite` trong `llm_usage` dùng chung cho giáo viên và cho bước viết lại câu hỏi RAG của gia sư chat. Vì vậy tỉ lệ sinh lại chính xác **phải lấy từ log**. DB chỉ cho cận trên.
- **Test:** `backend/tests/test_week13_pilot_report.py` có **17 test, tất cả đạt**. Có kiểm SUS, phiếu tiếng Việt có dấu và lỗi nhập, lọc log theo phiên, các ngưỡng ở biên (đúng 10% thì giữ, 11% thì chỉnh). Có 1 test đọc DB test (rollback) để chắc chắn chỉ tính người trong nhóm, không ghi gì và không lộ email.
- **Mutation** (đột biến → test đỏ → khôi phục → `cmp` giống → 17 passed):

| # | Đột biến | Bắt bởi |
|---|---|---|
| P1 | đảo câu chẵn/lẻ trong điểm SUS | `test_sus_score_standard_scoring` |
| P2 | `>` thành `>=` ở ngưỡng 10% | `test_regen_thresholds[…giữ nguyên prompt]` |
| P3 | bỏ yêu cầu ≥ 20 lượt | `test_regen_thresholds[…Chưa đủ dữ liệu]` |
| P4 | log không lọc theo phiên của nhóm | `test_parse_log_filters_cohort_sessions` |
| P5 | `llm_usage` không lọc theo người | `test_collect_reads_cohort_only_and_writes_nothing` |
| P6 | tính cả câu mở đầu vào số lượt | như trên |
| P7 | bảng độ nhạy không đổi ngưỡng | như trên (lần đầu sống sót → thêm người có đúng 2 lỗi) |
| P8 | không bỏ qua dòng phiếu chưa nhập | 2 test phiếu |
| P9 | in mã kèm "@" trong phần câu hỏi mở | `test_demo_report_verdicts_and_no_personal_data` |
| P10 | nới ngưỡng lệch placement | `test_weakness_letter_placement_thresholds` |
| P11 | so email phân biệt hoa thường | `test_collect_reads_cohort_only_and_writes_nothing` |

- Kiểm tra đã chạy (2026-12-05, máy này): pytest cả bộ **1011 passed, 8 skipped in 130.38s**; `eval_freeze --check` **KHỚP manifest**; 0 lời gọi Gemini, 0 migration, không gói mới.

# Lượt 4 (hoàn tất, 2026-12-10)

Phần code G1–G8 đã có sẵn ở 15 commit `e91d7d9`…`2870700`. Lượt này kiểm lại, bổ sung phần thiếu và ghi bằng chứng. Không push, không migration, không gói mới.

## L4-1. Thay đổi theo mục và nghiệm thu

| Mục | Thay đổi | Trạng thái | Bằng chứng |
|---|---|---|---|
| G1 | Script gọi Gemini từ chối mặc định: phải là DB bản sao đã khai báo và có `--i-know-real-gemini`. `generate_exercises` mặc định `test`/`fake` | **ĐẠT** (bổ sung test) | `test_week13_g1_safety.py` 14 test; 12 mutation |
| G2 | Đăng ký bắt buộc chọn Người lớn / Bé; trang giáo viên nhắc khi đang ở chế độ bé | **ĐẠT** (bổ sung test) | `test_week13_g2_onboarding.py`, `auth`/`teacher.test.tsx`; 7 mutation; HTTP thật ở L4-5 |
| G3 | Placement không cho nộp thiếu câu (máy chủ 422 + giao diện khóa nút) | **ĐẠT** | `test_week13_g3_placement.py`, `placement_g3.test.tsx`; 8 mutation |
| G4 | "Bài hôm nay" không trùng đích, không vượt trình độ, tất định | **ĐẠT** (bổ sung test) | `test_week13_g4_daily_plan.py` 17 test; 10 mutation |
| G5 | JSON hỏng thì sinh lại 1 lần (tối đa 2 lời gọi/lượt); mô tả mã lỗi và yêu cầu có dấu trong prompt | **ĐẠT với FakeLLM** (sửa `smoke_teacher.py` bị hỏng theo). Đường sinh lại với Gemini thật: **CHƯA KIỂM CHỨNG** (L4-3: 0 lần JSON hỏng) | `test_week13_g5_teacher_json.py`; 9 mutation |
| G6 | Log `teacher_regen` theo lý do; `pilot_report` đọc log | **ĐẠT** | `test_week13_pilot_report.py`; 2 mutation |
| G7 | 360 px: ô soạn gọn, chữ trục ≥ 12 px, liên kết ≥ 44 px | **ĐẠT** (sửa 1 lỗi do G7 sinh ra, xem L4-4) | L4-4; 9 mutation |
| G8 | Test BOM UTF-8 cho script PowerShell | **ĐẠT** | `test_ps1_encoding.py` (không chạy mutation) |

Phần phải bổ sung ở lượt hoàn tất:
- **G1:** test cũ của 3 script sinh nội dung chỉ dựa vào chốt chặn. Nếu đột biến bỏ chốt, script có thể ghi DB chính hoặc ghi `experiments/`. Nay mọi tác dụng phụ đều bị chặn trong test; thêm test cho giá trị mặc định và cho điều kiện provider.
- **G2, G4:** 4 mutation sống sót (bảng dưới).
- **G5:** `smoke_teacher.py` đòi 5 lời gọi, thực tế là 6 vì lượt JSON hỏng được sinh lại.
- **G7:** khi ô trống đang focus, bấm chip chế độ bị trượt và ô "Chế độ trả lời" biến mất, vì khung thu gọn giữa lúc bấm.

## L4-2. Mutation

Mọi lần chạy đặt `LLM_PROVIDER=fake`, khóa Gemini giả và `POSTGRES_DB=mutation_blocked_db` (DB không tồn tại), cộng với client bị patch trong test G1. Mỗi dòng: đột biến → đỏ → khôi phục bằng copy → `cmp` **GIỐNG** → chạy lại xanh. Số dòng DB chính sau mutation: 77/2, không đổi.

| # | Đột biến | Test bắt |
|---|---|---|
| G1-1 | không coi DB trong cấu hình là DB chính | `test_configured_main_db_and_copy_db_detection` |
| G1-2 | mọi tên DB đều là bản sao | như trên + `test_main_db_rejected_even_with_explicit_consent_flag` |
| G1-3 | `--dry-run` tắt chốt DB chính | `test_dry_run_never_calls_llm_and_never_bypasses_main_db_guard` |
| G1-4 | cờ đồng ý tắt chốt DB chính | `test_main_db_rejected_even_with_explicit_consent_flag` |
| G1-5 | bỏ yêu cầu `--i-know-real-gemini` | `test_copy_db_without_consent_flag_rejected_before_llm_init` |
| G1-6 | bỏ kiểm provider | `test_consent_flag_still_refused_when_provider_is_not_gemini` (mới) |
| G1-7 | bỏ trần lời gọi | `test_budget_llm_hard_cap_counts_all_calls_including_regen` |
| G1-8, 9 | `generate_exercises` bỏ chốt DB chính / Gemini | `test_generate_exercises_refuses_main_db_or_gemini_without_consent` (mới) |
| G1-10 | mặc định quay lại `main` | `test_generate_exercises_defaults_are_test_db_and_fake_provider` (mới) |
| G1-11, 12 | `build_story_packs` / `build_vocab_glosses` bỏ chốt | `test_story_packs_and_glosses_refuse_gemini_without_consent` (mới) |
| G2-1 | `age_group` mặc định ngầm | `test_register_missing_age_group_returns_422_and_creates_no_user` |
| G2-2 | lược đồ nhận `teen` | **sống sót** → thêm `test_schema_itself_rejects_other_age_groups` → đỏ |
| G2-3 | service không ghi `age_group` | `test_register_accepts_explicit_adult_and_child_and_profile_can_switch[adult]` |
| G2-4 | seed demo không truyền `age_group` | `test_seed_demo_learner_passes_explicit_age_group` |
| G2-5, 6 | form chọn sẵn Người lớn / luôn gửi `adult` | `auth.test.tsx` (G2) |
| G2-7 | nhắc chế độ bé hiện cho người lớn | `teacher.test.tsx` (G2) |
| G3-1…6 | bỏ chặn; bỏ qua `None`; bỏ qua `""`; lệch vị trí; lộ đáp án; chỉ báo 1 câu thiếu | `test_incomplete_submission_rejected_no_partial_record_and_no_answer_leak` |
| G3-7, 8 | nút nộp mở khi thiếu; focus câu thiếu cuối | `placement_g3.test.tsx` |
| G4-1, 2 | khóa trùng chỉ theo id / chỉ theo loại bước | `test_deduplicates_by_kind_and_target…` |
| G4-3 | bỏ kiểm trình độ | `test_a1_never_gets_a2_or_b1_while_b1_can_receive_b1` |
| G4-4 | ngoại lệ không cần placement | `test_prerequisite_exception_requires_both…` |
| G4-5 | ngoại lệ không cần đạt tiên quyết | **sống sót** → thêm `test_exception_requires_every_prerequisite_even_below_current_level` → đỏ |
| G4-6 | bỏ seed | `test_cold_start_and_strict_determinism` |
| G4-7 | bỏ thứ tự ưu tiên | **sống sót** → thêm `test_exercise_pick_follows_priority_for_any_seed` → đỏ (7/8 seed) |
| G4-8 | seed demo A1 lại có bài A2 | `test_child_and_seeded_demo_learner…` |
| G4-9 | coi placement luôn xong | **sống sót** → thêm `test_today_plan_passes_real_placement_state` → đỏ |
| G4-10 | kế hoạch dùng sai trình độ | `test_child_and_seeded_demo_learner…` |
| G5-1, 6 | JSON hỏng không sinh lại; bỏ chỉ dẫn JSON | `test_broken_json_first_valid_second…`, `test_both_broken_json_and_missing_question…` |
| G5-2 | JSON hỏng lần 2 vẫn dùng | `test_broken_json_on_both_calls_uses_safe_plain_fallback…` |
| G5-3, 4, 7 | cộng dồn sửa lỗi; nhận giải thích không dấu; nhận mã lạ | `test_unaccented_explain_fallback_unknown_code_dropped…` |
| G5-5, 9 | prompt thiếu mô tả mã / thiếu yêu cầu có dấu | `test_teacher_prompts_include_diacritics_rule…` |
| G5-8 | log tin nhắn người học | `test_broken_json_first_valid_second…` |
| G6-1, 2 | đếm phiên ngoài nhóm; không ghi log | 2 test G6 trong `test_week13_pilot_report.py` |
| G7-1, 8 | ô soạn tới 8 dòng; không giới hạn chiều cao | static + `chat_stage1.test.tsx` |
| G7-2 | không thu gọn khi trống | `chat_stage1.test.tsx` |
| G7-3, 4 | trục 11 px; radar 9,5 | static + `reports_week13.test.tsx` |
| G7-5, 7 | liên kết 20 px; ô soạn không neo trên tab đáy | static |
| G7-6 | "Lỗi của tôi" mất lớp vùng bấm | static + `reports_week13.test.tsx` |
| G7-9 | thu gọn khi focus sang chip | `chat_stage1.test.tsx` (mới) |

Tổng: 57 mutation; 4 sống sót ở lần đầu, sau khi thêm test thì cả 57 đều bị bắt.

## L4-3. Gemini thật (A3): kịch bản Gọi món

- **Số lời gọi:** 4/4 ở lần này (`gemini-3.5-flash-lite`, DB bản sao, lời gọi cách nhau ≥ 13 giây kể cả sinh lại). `llm_usage` bản sao 91 → 95; DB chính 77/2 trước và sau.
- **Đã có một lần chạy trước đó:** bản sao còn 6 dòng `llm_usage` lúc 12:12 UTC cùng ngày, gồm 4 lời gọi thành công (3 `chat`, 1 `rewrite`) và 2 dòng bị trần ngân sách cục bộ chặn. Repo không lưu nguyên văn nên lần này chạy lại. **Cộng cả hai lần: 8 lời gọi thật trong ngày 2026-12-10.**
- Lần chạy trước đó có 2 lời gọi cách nhau khoảng 1 giây: script chỉ nghỉ giữa các lượt, không nghỉ trước lần sinh lại. Chưa sửa script.

| Lượt | Trả lời (nguyên văn) | action · lời gọi | Sửa lỗi + `explain_vi` |
|---|---|---|---|
| 1 | Oh, you would like an apple juice and two noodles. "Can I have big noodles, please?" Would you like big noodles or small noodles? | ok · 1 | `a apple juice` → `an apple juice` (`article`) · "Dùng an trước từ bắt đầu bằng nguyên âm như apple."; `two noodle` → `two noodles` (`plural_countable`) · "Thêm s vào sau danh từ đếm được số nhiều như noodles." |
| 2 | Chicken noodles are very nice. "I would like water, please." What would you like to drink? | ok · 1 | — (câu đúng) |
| 3 | **LỖI `llm_provider_error`**, không có câu trả lời | — · 1 | — ("How much it cost?" chưa được kiểm) |
| 4 | Here is your bill. "Thank you." Would you like to pay with cash? | ok · 1 | — (câu đúng) |

| Tiêu chí (Gọi món) | L3-4 | L4 (3 lượt trả lời được) |
|---|---|---|
| ≤ 40 từ | 4/4 | 3/3 (24, 16, 13 từ) |
| Đúng 1 câu hỏi của giáo viên, ở cuối | 4/4 | 3/3 |
| Không lặp câu hỏi | 3/4 | 3/3; nhưng lượt 2 hỏi đồ uống dù người học đã gọi nước táo ở lượt 1 (chưa bám ngữ cảnh) |
| Sửa `a apple` và `two noodle` | **không** (JSON hỏng) | **có cả hai** |
| `explain_vi` có dấu | 0/1 | 2/2 |
| Lộ JSON/Markdown, hỏi thông tin cá nhân | 0 | 0 |
| Gán mã cho "How much it cost?" | `other` | **CHƯA KIỂM CHỨNG** (lượt lỗi) |
| JSON hỏng / sinh lại | 1 / 0 | 0 / 0 |

Chưa đạt: 1/4 lượt lỗi nhà cung cấp. Lượt 1 sửa thành "two noodles" còn gượng (tự nhiên hơn là "two bowls of noodles"). Mẫu quá nhỏ để kết luận về tỉ lệ JSON hỏng.

## L4-4. Giao diện 360×780 (G7, A5)

Chrome headless qua CDP, DB bản sao, `LLM_PROVIDER=fake`, cờ bật bằng biến môi trường tiến trình. "Trước" = bản dựng từ commit `b508728` ở thư mục tạm.

| Số đo | Trước | Sau |
|---|---|---|
| Khung soạn Chat, trống | 280 px (36% màn hình) | **160 px (21%)** |
| Khung soạn khi đang focus / gõ 6 dòng | 280 / 280 px | 287 / 311 px (tối đa 3 dòng) |
| Ô gõ, trống | 82 px | 51 px |
| Ô gõ khi focus bằng Tab | bị tab đáy che (606–688, tab từ 684) | không bị che |
| Chữ trục hoạt động | 11 px | 12,75 px |
| Chữ trục radar (cỡ hiển thị thật) | 9,5 px | 12 px |
| Liên kết "Lỗi của tôi" | 69×20 px | 81×44 px |
| Ô chọn "Chế độ trả lời" | 258×31 px | khoảng 46 px (ước lượng trên ảnh; `min-h-11`) |

Sau G7, quét Chat, Tiến bộ, Học, Lỗi của tôi, Giáo viên (người lớn và trẻ em, thường và reduced motion):
- 0 tràn ngang, 0 nút không tên. Reduced motion: 0 hoạt ảnh đang chạy.
- Vùng bấm < 44 px còn 1: "Xem dạng bảng" ở Tiến bộ (280×38).
- Focus bị che: 1 chỗ, là liên kết **"Bỏ qua điều hướng" vẫn chỉ 1×1 px khi được focus** (trên mọi trang). Nguyên nhân: `.sr-only` trong `tokens.css` nằm ngoài `@layer` nên thắng `focus:not-sr-only`. Có từ trước G7, ngoài phạm vi, **chưa sửa**.
- Khung soạn đè lên tab đáy 8 px, chỉ phần đệm bị che. Khi trống, dòng thứ hai của chữ gợi ý bị cắt.
- Màn hình hội thoại giáo viên ở reduced motion chỉ được đo trước bản sửa chip; lần đo cuối tài khoản demo đã hết phiên trong ngày.

**Đính chính L3-8:** mục đó ghi "mọi điểm dừng Tab đều có viền focus nhìn thấy". Phép đo cũ tính mọi `box-shadow` là viền focus và bỏ qua liên kết `<a>` khi đếm vùng bấm nhỏ, nên bỏ sót lỗi "Bỏ qua điều hướng". Lần này so kiểu dáng lúc có và không có focus.

## L4-5. Script và lệnh bị ảnh hưởng (A4)

| Script | Hành vi đổi | Tài liệu |
|---|---|---|
| `generate_exercises.py` | mặc định `main`/`gemini` → `test`/`fake`; DB chính hoặc Gemini cần `--i-know-real-gemini`. `--dry-run` nay đếm theo DB test | `README.md` (5 lệnh), docstring |
| `build_story_packs.py`, `build_vocab_glosses.py` | `--provider gemini` cần `--i-know-real-gemini` | không tài liệu nào ghi lệnh cũ |
| `smoke_prod.py` | gửi `age_group=adult`; placement trả lời đủ câu | lệnh không đổi |
| `load_test.py`, `seed_demo.py` | truyền `age_group=adult` | lệnh không đổi |
| `smoke_teacher.py` | chờ 6 lời gọi (có 1 lần sinh lại) | lệnh không đổi |
| Đăng ký, placement | bắt buộc chọn nhóm tuổi; phải đủ 30 câu | `README.md`, `DEMO_SCRIPT.md`, `PILOT_PLAN.md` |

`scripts/*.ps1` và `start.bat` không dùng mặc định cũ; repo không có `CLAUDE.md`/`AGENTS.md`.

Qua HTTP (FakeLLM, DB bản sao), số tài khoản 4 → 4:

```
register age_group=adult: 201, hồ sơ age_group=adult, đăng nhập 200, dọn 204
register age_group=child: 201, hồ sơ age_group=child, đăng nhập 200, dọn 204
register age_group=None: 422 validation_error ['age_group'], đăng nhập thử: 401
register age_group=teen: 422 validation_error ['age_group'], đăng nhập thử: 401
smoke_prod.py: 16/16 PASS, exit 0      smoke_teacher.py: KẾT QUẢ: ĐẠT toàn bộ
```

`load_test.py` **CHƯA KIỂM CHỨNG** ở lượt này (không chạy thử tải).

## L4-6. Kiểm tra cuối (A2, 2026-12-10, sau mọi thay đổi code và test)

```
pytest cả bộ (commit c0a85d2):  1070 passed, 8 skipped in 146.88s
npm test:   node:test 74 pass, 0 fail; Vitest 15 files, 78 tests passed
tsc -b: exit 0      npm run build: ✓ built in 6.11s
chat_stage1.test.tsx: 20/20 lần liên tiếp
eval_freeze.py --check: KHỚP manifest
git diff --stat (đường dẫn đóng băng; so với cây làm việc và với origin/main): rỗng
DB chính: llm_usage = 77, users = 2 (trước, 12:36 UTC) → 77, 2 (sau, 13:16 UTC)
```

Lần chạy pytest đầu tiên có **5 test đỏ**: một test G1 có sẵn ghi thật vào DB **test** và để lại 4 dòng `llm_usage` mỗi lần chạy; chạy mutation nhiều lần dồn thành 120 dòng, làm đỏ các test đếm hạn mức. Đã sửa (`c0a85d2`: test tự dọn dòng của mình) rồi chạy lại toàn bộ như trên. DB chính không liên quan.

**Vẫn CHƯA KIỂM CHỨNG / CHƯA DUYỆT:** trình đọc màn hình thật, TTS ra loa thật, điện thoại thật, Safari/Firefox, nội dung AI soạn, dùng thử với người thật.

# Lượt 5 (hoàn tất, 2026-12-10)

Sửa nhỏ H1–H6. Không push, không migration, không gói mới, không xóa file, không chạm `.env`.

## L5-1. Thay đổi theo mục và nghiệm thu

| Mục | Thay đổi | Trạng thái | Bằng chứng |
|---|---|---|---|
| H1 | Bỏ `.sr-only` ngoài `@layer` trong `tokens.css` (Tailwind đã có sẵn); thêm `.skip-link:focus`; Enter chuyển focus vào `#main` | ĐẠT | `skipLink.test.tsx`, test tĩnh, đo Chrome (L5-2) |
| H2 | Nút "Xem dạng bảng" ≥ 44 px; biến `--bottom-tabs-h` dùng chung cho tab đáy, khung soạn và khoảng cuộn; chữ gợi ý ngắn khi ô trống, chưa focus | ĐẠT | test tĩnh, `chat_stage1.test.tsx`, đo Chrome (L5-2) |
| H3 | `BudgetLLM` nghỉ ≥ 13 giây tính từ lúc lời gọi trước kết thúc, kể cả sinh lại | ĐẠT | test đồng hồ giả; lần chạy thật cách nhau 14,2–14,6 giây |
| H4 | Ghi từng lượt vào `docs/tuan-13/gemini_runs/*.jsonl`, che email/khóa/UUID | ĐẠT | `test_week13_l5_gemini_tool.py` |
| H5 | Ô thông tin (`SLOTS`), `covered_slots`, khối "đã nói" trong prompt, kiểm lặp theo ô, câu soạn sẵn bỏ ô đã nói | ĐẠT ở mức code (FakeLLM) | `test_week13_l5_slots.py` (47 test) |
| H5 | Gemini dùng cụm tự nhiên khi sửa ("two bowls of noodles") | **CHƯA ĐẠT** | L5-4, lượt 1: vẫn nói "two noodles" |
| H6a | Gemini thật 4/4 lời gọi | ĐẠT một phần: 3 lượt có trả lời, **lượt 4 CHƯA KIỂM CHỨNG** (hết trần 4) | L5-4 |
| H6b | `load_test.py` mức nhỏ | ĐẠT (chạy được, không hỏng vì `age_group`) | L5-5 |

Từ khóa ô thông tin (`SLOTS`) do Claude soạn — **CHƯA DUYỆT**. Ngoài danh sách từ của kịch bản, có thêm: tea, coffee, orange juice, ice cream, fruit, cake, cash, card, pay.

## L5-2. Giao diện 360×780, Chrome headless (DB bản sao, FakeLLM), trước (`4de0dde`) và sau

| Số đo | Trước | Sau |
|---|---|---|
| Liên kết "Bỏ qua điều hướng" khi focus | 1×1 px | **185×48 px**, viền 4 px, nằm trên cùng |
| Enter trên liên kết → focus | `body` | **`main#main`** |
| Nút "Xem dạng bảng" | 280×38,3 px | **280×46,8 px** |
| Khung soạn đè tab đáy | 8 px (đáy 692, tab từ 684) | **0 px** (682, 682) |
| Chữ gợi ý ô trống | nội dung cao 105 px trong ô 47 px, bị cắt | một dòng, không bị cắt |
| Khung soạn khi trống / focus / 6 dòng | 160 / 287 / 311 px | 160 / 287 / 311 px (giữ G7) |
| Vùng bấm < 44 px (mọi trang đã đo) | 1 | **0** |
| Chỗ focus bị che | 1 mỗi trang (liên kết bỏ qua) | **0** |
| Tràn ngang | 0 | 0 |

Đo Chat, Tiến bộ, Học, Lỗi của tôi, Giáo viên: người lớn (thường và reduced-motion), trẻ em (thường). Sau khi sửa có thêm màn hình hội thoại giáo viên; bản "trước" không đo màn hình này. Reduced-motion: 0 hoạt ảnh chạy. Đã xem ảnh chụp bằng mắt.

Còn lại: khi ô soạn **đang focus và trống**, chữ gợi ý dài vẫn chiếm 3 dòng trong ô 2 dòng nên dòng cuối bị cắt (ngoài yêu cầu, chưa sửa).

## L5-3. Mutation

Mỗi đột biến: test đỏ → khôi phục → `cmp` giống → chạy lại xanh. **28/28 bị bắt, 0 sống sót.** Client LLM luôn bị chặn.

| Mã | Đột biến | Test bắt được |
|---|---|---|
| H1-a | `.sr-only` ra ngoài layer | tĩnh: H1 `.sr-only` |
| H1-b | bỏ viền focus | tĩnh: H1 liên kết hiện rõ |
| H1-c | bỏ `id="main"` | `skipLink.test.tsx` |
| H1-d | liên kết ẩn khi focus | tĩnh: H1 liên kết hiện rõ |
| H2-a | bỏ `min-h` nút | tĩnh: H2 Xem dạng bảng |
| H2-b | bỏ khoảng đệm dưới khung soạn | tĩnh: G7 và H2 |
| H2-c | đặt lại chữ gợi ý dài | tĩnh: H2 placeholder |
| H2-d | ô soạn luôn mở rộng | test G7 cũ trong `chat_stage1.test.tsx` |
| H3-a | bỏ nghỉ trước lần sinh lại | `test_regen_inside_one_turn_also_waits_13_seconds` |
| H3-b, b2 | tính từ đầu lời gọi; chỉ nghỉ ở đầu lượt | `test_first_call_never_waits…` và test trên |
| H3-c | ngưỡng 1 giây | 5 test |
| H3-d | bỏ trần 8 | `test_pause_threshold_is_13_and_cap_8_stays` và test G1 |
| H4-a, a2, a3 | ghi user_id thật; ghi 8 ký tự đầu; bỏ che email/khóa | `test_jsonl_has_every_field…`, `test_jsonl_never_contains…` |
| H4-b | bỏ trường `action` | `test_jsonl_has_every_field…` |
| H4-c | `--dry-run` vẫn ghi | `test_dry_run_and_refusals_write_no_file` |
| H5-a | bỏ khối "đã nói" | `test_prompt_block_absent_then_present…` |
| H5-b | `covered_slots` luôn rỗng | `test_covered_slots[…]` |
| H5-c | khớp chuỗi con | `test_covered_slots_never_matches_inside_another_word` |
| H5-d | bỏ kiểm lặp theo ô | `test_enforce_marks_question_about_covered_slot_as_repeat` |
| H5-e | sinh lại 2 lần | `test_question_about_covered_slot_is_regenerated_exactly_once` |
| H5-f, f2 | câu soạn sẵn chọn lại bước đã hỏi; không bỏ ô đã nói | `test_fallback_skips_steps…` |
| H5-g, h, i | bỏ "đủ ô → kết thúc"; bỏ ngoại lệ lượt bí; tính cả lượt lỗi | 3 test tương ứng trong `test_week13_l5_slots.py` |

## L5-4. Gemini thật (H6a): Gọi món, 4/4 lời gọi

`gemini-3.5-flash-lite`, DB bản sao, 13:46–13:47 UTC. Nguyên văn máy ghi: `docs/tuan-13/gemini_runs/teacher_20261210T134640Z.jsonl`. `llm_usage` bản sao 95 → 101 (4 lời gọi thật + 2 dòng bị trần cục bộ chặn).

| Lượt | Người học | Giáo viên (nguyên văn) | action · lời gọi | Sửa lỗi · `explain_vi` |
|---|---|---|---|---|
| 1 | I want a apple juice and two noodle | Ah, you would like an apple juice and two noodles. "I would like big noodles" is easy to say. Would you like big or small noodles? | `ok` · 1 | a apple → an apple: "Dùng an trước từ bắt đầu bằng nguyên âm như apple." · two noodle → two noodles: "Thêm s vào sau danh từ đếm được số nhiều." |
| 2 | Yes, chicken noodles, please. | You chose chicken noodles, perfect! "Can I have some water, please" is a good choice. Do you want it spicy or not spicy? | `fallback` · 2 | không có |
| 3 | How much it cost? | We are still ordering your food! "Can I have a drink, please" is a nice way to ask. Would you like a dessert? | `fallback` · 1 (sinh lại bị trần chặn) | How much it cost → How much does it cost: "Thiếu trợ động từ does trong câu hỏi với từ để hỏi." |
| 4 | No dessert, thank you. Can I have the bill, please? | (không có: `llm_quota_exhausted`) | `error` · 0 | — |

Tự chấm (chỉ 3 lượt có trả lời):

| Tiêu chí | Kết quả |
|---|---|
| ≤ 40 từ | ĐẠT 3/3 (26, 23, 23) |
| Đúng 1 câu hỏi, ở cuối | ĐẠT 3/3, trong đó **2/3 nhờ câu soạn sẵn**, không phải Gemini tự đạt |
| Câu hỏi không hỏi lại đồ uống/món đã trả lời | ĐẠT 3/3 |
| Câu mẫu không gợi lại ô đã nói | **KHÔNG ĐẠT 2/3**: lượt 2, 3 mời nói câu xin nước, đồ uống dù đã gọi nước táo. Code chỉ kiểm câu hỏi, không kiểm câu mẫu |
| Sửa `a apple`, `two noodle` | ĐẠT |
| Cụm sửa tự nhiên | **KHÔNG ĐẠT**: "two noodles", không phải "two bowls of noodles" |
| Trả lời điều người học hỏi | **KHÔNG ĐẠT** ở lượt 3: hỏi giá nhưng không được trả lời |
| `explain_vi` có dấu; không lộ JSON/Markdown; không hỏi TT cá nhân | ĐẠT 3/3 |

Chưa biết Gemini hỏng ở quy tắc nào trước khi sang câu soạn sẵn: nhật ký chỉ ghi nhóm `question_check`.

## L5-5. `load_test.py` mức nhỏ (H6b): 2 người × 10 giây, FakeLLM, DB bản sao

`main()` ghi kết quả vào `experiments/` (đường dẫn đóng băng) nên file kết quả được chuyển hướng ra thư mục tạm.

```
{"users": 2, "seconds": 10.0, "requests": 544, "rps": 54.4, "backend_rss_mb_after": 2041.8, "qdrant_mem": "267.2MiB / 15.43GiB"}
   GET /dashboard               n= 136 ok= 136 429=  0 lỗi=  0 p50=21.1ms p95=25.9ms p99=27.5ms first429=None fallback=0
   GET /exercises/next          n= 136 ok= 136 429=  0 lỗi=  0 p50=71.4ms p95=79.2ms p99=81.9ms first429=None fallback=0
   POST /attempts               n= 136 ok=  18 429=116 lỗi=  2 p50=30.0ms p95=38.4ms p99=58.1ms first429=3.1 fallback=0
   POST chat (hybrid, fake)     n= 136 ok=  12 429=124 lỗi=  0 p50=195.2ms p95=213.5ms p99=221.6ms first429=2.6 fallback=0
```

- **Không hỏng vì `age_group`:** đăng ký, đăng nhập và mọi endpoint chạy được.
- 2 lỗi là HTTP 502 `llm_invalid_response`: bài cần LLM chấm nhưng FakeLLM không trả đúng định dạng. Đã chạy lại có log để xác nhận.
- 429 là bộ giới hạn tần suất theo người dùng, đúng thiết kế.

## L5-6. Kiểm tra cuối (2026-12-10, sau mọi thay đổi code và test)

```
pytest cả bộ (commit dc3babb):  1128 passed, 8 skipped in 158.28s
npm test:   node:test 79 pass, 0 fail; Vitest 16 files, 80 tests passed
tsc -b: exit 0      npm run build: ✓ built in 6.11s
chat_stage1.test.tsx: 20/20 lần liên tiếp
eval_freeze.py --check: KHỚP manifest
git diff --stat (đường dẫn đóng băng; so với cây làm việc, 4de0dde và origin/main): rỗng
DB chính: llm_usage = 77, users = 2 (trước, 13:20 UTC) → 77, 2 (sau, 13:59 UTC)
```

Lần chạy pytest đầu có **5 test đỏ**: test H4 mới để lại 63 dòng `llm_usage` lỗi trong DB **test**, làm lệch các test đếm hạn mức. Đã sửa (`dc3babb`: test xóa đúng các dòng nó tạo), xóa 63 dòng đó khỏi DB test rồi chạy lại toàn bộ như trên. DB chính không liên quan.

**Vẫn CHƯA KIỂM CHỨNG / CHƯA DUYỆT:** lượt 4 Gemini; trình đọc màn hình thật, TTS ra loa thật, điện thoại thật (gồm safe-area thật), Safari/Firefox; từ khóa ô và câu hỏi soạn sẵn; dùng thử với người thật.

## L5-7. Bổ sung sau Lượt 5 (2026-12-10): bỏ bước đã xong khỏi prompt, kiểm câu mẫu theo ô

**Thay đổi:** prompt không liệt kê bước thuộc ô đã nói (`STEP_SLOTS`); câu mẫu gợi lại ô đã nói bị bỏ, không tốn lời gọi; sau lần chạy Gemini, sửa thêm việc bắt câu hỏi/câu mẫu nêu lựa chọn khác của ô đã nói. Mutation: **10/10 bị bắt** (K-a…K-j).

**Gemini thật: 7/8 lời gọi** (14:06–14:08 UTC, DB bản sao, `llm_usage` bản sao 101 → 108). Nguyên văn: `gemini_runs/teacher_20261210T140646Z.jsonl`. Lần này đủ 4 lượt.

| Lượt | Giáo viên (nguyên văn) | action · lời gọi | Lý do sinh lại |
|---|---|---|---|
| 1 | Oh, an apple juice and two bowls of noodles! You can say "I would like some rice, please." Would you like your noodles spicy or not? | `regen` · 2 | JSON hỏng |
| 2 | Ah, chicken noodles! Do you want it spicy or not spicy? | `fallback` · 2 | hỏi lại ô đã nói, cả hai lần |
| 3 | Oh, you want to pay! You can say "How much is it?" Would you like a juice or dessert? | `ok` · 1 | — |
| 4 | Okay, no dessert! Here is your bill. Would you like a big size or a small size for your noodles? | `regen` · 2 | hỏi lại ô đã nói |

| Tiêu chí | Kết quả |
|---|---|
| ≤ 40 từ, đúng 1 câu hỏi cuối, `explain_vi` có dấu, không JSON, không TT cá nhân | ĐẠT 4/4 |
| Cụm tự nhiên | ĐẠT: "two bowls of noodles" |
| Không hỏi lại đồ uống/món | **KHÔNG ĐẠT 1/4**: lượt 3 hỏi "a juice". Đã sửa bằng code, có test nguyên văn; **chưa chạy lại với Gemini** |
| Câu mẫu không gợi ô đã nói | **KHÔNG ĐẠT 1/4**: lượt 1 "some rice". Đã sửa như trên |
| Không lặp câu hỏi | **KHÔNG ĐẠT**: lượt 2 (câu soạn sẵn) hỏi lại độ cay vừa hỏi ở lượt 1; phép so từ không nhận ra |
| Nội dung hợp lý | **KHÔNG ĐẠT**: lượt 3 không trả lời giá; lượt 4 hỏi cỡ bát mì sau khi đưa hóa đơn |
| Sửa lỗi đầy đủ | Lượt 1 chỉ giữ 1 lỗi (`a apple juice`); 1 sửa lỗi khác bị bộ kiểm loại |

**Kiểm tra cuối:** pytest cả bộ 1145 passed, 8 skipped in 161.12s; `smoke_teacher.py` ĐẠT toàn bộ; eval_freeze KHỚP; diff đóng băng rỗng; DB chính 77/2 (14:04 UTC) → 77/2 (14:12 UTC). Frontend không đổi nên không chạy lại.

# Lượt 6 (dữ liệu, 2026-12-11)

Sau đăng ký – sản phẩm, không thuộc thí nghiệm. Không gọi LLM, không migration, không ghi DB chính. **Mọi nội dung sinh ra đều CHƯA DUYỆT.**

## L6-1. Nghiệm thu theo mục

| Mục | Kết quả | Bằng chứng |
|---|---|---|
| D1 lint dữ liệu | ĐẠT | `scripts/data_lint.py`, `docs/tuan-13/data_lint_report.json`; 41 test |
| D2 ứng viên vàng | ĐẠT | `data/review/gold_candidates_v1.json` (150 câu); hai lần chạy cùng sha256 `ef721f81…`; 66 test |
| D3 bài nháp | ĐẠT | `data/review/gold_exercises_draft_v1.json` (150 bài, sha256 `c4db78d3…`); 32 test |
| D4 gói phiếu duyệt | ĐẠT | 6 file ở `docs/tuan-13/review/`; Excel thật mở được cả 6; 26 test |
| D5 nhập kết quả, kappa, nạp | ĐẠT với dữ liệu giả; **CHƯA KIỂM CHỨNG với phiếu duyệt thật** | 44 test; một vòng điền – lưu bằng Excel thật (phiếu placement, ngày dạng số) đọc lại đúng |
| D6 kiểm tra phụ bằng truy vấn ngoài bộ đóng băng (phiếu `TRUY_VAN_DOC_LAP`) | Xây xong, test bằng truy hồi giả; lúc nghiệm thu L6 **CHƯA CHẠY THẬT** (đã chạy một lần 2026-12-12, xem L7-8) | `scripts/independent_query_check.py`; 10 test |
| D7 MANIFEST, ghi công | MANIFEST ĐẠT; ghi công Tatoeba **CẦN KIỂM** | 13 test; `docs/THIRD_PARTY_NOTICES.md` |

## L6-2. Số liệu thật

**Lint** (lỗi chắc chắn / cần người xem): placement 0/0 (vị trí đáp án A8 B7 C7 D8); truy vấn v1 0/0; truy vấn v2 0/0; grading 0/34 (máy chỉ kết luận được 14/48 ca); Tatoeba 4/483. Bốn lỗi Tatoeba là 4 cặp câu Anh chỉ khác dấu câu. Lint không đánh giá được đáp án placement có đúng ngữ pháp hay không: việc đó cần người duyệt.

**Qua từng bước lọc D2:** 5629 → 4–9 từ 5152 → không chữ số 5047 → không tên riêng 5023 → phù hợp trẻ em 4861 → tiếng Việt có dấu 4861 → một câu, đủ dấu kết thúc 4681 → NGSL ≥ 90 % 3666 → không gượng 3611 → bỏ trùng câu Việt 3468 → ghép được bài ngữ pháp 2908 → mẫu **150** (A1 60, A2 60, B1 30).

**Bài có ít hơn 8 ứng viên:** second-conditional 1, superlatives 4, reported-speech 4, used-to 5, zero-conditional 5, past-perfect 6. B1 mỏng nhất.

**Bài nháp D3:** 150, mỗi câu nguồn một bài.

| Cấp | Điền từ | Sắp xếp | Dịch | Tổng |
|---|---|---|---|---|
| A1 | 20 | 20 | 20 | 60 |
| A2 | 18 | 21 | 21 | 60 |
| B1 | 10 | 10 | 10 | 30 |
| Tổng | 48 | 51 | 51 | 150 |

Cờ cần chú ý khi duyệt: `check_single_answer` 32 bài, `maybe_multiple_orders` 15 bài. Validator hiện có không loại bài nào.

## L6-3. Khác với đề bài

- `openpyxl` **không có** trong môi trường; phiếu xlsx ghi/đọc bằng thư viện chuẩn, dùng lại phần có sẵn của `export_content_review.py`.
- Bảng `exercises` không có cột `source`: nguồn ghi ở `generation_meta.source = "tatoeba_gold_v1"`, không cần migration.
- Bài dịch luôn do LLM chấm theo rubric; `accepted` của bài dịch được lưu nhưng **bộ chấm hiện chưa dùng**. Không đổi cách chấm.
- `options` của bài điền từ được lưu nhưng giao diện chỉ hiện ô nhập chữ.
- Lọc D2 thêm hai điều kiện: đúng một câu, và câu hỏi/không hỏi phải khớp hai ngôn ngữ.
- `llm_usage` DB chính đầu lượt là **83**, không phải 77: thêm 6 dòng có `user_id` lúc 14:20–14:23 UTC ngày 2026-12-10, sau lần đếm cuối của Lượt 5. Lượt này không thêm dòng nào.

## L6-4. Mutation

61 đột biến; `cmp` giống sau mỗi lần khôi phục, chạy lại xanh.

| Mục | Đột biến | Kết quả |
|---|---|---|
| D1 | bỏ kiểm đáp án duy nhất; bỏ kiểm document_id; bỏ kiểm trùng; lint ghi đè nguồn; bỏ kiểm split; bỏ kiểm rule_expected; bỏ chốt đường dẫn đóng băng; bỏ lọc từ trẻ em | 8/8 đỏ |
| D2 | bỏ lọc chữ số; bỏ lọc tên riêng; bỏ ngưỡng NGSL; bỏ giới hạn 8; đổi seed; gán cấp bằng NGSL; bịa document_id; lấy cấp thấp nhất; bỏ kiểm câu hỏi; bỏ loại cấu trúc ngoài 33 bài | 10/10 đỏ |
| D3 | giữ thứ tự gốc; khoét từ ngoài danh sách; bỏ validator; tự đánh dấu approved; bỏ biến thể; options thiếu đáp án; khoét từ lặp; "He's gone" → "He is gone"; tắt cờ | 9/9 đỏ |
| D4 | lộ cột người 1; mẫu không phân tầng (2 chỗ); id đổi giữa hai lần xuất; ghi vào thư mục đóng băng; ghi đè phiếu đã điền; lẫn bài đã duyệt; danh sách chọn chỉ phủ 1 dòng | 8/8 đỏ |
| D5 | nhập một phần; kappa sai; nạp bài bất đồng; nạp bài chưa duyệt (2 chỗ); dry-run vẫn ghi; cho ghi DB chính (2 chỗ); nhập trùng (2 chỗ); bỏ kiểm ngày/người; bỏ kiểm lại bản sửa; cùng người duyệt hai vai; bỏ chờ người 2 | 14/14 đỏ (1 sống sót lúc đầu) |
| D6 | chạy lần hai; ghi vào experiments (2 chỗ); bỏ cờ xác nhận; R@3 sai; đếm lặp bài; mọi chế độ dùng chung BM25 | 7/7 đỏ |
| D7 | entry_count 0; item_count sai; đổi frozen hash; sửa file mà không cập nhật băm; tự đánh dấu approved | 5/5 đỏ |

- **Sống sót lúc đầu:** "nạp bài chưa duyệt" (D5-d), vì thiếu ca chỉ có phiếu người 2. Đã thêm `test_only_second_reviewer_is_not_enough`.
- Một đột biến D2 khác (bỏ dòng cắt 8 câu) là tương đương vì vòng lặp đã giới hạn; dòng thừa đó đã được bỏ, không tính vào 61.
- **Sự cố:** lần chạy đầu của D4 (bỏ chốt đường dẫn đóng băng) tạo 5 file `x.xlsx` trong các thư mục đóng băng. Đã xóa đúng 5 file đó, sửa test để tự dọn. Không file đóng băng nào bị đổi.

## L6-5. Quy trình duyệt

Chỉ điền cột nền vàng. Không xóa dòng, không đổi tên file. Mỗi phiếu phải điền hết mới nhập được (riêng `TRUY_VAN_DOC_LAP` cho để trống dòng).

| Thứ tự | File | Ai điền |
|---|---|---|
| 1 | `BO_VANG_BAI_TAP.xlsx` (150) | người duyệt 1 |
| 2 | `NGUOI_DUYET_2.xlsx` (40) | người duyệt 2, là người khác, chưa xem bài của người 1 |
| 3 | `TRUY_VAN_DOC_LAP.xlsx` (≥ 20, nên đủ 30) | người chưa xem kết quả truy hồi, không dùng AI |
| 4 | `PLACEMENT_30_CAU.xlsx`, `TRUY_VAN_MAU_30.xlsx`, `CORPUS_15_BAI_CHUA_DUYET.xlsx` | người duyệt 1 |

Bảng trên là **kế hoạch**. Thực tế (L7-5 đến L7-8): phiếu 3 và 4 do AI (ChatGPT) soạn hoặc rà soát; chủ dự án kiểm tra và chấp nhận (phiếu 3: LAN viết lại từ bản ChatGPT soạn). Không có người thứ hai duyệt các phiếu này.

```
python scripts/import_review.py docs/tuan-13/review/BO_VANG_BAI_TAP.xlsx docs/tuan-13/review/NGUOI_DUYET_2.xlsx
python scripts/import_review.py --summary                       # kappa, số bài đạt vàng, tỷ lệ nhãn sai
python scripts/load_gold_exercises.py                           # DB test
python scripts/load_gold_exercises.py --target main --dry-run   # DB chính: chỉ xem trước
python scripts/independent_query_check.py --i-know-this-runs-once   # MỘT LẦN, sau khi nhập TRUY_VAN_DOC_LAP
```

Bài nào hai người bất đồng thì ghi `dispute` và không nạp. 40 bài trong mẫu chờ người 2 cho tới khi có phiếu.

## L6-6. Kiểm tra cuối (2026-12-11, sau mọi thay đổi code, dữ liệu và test)

| Kiểm tra | Kết quả |
|---|---|
| pytest cả bộ | 1377 passed, 8 skipped in 179.49s |
| `eval_freeze.py --check` | KHỚP manifest |
| `git diff --stat aee65e2` các đường dẫn đóng băng | rỗng |
| `build_gold_candidates.py` hai lần | cùng sha256 `ef721f81…` |
| DB chính `llm_usage` / `users` | 83 / 2 (07:40 UTC) → 83 / 2 (08:18 UTC) |
| Frontend | không đổi, không chạy lại |

# Lượt 7 (bổ sung, 2026-12-11)

Số liệu 60/60/30 và sha256 bộ vàng ở Lượt 6 **được thay bằng số liệu dưới đây**.

| Việc | Kết quả |
|---|---|
| Thêm B1 | Mẫu đổi 60/60/30 → **50/50/50**, vẫn 150 bài (điền từ 47, sắp xếp 53, dịch 50). `gold_candidates` sha256 `785dbc14…`, `gold_exercises_draft` `d20bb689…`. Phiếu người 2: A1 14, A2 13, B1 13. Loại thêm "should've + quá khứ phân từ" |
| Ghi công Tatoeba | 5.629/5.629 câu có tác giả (385 người). File gốc tải lại có sha256 trùng MANIFEST |
| Bài dịch trùng đáp án | Đúng ngay, không gọi LLM; không trùng vẫn để LLM chấm. `grade_rule` không đổi nên bộ đánh giá thí nghiệm không bị ảnh hưởng |
| Giáo viên trả lời câu hỏi | Prompt yêu cầu trả lời trước; nếu vẫn thiếu thì chèn câu soạn sẵn trước câu hỏi cuối, không thêm lời gọi LLM. Kịch bản Gọi món và Hỏi đường. **CHƯA KIỂM CHỨNG với Gemini** |

**Đổi test có sẵn:** 7 test kiểm đường LLM dùng đúng câu đáp án mẫu; giờ câu đó được chấm ngay nên đã đổi câu trả lời trong test, không đổi điều kiểm.

**Mutation: 14/14 đỏ**, `cmp` giống, chạy lại xanh. Giáo viên 6 (bỏ chèn; tính cả câu hỏi là trả lời; chèn sau câu hỏi; số lượng tính là giá; "where are you from" tính là hỏi đường; bỏ dòng prompt), chấm dịch 4 (bỏ lối tắt; chấm chưa đúng khi không trùng; bỏ `accepted`; sửa `grade_rule`), ghi công 3 (bỏ kiểm sha; bỏ báo câu thiếu tác giả; nhận dòng lạ), bộ vàng 1.

**Kiểm tra cuối:** pytest cả bộ 1421 passed, 8 skipped in 282.16s; eval_freeze KHỚP; diff đóng băng rỗng; DB chính 83/2 trước và sau. Không gọi Gemini.

## L7-2. Nhập phiếu người duyệt 1 (2026-12-11)

`BO_VANG_BAI_TAP.xlsx` đã nhập vào `data/review/review_results_v1.json`: Giữ 68, Sửa 11, Bỏ 71.

| Trạng thái | Số bài |
|---|---|
| Đạt vàng | **64** (A1 17, A2 22, B1 25; điền từ 11, sắp xếp 30, dịch 23) |
| Chờ người duyệt 2 | 40 (gồm 15 bài người 1 Giữ/Sửa, 25 bài người 1 Bỏ) |
| Bỏ | 46 |

**Nguồn gốc quyết định:** người duyệt ghi tên là Minh. File có 78 ghi chú ký tên "Claude" trên 56 dòng, trong đó 28 dòng ghi đổi quyết định hoặc đề nghị Bỏ; Claude cũng sửa 4 ô `ban_sua` (7832, 10007, 8284, 10069) theo yêu cầu chủ dự án. Chủ dự án đã được báo và đồng ý nhập với tên Minh. Vì vậy phiếu này **không phải kết quả duyệt độc lập hoàn toàn của con người**. Chưa có số đo đồng thuận với người duyệt 2.

**Còn để ngỏ:** 16 bài bị chuyển Sửa → Bỏ vì công cụ nhập không sửa được câu tiếng Việt; 4 dòng ghi chú "XEM LẠI". Chưa nạp bài nào vào DB chính (`--dry-run`: thêm 64, đã có 0).

**Kiểm tra:** pytest 1420 passed, 9 skipped (thêm 1 skip: test "chưa có kết quả duyệt" tự bỏ qua khi đã có kết quả); eval_freeze KHỚP; DB chính 83/2.

## L7-3. Người duyệt 2 và chốt bất đồng (2026-12-11)

Thay số liệu ở L7-2. Nguyên tắc chủ dự án đặt ra: **giữ nguyên câu Tatoeba**.

| Trạng thái | Số bài |
|---|---|
| Đạt vàng | **83** (A1 27, A2 27, B1 29; điền từ 17, sắp xếp 38, dịch 28) |
| Bỏ | 66 |
| Từ chối bản sửa | 1 (`9239`: câu Tatoeba gốc sai ngữ pháp, sửa thì không còn là câu gốc) |

**Đồng thuận (40 bài):** 32/40 = 80%, kappa Cohen **0,60**, tính trên phiếu trước khi chốt. 8 bài bất đồng được chốt trong `data/review/adjudications_v1.json` (chủ dự án ủy quyền, Claude đề xuất): chọn nguyên phiếu của một trong hai người, không sửa phiếu; phiếu đổi thì phán quyết hết hiệu lực.

**Hạn chế — không gọi kappa này là độc lập:** phiếu người duyệt 2 (MAI) có ghi chú ký tên "Claude" ở cả 40 dòng. 15/18 bài Bỏ vốn là đề xuất viết lại. Bài `10753` bị đổi Giữ → Sửa (theo lựa chọn gốc, kappa khoảng 0,56). Bài `7986` ghi "khớp phiếu người 1". Phiếu gốc của Mai chưa có trong repo, và chưa có xác nhận riêng rằng Mai đồng ý với các chỉnh sửa đó.

**Đổi công cụ:** `import_review.py` từ chối bản sửa làm mất câu Tatoeba gốc (`source_sentence_changed`); thêm `--adjudicate`; đổi bài ngữ pháp thì chủ đề và giải thích đổi theo (trước đó giữ bài cũ). Test `test_edits_are_applied_and_revalidated` đổi theo quy tắc mới.

**Kiểm tra:** pytest 1431 passed, 9 skipped; mutation 7/7 đỏ; eval_freeze KHỚP; DB chính 83/2 trước và sau (83 ở đây là số dòng `llm_usage`); `--dry-run` DB chính: thêm 83, đã có 0. Chưa nạp bài nào vào DB chính.

## L7-4. Nạp bộ vàng vào DB chính (2026-12-11, chủ dự án cho phép)

`load_gold_exercises.py --target main --confirm-main ai_language_tutor`: thêm **83** bài (`approved`, nguồn `tatoeba_gold_v1`), tổng 293 → 376; chạy lại thêm 0. Sao lưu trước khi nạp: `backups/truoc_nap_vang_20261211.dump` (ngoài git; 22 bảng, 293 bài). Công cụ vẫn chặn DB chính mặc định; `--confirm-main` phải đúng tên DB. 293 bài cũ vẫn **CHƯA DUYỆT** và vẫn hiển thị theo cấu hình hiện tại. `llm_usage` 83 và `users` 2 không đổi; pytest 1435 passed, 9 skipped; eval_freeze KHỚP.

## L7-5. Phiếu corpus 15 bài (2026-12-12)

Nguồn: do AI (ChatGPT) soạn hoặc rà soát; chủ dự án kiểm tra và chấp nhận. Không có người thứ hai duyệt. File gốc ChatGPT trả về là `CORPUS_15_BAI_DA_XAC_NHAN.xlsx` (giữ nguyên). Claude chép sang phiếu đúng tên, chỉ đổi định dạng: "Giữ" → "Duyệt"; "Cần diễn đạt rõ hơn" / "Cần bổ sung điều kiện" → "Không" (hai bài này đều chọn Sửa); "Có, nhưng phần tách ví dụ chưa đủ" → "Có" (lời giải thích vẫn nằm trong ghi chú). Cột `nguoi_duyet` trong phiếu ghi: "ChatGPT (AI) – chủ dự án chấp nhận, không phải người duyệt độc lập".

Kết quả: Duyệt 13, Sửa 2 (`a2-present-continuous-007`: quy tắc gấp đôi phụ âm cuối; `b1-present-perfect-past-012`: thiếu ý "liên quan đến hiện tại"). Tỉ lệ chưa duyệt 2/15 = 13,3% (Wilson 95%: 3,7–37,9%). **Đây là đánh giá của AI, không phải con người duyệt độc lập.** Corpus đóng băng nên hai bài Sửa chỉ được ghi lại, chưa sửa; 13 bài Duyệt cũng không đổi trạng thái trong corpus hay ứng dụng.

## L7-6. Phiếu placement 30 câu (2026-12-12)

Nguồn: do AI (ChatGPT) soạn hoặc rà soát; chủ dự án kiểm tra và chấp nhận. Không có người thứ hai duyệt. File gốc ChatGPT trả về là `PLACEMENT_30_CAU_DA_THAM_DINH.xlsx` (giữ nguyên). Claude chép sang phiếu đúng tên, không đổi câu trả lời nào; chỉ ghi vào cột `nguoi_duyet` giá trị "ChatGPT (AI) – chủ dự án đã xem và chấp nhận, không phải người duyệt độc lập". Claude đọc lại cả 30 câu và cũng không thấy câu nào khác có hai đáp án.

Kết quả: Giữ 29, Sửa 1. Câu `place-en-a1-grammar-005` ("She has ___ orange in her bag.") có phương án B "the" cũng đúng ngữ pháp, nên đề nghị thay B. Tỉ lệ câu sai hoặc có nhiều đáp án: 1/30 = 3,3% (Wilson 95%: 0,6–16,7%). **Đây là đánh giá của AI, không phải con người duyệt độc lập.** `data/evaluation/placement_v1.json` đóng băng nên câu 005 chưa được sửa: hiện người làm bài chọn "the" vẫn bị chấm sai.

## L7-7. Phiếu 30 truy vấn mẫu (2026-12-12)

Nguồn: do AI (ChatGPT) soạn hoặc rà soát; chủ dự án kiểm tra và chấp nhận. Không có người thứ hai duyệt. File gốc ChatGPT trả về là `TRUY_VAN_MAU_30_DA_THAM_DINH.xlsx` (giữ nguyên). Claude chép sang phiếu đúng tên, không đổi câu trả lời nào; cột `nguoi_duyet` ghi "ChatGPT (AI) – chủ dự án chấp nhận, không phải người duyệt độc lập".

Kết quả: Đúng 29, "Có bài khác cũng đúng" 1, Sai 0; Giữ 27, Sửa 3.
- Nhãn sai: 0/30 (Wilson 95%: 0–11,4%).
- Còn bài khác cũng đúng: 1/30 = 3,3% (0,6–16,7%). Đó là `rag-q2-054`: câu hỏi so sánh zero conditional với first conditional nên cần cả bài 033 và 014.
- Câu hỏi chưa tự nhiên: `rag-q2-059`, `rag-q-008`.

ChatGPT có 5 ghi chú "cần kiểm tra toàn văn"; Claude đã đối chiếu corpus: cả 5 bài đều có nội dung đó (want + to, Is there/Are there, 's, since, more). **Đây là đánh giá của AI, không phải con người duyệt độc lập.** `data/evaluation` đóng băng nên nhãn của 054 và lời hai câu hỏi chưa được sửa.

## L7-8. Truy vấn viết dựa trên bản ChatGPT soạn (phiếu `TRUY_VAN_DOC_LAP`) — kiểm tra phụ, chạy một lần (2026-12-12)

**KIỂM TRA PHỤ, SAU ĐĂNG KÝ, MỘT LẦN, KHÔNG THAY KẾT QUẢ TEST SPLIT.** Kết quả: `data/review/independent_check_20261212T133402Z.json`.

**Nguồn câu hỏi: do AI (ChatGPT) soạn hoặc rà soát; chủ dự án kiểm tra và chấp nhận; không phải truy vấn độc lập.** Chữ "DOC_LAP"/"independent" trong tên phiếu, tên script và tên file kết quả là tên đặt từ kế hoạch, không mô tả nguồn thật. 30 câu, người viết ghi là LAN, dựa trên bản ChatGPT soạn (`TRUY_VAN_DOC_LAP_DA_SOAN_CHATGPT.xlsx`, người viết ghi "ChatGPT (AI hỗ trợ soạn theo yêu cầu)"). 16 dòng đầu hỏi đúng cùng bài theo cùng thứ tự; nhiều câu cùng ý; phân bố đều tuyệt đối 10/10/10 trên 30 bài. Claude đã báo các dấu hiệu này; chủ dự án kiểm tra, thấy hợp lý và quyết định chạy. Trong dữ liệu nhập, cột người viết ghi "LAN (viết dựa trên bản ChatGPT soạn)". Cả hai file gốc lưu trong `docs/tuan-13/review/`.

| Cách tìm | R@1 [CI95] | R@3 [CI95] | MRR [CI95] |
|---|---|---|---|
| BM25 | 0,60 [0,43–0,77] | 0,73 [0,57–0,90] | 0,67 [0,51–0,82] |
| Dense | 0,70 [0,53–0,87] | 0,87 [0,73–0,97] | 0,80 [0,67–0,91] |
| Hybrid | 0,77 [0,60–0,90] | 0,80 [0,67–0,93] | 0,80 [0,67–0,92] |

Bootstrap 2000 lần, seed 20261211, top 10. Để tham khảo: trên **dev v1 (20 truy vấn)**, hybrid đạt R@3 1,00 và dense 0,95 (`experiments/retrieval_dev_20261127T145143Z.json`; hai lần chạy `…144551Z` và `…20261128T142006Z` cho cùng số); ở đây thấp hơn (0,80 và 0,87).
Trên **dev v2 (78 truy vấn, 71 có đáp án)**: Dense R@3 65/71 = 0,92, Hybrid 64/71 = 0,90 (`experiments/retrieval_dev_20261128T144004Z.json`). Ba bộ khác nhau về số câu và cách viết, nên các con số chỉ để tham khảo, không so sánh trực tiếp. Hybrid không tìm thấy bài đúng trong top 10 ở `tv-01` ("My brother are 18 years old…", bài *be*) và `tv-25` (câu bị động hỏi bằng tình huống); `tv-07`, `tv-11` xếp hạng 7–8. Không gọi LLM, không ghi vào `experiments/`.

# Lượt 8 – phân tích lỗi theo khâu (2026-12-12)

Sau đăng ký – sản phẩm, không thuộc thí nghiệm. **Chỉ đọc kết quả đã lưu**: không chạy lại truy hồi (test lẫn dev), không gọi LLM, không đổi số liệu đóng băng (test: Dense R@3 1,00; Hybrid 0,93). Script: `scripts/analysis_stage_errors.py`. Đầu ra: `data/analysis/stage_errors_v1.json` và `.csv`, có nhãn và sha256 các file đầu vào.

**Dữ liệu đầu vào và mức sẵn có**

| Khâu | Test (31 truy vấn, 28 có đáp án) | Dev (78 truy vấn, 71 có đáp án) |
|---|---|---|
| (1) Hiểu câu hỏi | **CHƯA KIỂM CHỨNG**: cấu hình đóng băng không có khâu viết lại truy vấn (`rag_query_rewrite=False`) | Có log thử nghiệm viết lại truy vấn B1 (`b1_dev_20261128T154030Z.json`) |
| (2) Truy hồi | Có từng truy vấn: hạng bài đúng (≤10) và top-3 (`retrieval_test_20261201T003355Z.json`) | Có (`retrieval_dev_20261128T144004Z.json`, bộ v2) |
| (3) Sinh câu trả lời | Có: 62 câu trả lời Gemini đã lưu, Dense và Hybrid (`answers_test_20261201T004849Z.json`); nội dung đúng/sai **CHƯA KIỂM CHỨNG** | **CHƯA KIỂM CHỨNG** – không có dữ liệu |
| (4) Kiểm tra | Chỉ có trích dẫn hợp lệ/bị loại | **CHƯA KIỂM CHỨNG** – không có dữ liệu |

Chỉ dùng cấu hình không thêm từ khóa (`index_keywords_vi=False`), giống bản đóng băng. Số đếm tái tạo đúng số đóng băng (test: Dense 28/28, Hybrid 26/28, BM25 16/28; dev: 65, 64, 47 trên 71); có test đối chiếu.

**Truy hồi – trúng top-3 theo nhóm hình thức (test, quy tắc thô)**

| Nhóm | n | Dense | Hybrid | BM25 |
|---|---|---|---|---|
| Tất cả | 28 | 28 | 26 | 16 |
| Tiếng Việt / tiếng Anh | 13 / 15 | 13 / 15 | 13 / **13** | 4 / 12 |
| Semantic / terminology | 18 / 10 | 18 / 10 | **16** / 10 | 8 / 8 |
| Trùng từ tiêu đề bài: có / không | 6 / 22 | 6 / 22 | 6 / **20** | 6 / 10 |
| Có câu ví dụ tiếng Anh: có / không | 4 / 24 | 4 / 24 | 4 / 22 | 3 / 13 |

Không có truy vấn tiếng Việt không dấu nào (test lẫn dev), nên nhóm này trống.

**Dense trúng – Hybrid trượt (test, đọc tay top-3):**
- `rag-q2-026` "Someone knocks on the door and I decide right now to open it. What do I say?" (bài *will*): Dense hạng 1, Hybrid hạng 5.
- `rag-q2-038` "How do I say that someone stole my bike yesterday without saying who did it?" (bài bị động): Dense hạng 2, Hybrid hạng 5.

Cả hai cùng một cơ chế: câu hỏi tình huống bằng tiếng Anh, không trùng từ với bài. BM25 không đưa bài đúng vào top-10, mà đẩy các bài trùng từ vặt (demonstratives, frequency adverbs, relative clauses…) lên đầu. RRF trộn hai nhánh với trọng số bằng nhau, nên các bài đó vượt bài đúng của Dense. Không có truy vấn nào Hybrid trúng còn Dense trượt ở test. Ở dev: 3 câu Dense trúng – Hybrid trượt (cùng kiểu, BM25 không có bài đúng trong top-10) và 2 câu ngược lại (BM25 xếp bài đúng hạng 1–2).

**Khâu 3–4 (test, câu trả lời đã lưu; định nghĩa lấy từ `eval_answers.item_metrics`)**

| Kết quả | Dense | Hybrid |
|---|---|---|
| Đạt: trích đúng bài | 26 | 23 |
| Khâu 2: bài đúng không nằm trong 3 nguồn đưa cho LLM | 0 | 2 (đúng 2 truy vấn trên) |
| Khâu 3: có bài đúng nhưng không trích dẫn | 2 | 3 |
| Khâu 4: trích dẫn không hợp lệ bị loại | 0 | 0 |
| Đạt: từ chối đúng (3 truy vấn không có bài) | 3 | 3 |

**Khâu 1 (dev):** viết lại truy vấn (BM25 hoặc cả hai nhánh) sửa được cả 7 truy vấn Hybrid trượt top-3, không làm hỏng câu nào. Đây là thử nghiệm dev đã lưu; cấu hình đóng băng **không** dùng viết lại truy vấn.

**Kiểm thử:** 40 test (hàm thuần, dữ liệu giả, cộng một test đối chiếu số đóng băng). Mutation 9/9 đỏ, khôi phục giống hệt (`cmp`), chạy lại xanh.
