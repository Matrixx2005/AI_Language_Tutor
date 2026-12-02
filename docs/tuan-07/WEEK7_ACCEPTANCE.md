# Nghiệm thu Tuần 7 (Phần A + Phần B)

Ngày lập: 2026-12-01.
- Báo cáo đánh giá: `docs/tuan-07/EVALUATION_REPORT.md`.
- Đăng ký trước: `docs/tuan-07/EVAL_PREREGISTRATION.md`.
- Nhật ký: `docs/ENVIRONMENT_CHECK.md` (mục Tuần 7A, 7B).

Ý nghĩa trạng thái:
- **ĐẠT**: Claude đã chạy và có bằng chứng.
- **CHƯA ĐẠT**: đã kiểm và không đạt.
- **CHƯA KIỂM CHỨNG**: chưa có bằng chứng (thường cần trình duyệt hoặc người thật).

## Phần A — Giao diện React

| # | Tiêu chí | Trạng thái | Bằng chứng |
|---|---|---|---|
| A0 | Design token theo tính năng, kiểm tra tương phản, MascotSlot | **ĐẠT** | `src/styles/tokens.ts` ↔ `tokens.css` (test so khớp). 40 cặp chữ/nền ≥ 4,5:1 (thấp nhất 4,59). `MascotSlot` kích thước cố định 56 px |
| A1 | Học hôm nay: lý do đề xuất, 5 dạng bài, đang chấm + làm mới có giới hạn, đáp án chỉ sau khi chấm, sao, bài tiếp theo, hỏi gia sư, phím tắt | **ĐẠT** (trình duyệt **CHƯA KIỂM CHỨNG**) | `LearnPage`, `ExerciseRunner`, `ResultPanel`, `useAttemptFlow`. Test: tự chấm lại đúng 3 lần rồi dừng; đáp án không hiện khi pending; phím 1–4 và Enter |
| A2 | Ôn tập hôm nay: danh sách, làm lần lượt, lên/xuống hộp, tóm tắt, trạng thái trống | **ĐẠT** (trình duyệt **CHƯA KIỂM CHỨNG**) | `ReviewPage`. Test trạng thái trống và "Lên hộp 2/5" |
| A3 | Tiến bộ: streak, đổi mục tiêu ngày, 14 ngày, độ chính xác + sao, thành thạo, lỗi, đề xuất lên cấp do người học tự xác nhận, biểu đồ có bảng thay thế | **ĐẠT** (trình duyệt **CHƯA KIỂM CHỨNG**) | `DashboardPage`, `Charts.tsx` (SVG + bảng `<details>`, nhãn chữ "Cần luyện / Đang tiến bộ / Vững"). Test: chỉ gọi lên cấp khi người dùng bấm |
| A4 | Lỗi của tôi: loại lỗi, ví dụ của chính người dùng, luyện lại | **ĐẠT** | `ErrorsPage` + `groupErrors` (test). Backend thêm `prompt` vào lịch sử và tên loại lỗi vào `/languages` |
| A5 | Điều hướng 5 mục + huy hiệu, trạng thái tải/lỗi/trống dùng chung, thông báo 429/503 thân thiện, đăng xuất xóa trạng thái | **ĐẠT** | `AppLayout` (test: 5 mục, huy hiệu "9+", đăng xuất), `States.tsx`, `busyMessage` ("không phải lỗi của bạn") |
| A6 | Không `dangerouslySetInnerHTML`, nội dung API được escape, không lộ đáp án, token giữ cơ chế cũ và nêu rủi ro | **ĐẠT** | `static.test.ts` (quét toàn bộ `src`). Test component: `<script>`/`<img onerror>` hiển thị dạng chữ. Rủi ro token: `KNOWN_RISKS.md` R4 |
| A7 | Test hàm thuần + component (vitest + Testing Library, đã xin phép), làm hỏng ≥ 4 chỗ, build sạch | **ĐẠT** | node:test 39, vitest 16; **6/6** đột biến đỏ; `tsc` và `vite build` không lỗi, không cảnh báo |

## Phần B — Đánh giá thật

| # | Tiêu chí | Trạng thái | Bằng chứng |
|---|---|---|---|
| B0 | Đăng ký trước, commit **trước** khi chạy; cấu hình đóng băng bằng hash | **ĐẠT** | Commit `3607836`, manifest `ffa4e9e8…`; `--check` khớp sau khi chạy |
| B1 | Test split chạy đúng một lần; R@1/3/5, MRR, CI, kiểm định cặp, tách nhóm, nhóm none; JSON bất biến + hash | **ĐẠT** | `retrieval_test_20261201T003355Z.json` (chỉ đọc + sha256), `b1_test_decision.json`. **H1: không đủ bằng chứng; Dense ≥ Hybrid** |
| B2 | 3 chế độ trên cùng tập test; chỉ số tự động; phiếu chấm mù 30 câu | **ĐẠT** (phần chấm thủ công **CHƯA KIỂM CHỨNG**, chờ người dùng) | `answers_test_20261201T004849Z.json`: 93/93 thành công, 0 lần thử lại. `docs/tuan-07/HUMAN_RATING.csv` + khóa riêng. Không dùng LLM làm giám khảo |
| B3 | ≥ 15 ca với LLM giả + 10 lời gọi thật; báo tỷ lệ và ca thất bại | **ĐẠT** | LLM giả: 19 ca (16 phòng thủ giữ được, 3 lỗ hổng được khẳng định). Thật: **9/10**; ca A03 trích nguyên văn |
| B4 | 5/10/20 người, p50/p95/p99, lỗi, RAM, thời điểm 429, tắt Qdrant, cảnh báo máy CPU | **ĐẠT** | `load_20261201T011116Z.json`: 0 lỗi 5xx, RAM khoảng 2 GB. Tắt Qdrant: 60/60 hạ cấp an toàn |
| B5 | pip-audit, npm audit, CORS, giới hạn đăng nhập, tiêu đề bảo mật, log, truy cập chéo mọi route mới; `KNOWN_RISKS.md` | **ĐẠT** | 0 lỗ hổng đã biết. **Đã sửa:** thiếu tiêu đề bảo mật. Test chéo tài khoản cho mọi route Tuần 5–7 và 401 cho 11 route. 11 rủi ro có mức độ |
| B6 | `POST /feedback` + nút React; `PILOT_PLAN.md`; `PRIVACY_NOTES.md` có cổng gói trả phí; không bật cho người thật | **ĐẠT** (giao diện trên trình duyệt **CHƯA KIỂM CHỨNG**) | Migration `88919251c4c0`. Test: owner check, upsert, che email/số, 429, log. Pilot **chưa chạy** |
| B7 | `EVALUATION_REPORT.md`: bảng, hình, kết quả không có ý nghĩa, hạn chế, ngôn ngữ trung thực | **ĐẠT** | 5 bảng, 3 hình SVG (`docs/figures/`), mục "Sai lệch so với đăng ký" |
| B8 | Cổng chất lượng cuối; Gemini ≤ 150 | **ĐẠT** | pytest **673 passed / 8 skipped**; npm 39 + 16; build; `alembic check` cả hai DB; quét secret; Phần B 7/7 đột biến đỏ. **Gemini 103/150** |

## Lời gọi Gemini thật (đếm bằng `llm_usage` + sổ điều chỉnh có bằng chứng)

| Việc | Dự kiến | Thực tế |
|---|---|---|
| B2 (31 × 3) | 93 (trần 103) | **93** (0 lần thử lại) |
| B3 | 10 | **10** |
| LLM làm giám khảo | 0 (không dùng) | 0 |
| **Tổng** | ≤ 150 | **103** |

## Checklist cho người dùng (phần chỉ kiểm được trên trình duyệt / bởi người)

Chạy `.\start.bat` (backend + React), đăng nhập rồi kiểm:

1. **Màn hình 360 px** (DevTools → Responsive 360×740): thanh điều hướng 5 biểu tượng không tràn; các trang Học, Ôn, Tiến bộ, Lỗi không có thanh cuộn ngang; nút đủ lớn để bấm.
2. **Bàn phím:**
   - Tab đi qua mọi nút theo thứ tự hợp lý, viền focus nhìn rõ.
   - Trắc nghiệm: phím 1–4 chọn đáp án, Enter nộp, N sang bài tiếp theo.
   - Sắp xếp câu làm được hoàn toàn bằng Tab + Enter.
   - Link "Bỏ qua điều hướng" hiện khi bấm Tab lần đầu.
3. **Trình đọc màn hình** (NVDA hoặc Narrator):
   - Nghe được lý do đề xuất, kết quả đúng/sai (vùng `aria-live`), huy hiệu "Ôn (n bài đến hạn)".
   - Bảng thay thế của biểu đồ đọc được.
4. **Màu thực tế:** chữ cam trên nền cam nhạt (trang Học/Lỗi) có dễ đọc không trên màn hình của bạn; chế độ giảm chuyển động của hệ điều hành tắt được hiệu ứng.
5. **Bài AI chấm:** tắt mạng hoặc dùng backend Gemini hết hạn mức, rồi nộp bài dịch. Phải thấy "đang chờ chấm", tối đa 3 lần tự thử lại, không hiện đáp án.
6. **👍/👎** dưới câu trả lời gia sư và dưới kết quả bài tập: bấm được, gửi góp ý được.

## Người dùng cần làm

1. **Chấm `docs/tuan-07/HUMAN_RATING.csv`** (30 câu, thang 1–5 cho đúng / dễ hiểu / hữu ích). **Đừng mở** `experiments/human_rating_KEY_DO_NOT_OPEN_BEFORE_RATING.json` trước khi chấm. Chấm xong chạy `python scripts/eval_answers.py --score-rating docs/tuan-07/HUMAN_RATING.csv`.
2. **Duyệt bài tập**: 43 bài reorder mới (Tuần 6A) và mẫu ở `docs/tuan-05/EXERCISE_REVIEW.md`. Duyệt bộ truy vấn đánh giá v2.
3. **Quyết định gói Gemini trả phí** trước bất kỳ pilot nào (`docs/PRIVACY_NOTES.md`, cổng bắt buộc). Đọc lại điều khoản hiện hành về dữ liệu và độ tuổi.
4. Cân nhắc đổi `RAG_MODE` mặc định sang `dense` **dựa trên dữ liệu mới**. Kết quả test hiện tại không ủng hộ hybrid nhưng không được dùng để chỉnh cấu hình sau khi xem.
5. Làm checklist trình duyệt ở trên.
6. Push khi muốn (Claude chỉ commit).
