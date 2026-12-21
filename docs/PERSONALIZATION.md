# Cá nhân hóa học tập (Tuần 6A)

Tài liệu này mô tả **chính xác** các công thức đang chạy trong `backend/app/learning/` và tham số trong khối `learning` của `languages/en.yaml`.

> **Mọi tham số dưới đây là TẠM THỜI.** Chúng do nhóm phát triển chọn theo trực giác và tài liệu phổ biến về Leitner/ôn tập ngắt quãng, **chưa được hiệu chỉnh trên người học thật**. Số liệu "mô phỏng" ở cuối tài liệu đến từ người học **giả lập** với giả định do nhóm đặt, không phải bằng chứng hiệu quả học.

Mọi ví dụ số dưới đây đã được tính lại bằng chính hàm trong mã (`app.learning.mastery`, `app.learning.scheduler`) và có test tương ứng trong `backend/tests/test_learning_pure.py`.

## 1. Mức thành thạo theo chủ đề

Một **chủ đề** = một bài học trong corpus (`document_id`, 33 bài: 11 A1, 11 A2, 11 B1). Mức thành thạo `m ∈ [0, 1]` là **ước lượng** khả năng người học làm đúng bài thuộc chủ đề đó.

### 1.1. Khởi tạo

| Trường hợp | `m` ban đầu | Tham số |
|---|---|---|
| Chủ đề chưa làm bao giờ | 0,3 | `mastery.prior` |
| Chủ đề có câu sai trong bài kiểm tra đầu vào (placement) | 0,2 | `mastery.prior_missed_in_placement` |

### 1.2. Cập nhật sau mỗi bài

```
m' = m + w · (s − m)        (kẹp vào [0, 1], làm tròn 6 chữ số)
```

- `s` = điểm bài làm (0 hoặc 1 với bài chấm bằng quy tắc; 0–1 với bài LLM chấm).
- `w` = trọng số theo dạng bài — dạng càng "khó đoán mò" thì càng đáng tin, trọng số càng lớn:

| Dạng | mcq | cloze | reorder | error_correction | translate_vi_en |
|---|---|---|---|---|---|
| `w` | 0,15 | 0,20 | 0,20 | 0,25 | 0,30 |

- **Chỉ cập nhật ở lần nộp ĐẦU của mỗi bài.** Làm lại bài cũ (kể cả khi ôn tập) không đổi `m` — chống "cày điểm" bằng cách học thuộc đáp án. Lần ôn vẫn cập nhật lịch ôn (mục 2).

**Ví dụ tính tay:**

| Bắt đầu | Bài | `s` | Tính | Kết quả |
|---|---|---|---|---|
| 0,3 | mcq đúng | 1 | 0,3 + 0,15·(1 − 0,3) | **0,405** |
| 0,3 | translate sai | 0 | 0,3 + 0,30·(0 − 0,3) | **0,21** |
| 0,3 | translate "gần đúng" | 0,5 | 0,3 + 0,30·(0,5 − 0,3) | **0,36** |
| 0,3 → | mcq sai | 0 | 0,3 + 0,15·(0 − 0,3) | 0,255 |
| 0,255 → | cloze đúng | 1 | 0,255 + 0,20·(1 − 0,255) | **0,404** |
| 0,404 → | error_correction đúng | 1 | 0,404 + 0,25·(1 − 0,404) | 0,553 |

### 1.3. Quên (áp khi ĐỌC, không ghi đè giá trị lưu)

```
nếu m > sàn:   m_hiện_tại = sàn + (m − sàn) · 2^(−d / T)
ngược lại:     m_hiện_tại = m
```

`d` = số ngày từ lần làm gần nhất; `T` = 30 ngày (`decay_half_life_days`); sàn = 0,2 (`decay_floor`).

Ví dụ: `m` = 0,8, nghỉ 30 ngày → 0,2 + 0,6 · 0,5 = **0,5**. `m` = 0,15 (dưới sàn) → giữ 0,15 (quên không làm tăng điểm).

### 1.4. Ngưỡng dùng trong hệ thống

| Ngưỡng | Giá trị | Dùng ở đâu |
|---|---|---|
| Chủ đề **yếu** (`weak_threshold`) | `m` < 0,3 | `/exercises/next` nhóm `weak_topic` |
| Chủ đề "chưa vững" cho gia sư | `m` < 0,5 (= ngưỡng yếu + 0,2) | Khối ngữ cảnh người học trong prompt gia sư |
| Chủ đề **vững** để lên cấp | `m` ≥ 0,75 | Đề xuất lên cấp |

Vì sao ngưỡng yếu là 0,3 mà không phải 0,75: bản đầu dùng chung 0,75 cho cả "yếu" và "vững". Mô phỏng cho thấy gần như mọi chủ đề đều "yếu" (vì khởi tạo 0,3), nên v2 chỉ xoay quanh vài chủ đề đã làm (độ phủ ~0,11). Ngưỡng 0,3 nghĩa là "đã từng làm và **tụt xuống dưới** mức khởi tạo" — tức là có bằng chứng sai. Thay đổi này được làm **sau khi xem mô phỏng**, ghi lại ở `experiments/README.md` mục 6.

### 1.5. Đề xuất lên cấp

Điều kiện (đều phải đạt): ở **cấp hiện tại** có ≥ 6 chủ đề với `m` (đã áp quên) ≥ 0,75, **và** tổng số bài (lần đầu) ở cấp đó ≥ 15. Khi đạt, `/dashboard` trả `level_suggestion` (kèm `status: "tạm thời, chưa hiệu chỉnh"`). Hệ thống **không tự đổi** trình độ; người học bấm xác nhận → `POST /learning/level-up` (không đủ điều kiện → 409).

Số bài đúng liên tiếp (lần đầu) để một chủ đề đi từ 0,3 lên ≥ 0,75: translate 3 bài (0,3 → 0,51 → 0,657 → 0,76); cloze 5 bài (→ 0,44 → 0,552 → 0,642 → 0,713 → 0,771); mcq 7 bài (→ … → 0,736 → 0,776). Vậy 6 chủ đề vững cần khoảng 18–42 bài đúng ở cùng cấp, chưa tính bài sai.

## 2. Ôn tập ngắt quãng (Leitner)

| Hộp | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Khoảng tới lần ôn sau (ngày) | 1 | 2 | 4 | 8 | 16 |

- **Tạo thẻ** khi làm **sai** một bài (chưa có thẻ): hộp 1, hạn = 00:00 (giờ `USER_TIMEZONE`) của ngày **mai** theo giờ địa phương.
- **Ôn đúng**: lên hộp kế; hạn = 00:00 địa phương sau `khoảng(hộp mới)` ngày. **Đúng ở hộp 5** → `due_at = NULL` = hoàn tất.
- **Ôn sai**: về hộp 1, `lapses + 1`, hạn = 00:00 ngày mai.
- `/review/due`: thẻ có `due_at` trước 00:00 ngày mai, quá hạn lâu nhất trước, tối đa `REVIEW_DAILY_CAP` (15) bài/ngày (trừ số đã ôn hôm nay).

Ví dụ (giờ Việt Nam, UTC+7): sai lúc 23:30 ngày 30/11 → hạn 00:00 ngày 01/12 (giờ VN) — đến hạn ngay "ngày hôm sau" theo lịch của người học, không phải 24 giờ sau. Ôn đúng ngày 01/12 → hộp 2, hạn 00:00 ngày 03/12. Ôn sai ngày 03/12 → hộp 1, lapses 1, hạn 00:00 ngày 04/12.

Lý do dùng mốc nửa đêm địa phương: người học nghĩ theo "hôm nay/ngày mai", và streak, mục tiêu ngày, giới hạn ngày đều dùng cùng ranh giới.

## 3. Chọn bài tiếp theo (`/exercises/next` v2)

Ứng viên: bài `validated`, không bị người duyệt loại, cùng ngôn ngữ (lọc thêm `topic`/`type` nếu client gửi). Thứ tự ưu tiên, dừng ở nhóm đầu tiên còn ứng viên:

| Thứ tự | `reason.code` | Điều kiện | Câu hiển thị |
|---|---|---|---|
| 1 | `review_due` | Bài có thẻ ôn đến hạn hôm nay | Đến hạn ôn lại … |
| 2 | `weak_topic` | Chủ đề đã làm có `m` (đã áp quên) < 0,3, hoặc có lỗi trong 7 ngày; chủ đề có `m` thấp nhất được chọn trước | Chủ đề bạn còn yếu … |
| 3 | `new_topic` | Chủ đề chưa làm, **cùng cấp hiện tại** | Chủ đề mới ở trình độ của bạn … |
| 4 | `practice` | Mọi bài còn lại | Luyện thêm để giữ phong độ. |

Trước khi chia nhóm: nếu đang ưu tiên bài chấm bằng quy tắc → chỉ giữ bài trong `rule_graded_types` (nếu còn).

Trong một nhóm:
1. Bỏ 10 bài gần nhất. Nhóm 1–3 hết bài sau bước này thì chuyển sang nhóm sau; riêng `practice` được phép lặp.
2. Bỏ các bài thuộc chủ đề của 2 bài gần nhất (nếu còn bài khác).
3. Ưu tiên dạng bài khác với bài vừa làm (xen kẽ).
4. Chọn ngẫu nhiên có seed (tất định theo `user_id` + số bài đã làm) → test lặp lại được.

**Ưu tiên bài chấm bằng quy tắc** (`EXERCISE_PREFER_RULE_GRADED`): `true` luôn bật; `false` không bao giờ; `auto` (mặc định) bật khi số lời gọi LLM thật hôm nay > 70% `LLM_GLOBAL_PER_DAY` (đếm từ `llm_usage`). Mục đích: còn hạn mức cho chat.

## 4. Dashboard

- **Chuỗi ngày (streak)**: số ngày liên tiếp (theo giờ địa phương) có ít nhất 1 bài; nếu hôm nay chưa làm thì tính đến hôm qua (chưa "mất chuỗi" cho đến hết ngày).
- **Mục tiêu ngày**: `learner_profiles.daily_goal` (mặc định 10; 1–50); tiến độ = số bài hôm nay / mục tiêu (tối đa 1).
- **Độ chính xác** theo chủ đề và dạng bài: chỉ trên **lần làm đầu** mỗi bài.
- **Sao**: tổng sao của các bài **làm đúng ngay lần đầu** (mcq/cloze/reorder 1, error_correction 2, translate 3). Tính lại mỗi lần đọc, không lưu số dư → làm lại bài cũ không thêm sao.
- **Hoạt động 14 ngày**: số bài và số bài đúng mỗi ngày (mọi lần nộp, kể cả ôn).

## 5. Ngữ cảnh người học trong prompt gia sư

Khi `LEARNER_CONTEXT_IN_TUTOR=true`, system prompt của gia sư có thêm khối (`prompts/en/learner_context.md`, ≤ 400 ký tự): trình độ hiện tại, tối đa 3 chủ đề "chưa vững" (`m` < 0,5) và tối đa 3 **tên** loại lỗi trong 7 ngày. Không đưa câu trả lời gốc của người học vào khối này; chỉ dữ liệu của chính người hỏi.

## 6. Mô phỏng — đọc với cảnh báo

Chi tiết, giả định và bảng số: `experiments/README.md` mục 6. Tóm tắt trung thực:

- Kết luận **phụ thuộc mạnh vào giả định** của mô phỏng. Với thiết kế ban đầu (chủ đề yếu rải trên cả 3 cấp), v2 **thua** random về năng lực cuối kỳ trên chủ đề yếu (0,448 so với 0,528). Với biến thể bổ sung sau (chủ đề yếu nằm ở cấp hiện tại), v2 **thắng** rõ (0,691 so với 0,528).
- Lý do chênh: v2 chỉ mở chủ đề mới ở cấp hiện tại, nên khi chủ đề yếu nằm ở cấp khác, v2 hầu như không chạm tới chúng.
- Không có dữ liệu người học thật nào trong các số trên.

## 7. Hạn chế đã biết

- Tham số chưa hiệu chỉnh; chưa có dữ liệu người học thật để ước lượng `w`, `T`, khoảng ôn.
- Mức thành thạo theo chủ đề, không theo kỹ năng con; một bài thuộc đúng một chủ đề.
- Quên dùng bán rã mũ đơn giản, giống nhau cho mọi người và mọi chủ đề.
- Chọn bài v2 không tự mở chủ đề cấp khác cho đến khi người học xác nhận lên cấp (mục 6 cho thấy đây là đánh đổi có thật).
- Không mô hình hóa đoán mò ở mcq ngoài việc dùng trọng số nhỏ.

## Lỗi lưu chủ động từ phân tích chat (Tuần 9 — A5)

- Bảng `error_events` có cột `source` (`'exercise'` mặc định | `'chat_analysis'`).
- Khi người học dùng chế độ `analyze_text` và **chủ động bấm** nút **"Lưu lỗi"** (`POST /api/v1/errors/from-analysis`), hệ thống ghi `ErrorEvent` với `source='chat_analysis'` (KHÔNG tự động ghi khi AI chỉ trả kết quả phân tích).
- Nếu lỗi có gắn `document_id`, điểm thành thạo chủ đề giảm nhẹ theo hằng số cấu hình `CHAT_ANALYSIS_ERROR_WEIGHT` (mặc định `0.05`, luôn kẹp tối đa bằng nửa trọng số nhỏ nhất của bài tập `0.15 × 0.5 = 0.075`):
  `m' = m + w_chat · (0 − m)`.
- Xóa tài khoản (`POST /account/delete`) và xuất dữ liệu (`GET /account/export`) đều bao gồm các bản ghi `error_events` từ cả hai nguồn.

## Tuần 15 — Log quyết định, tín hiệu làm bài, độ chắc chắn của mastery

> **Nhãn: sau đăng ký, tham số chưa hiệu chỉnh.** Không thuộc thí nghiệm đóng băng Tuần 7. Không đổi `mastery.update`, `mastery.decayed` hay `scheduler.py`. Khảo sát trước khi sửa: `docs/tuan-15/HIEN_TRANG.md`.

### Log quyết định chọn bài (`selection_events`)

- **Khi nào ghi:** mỗi lần `/exercises/next` chọn được bài, ghi đúng **một** dòng (`services/selection_log.record_pick`, gọi ở cuối `services/learning.next_exercise_v2`). Không chọn được bài (404) thì không ghi.
- **Các trường:**
  - `source = exercises_next` và `reason_code` (cùng mã trả cho trình duyệt: `review_due`, `weak_topic`, `new_topic`, `practice`);
  - bài, chủ đề, dạng bài, cấp;
  - `mastery_at_pick`: mastery **sau quên** của chủ đề lúc chọn. Null nếu chưa làm chủ đề đó;
  - `candidate_count`: số bài ứng viên **trước** khi lọc theo `topic`/`type` của yêu cầu;
  - `seed`.
- **Gắn bài nộp (`link_attempt`):**
  - Áp dụng cho cả `POST /exercises/{id}/attempts` và luồng thử lại `/retry-attempt`.
  - Máy tìm lần chọn **chưa trả lời mới nhất** của **cùng người dùng**, cùng bài, trong 24 giờ, rồi ghi `attempt_id` và `answered_at`.
  - Không khớp thì bỏ qua. Ví dụ: bài mở từ Ôn tập hay Bài hôm nay, hoặc lần thử lại thứ 2–3.
- **An toàn:** ghi log chạy trong SAVEPOINT và bọc try/except. Log lỗi thì chỉ ghi cảnh báo `selection_log record_failed|link_failed` kèm tên lỗi, không kèm nội dung; chọn bài và nộp bài vẫn trả kết quả như cũ.
- **Chưa ghi** cho DailyPlan và `recommend_lessons`, xem `docs/tuan-15/WEEK15_ACCEPTANCE.md`.

### Tín hiệu làm bài

| Tín hiệu | Cách tính | Lưu ở |
|---|---|---|
| `elapsed_ms` | **Máy chủ** tính: lúc nộp − `selection_events.created_at` của lần chọn khớp. Âm thì về 0. Trên 600000 ms thì lưu 600000 và `elapsed_capped = true`. Null khi không khớp | `exercise_attempts` |
| Mức gợi ý đã hiện | `min(attempt_index − 1, 2)`, suy từ luồng thử lại Tuần 12 (sai lần 1 thì có gợi ý cấp 1, sai lần 2 thì cấp 2). **Không** thêm cột | Tính khi phân tích (`selection_log.hint_level_shown`) |

Hai tín hiệu này **chưa dùng** để đổi mastery. Chúng chỉ hiện ở `scripts/export_selection_log.py`: trung vị `elapsed_ms` theo dạng bài và tỉ lệ có lần nộp lại trong 24 giờ.

### Độ chắc chắn của mastery

- **Công thức:** `confidence(attempts, k) = attempts / (attempts + k)`, với `k = 3` (`languages/en_personalization.yaml`).
  - Ví dụ: 0 lần ra 0; 1 lần ra 0,25; 3 lần ra 0,5; 9 lần ra 0,75.
  - `attempts` là `TopicMastery.attempts` (số lần làm đầu).
  - k không hợp lệ (≤ 0, không hữu hạn, không phải số) thì `ValueError`; file cấu hình sai thì `UnknownLanguageError`.
- **Vì sao file riêng:** `languages/en.yaml` nằm trong hash đóng băng (`scripts/eval_freeze.py`), nên tham số mới đặt trong file riêng, giống `en_week12_ext.yaml`.
- **`/dashboard`:** mỗi chủ đề trong `mastery` có thêm `attempts`, `mastery_confidence` và `getting_familiar` (`attempts < min_topic_attempts`). Giao diện hiện **"Đang làm quen"** thay cho phần trăm khi `getting_familiar` đúng, ở trang Tiến bộ (`MasteryList`) và ở đường học trang Học.
- **Lên cấp (thay đổi hành vi DUY NHẤT của tuần):**
  - Một chủ đề chỉ tính là "vững" khi `m ≥ 0,75` **và** `attempts ≥ level_up.min_topic_attempts` (mặc định 3).
  - Với trọng số hiện tại, chủ đề nào cũng cần ít nhất 3 lần làm đầu mới chạm 0,75 (mục 1.5), nên điều kiện này **hiện gần như không đổi kết quả**. Nó chỉ là lưới an toàn khi sau này đổi trọng số hoặc ngưỡng.
  - Không có test cũ nào phải sửa: `test_level_up_suggestion_thresholds` dùng 3 lần làm mỗi chủ đề, vẫn đạt điều kiện mới. Test mới: `backend/tests/test_mastery_confidence.py`.

## Tuần 17 — Log sạch hơn: dòng bị thay thế, gợi ý bài, DailyPlan

Nhãn: **sau đăng ký, tham số chưa hiệu chỉnh.** Tuần này không đổi mastery, lịch ôn, cách chọn bài hay bất kỳ tham số nào. Chỉ đổi phần **ghi log** và **báo cáo**. Migration: `b8d4f2a6c519`.

### Dòng bị thay thế (`superseded_at`)

**Vì sao cần:** mỗi lần tải lại trang, máy chọn lại đúng bài cũ và ghi thêm một dòng. Khảo sát trên DB test: 8 lần chọn sinh ra 6 dòng "chưa làm", dù người học đã làm cả hai bài.

**Quy tắc:** khi ghi một lần chọn mới, đánh dấu `superseded_at` cho các dòng cũ thỏa **tất cả** điều kiện sau:
- cùng người;
- cùng nguồn;
- chưa trả lời;
- chưa bị đánh dấu;
- tạo trong vòng 24 giờ;
- người học **chưa nộp** bài đó kể từ lúc dòng được tạo.

Không xóa dòng nào.

**Khi gắn bài nộp:** ưu tiên dòng chưa bị thay thế. Nếu dòng khớp duy nhất là dòng đã bị thay thế thì vẫn gắn vào dòng đó, và dòng giữ nguyên dấu `superseded_at`.

### Log gợi ý bài học và DailyPlan

**Gợi ý (`source='recommendation'`)**
- Ghi khi `GET /learn/recommendations` trả về: mỗi gợi ý một dòng, gồm `lesson_id`, `reason_code` và `payload_hash`.
- `payload_hash` là SHA-256 của danh sách (`lesson_id`, `reason_code`) đã sắp xếp.
- Không ghi lại nếu lần ghi **gần nhất** của người đó trong **ngày địa phương** (`USER_TIMEZONE`) có cùng mã băm. Vì vậy tải lại trang không sinh dòng mới.
- Ví dụ A → B → A trong cùng một ngày: lần thứ ba vẫn được ghi, vì lần gần nhất là B.
- `lesson_id` phải có trong đồ thị bài học, nếu không thì bỏ **cả** lần ghi.

**DailyPlan (`source='daily_plan'`)**
- Ghi đúng một lần, lúc chốt kế hoạch trong ngày (`daily_plan_snapshots`), với `reason_code='plan_step'`. Kế hoạch không có mã lý do riêng nên dùng mã chung này, không đặt thêm mã khác.
- Chỉ ghi các bước trỏ tới bài tập. Bỏ qua chính tả, từ mới và thẻ ôn từ vựng.
- `candidate_count` là số bước của kế hoạch.

**`mastery_at_pick`**
- Ở dòng gợi ý và DailyPlan: là số đang lưu, **chưa tính quên**.
- Ở dòng `exercises_next`: đã tính quên.
- Khi so sánh phải tách theo nguồn.

### Gắn bài nộp vào nhiều nguồn

- Dòng `exercises_next` khớp theo bài tập. Thời gian làm bài (`elapsed_ms`) **chỉ** lấy từ dòng này.
- Lần nộp **đầu** (`attempt_index = 1`) còn được gắn vào tối đa một dòng `recommendation` và một dòng `daily_plan` của cùng người trong 24 giờ. Khớp theo bài tập, hoặc theo bài học (`lesson_id` = `document_id` của bài).
- Vì vậy một bài nộp có thể nằm ở cả dòng `exercises_next` lẫn dòng gợi ý, và các dòng này không ghi đè nhau.
- Mỗi dòng chỉ được gắn một lần. Lần nộp lại (thử lại) không gắn thêm dòng gợi ý nào.
- Gắn được **không** có nghĩa là người học làm bài *vì* gợi ý.

### Hai cách đọc "tỉ lệ được làm"

| Chỉ số | Mẫu số | Đọc cho nguồn | Lý do |
|---|---|---|---|
| `done_rate` ("được làm") | Bỏ dòng bị thay thế mà chưa làm | `exercises_next` | Ở nguồn này, dòng bị thay thế là bản sao do tải lại trang |
| `done_rate_all` ("làm(tất cả)") | Mọi dòng | `recommendation`, `daily_plan` | Bộ gợi ý chỉ đổi sau khi người học làm việc khác. Nếu bỏ dòng bị thay thế, ta bỏ đúng những gợi ý bị phớt lờ, và tỉ lệ bị thổi phồng |

Cả hai cột đều có trong `scripts/personalization_report.py` (tách theo nguồn × lý do, chỉ đọc, che nhóm dưới 5 người). `scripts/export_selection_log.py` gộp theo lý do và chỉ có `done_rate`, kèm lưu ý này.

Kế hoạch hiệu chỉnh (mới là đề xuất): `docs/tuan-17/KE_HOACH_HIEU_CHINH.md`.
