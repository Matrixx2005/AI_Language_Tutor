# Jev — bước 7: gán bài học/cấp độ cho bài do AI sinh và phân loại lỗi (kế hoạch, sau đăng ký)

Trạng thái (2026-12-20): **ĐÃ CÀI PHA 1 cho cả hai hướng, CHƯA ĐO trên dữ liệu thật, chưa gọi Jev thật lần nào.**
Pha 2 **chưa làm** và chỉ làm sau khi chủ dự án xem số đo thật. Mọi thay đổi ở đây là thay đổi *sau đăng ký*.
Test: `backend/tests/test_jev_step7_plan.py` (13 test, đã hết `xfail`) và các file test bổ sung ở mục "Đã cài đặt".

## Đã cài đặt (pha 1)

| Phần | File | Ghi chú |
| --- | --- | --- |
| Bảng + migration | `backend/app/models/ai_labels.py`, `alembic/versions/…d5a2b8c4e617_ai_labels.py` | DB chính cần `cd backend && alembic upgrade head` trước khi chạy script ghi nhãn |
| Ghi/duyệt nhãn | `backend/app/services/ai_labels.py` | `record()` luôn `unreviewed`; `review()` bắt buộc tên người duyệt; xóa tài khoản xóa nhãn bài làm của người đó |
| Gọi Jev | `backend/app/exercises/jev_labels.py` (`JevLabeler`) | lỗi/nghỉ 60 giây/id lạ → `None`; không tự đổi thành `other` |
| Hướng 1 | `scripts/jev_tag_exercises.py` | gửi đề + đáp án, **không** gửi lời giải thích (tránh "mớm" bài học đang ghi) |
| Trang duyệt | `AdminExerciseRead.jev_labels`, `jev_disagrees`; `streamlit_app/views/10_duyet_bai_tap.py` | chỉ khi `EXERCISE_ADMIN_ENABLED`; cờ "không đồng ý" **chỉ xét bài học** (xem "Đo thật lần 1"); nhãn bị người duyệt bác không tính. **Chưa** đẩy bài Jev không đồng ý lên đầu hàng chờ |
| Hướng 2 | `scripts/jev_label_errors.py` | chỉ bài sai của người lớn; **có gửi đáp án tham chiếu** (đã ghi vào `PRIVACY_NOTES.md`) |
| Đo | `scripts/measure_jev_labels.py` | chỉ đọc DB, không gọi Jev; mặc định chỉ đếm, `--report` mới tính và ghi `experiments/jev_labels_*.json` |

Test bổ sung: `test_jev_labels.py`, `test_jev_tag_exercises.py` (có chốt chặn cấu trúc: chỉ các module được liệt kê mới nhắc tới
`ai_labels`), `test_jev_label_errors.py`, `test_measure_jev_labels.py`, `test_account_delete.py` (nhãn bài làm bị xóa theo tài khoản).

**Thứ tự chạy thật (khi chủ dự án cho phép):**
1. `cd backend && alembic upgrade head` trên DB chính.
2. `python scripts/jev_tag_exercises.py` (đếm) → `--i-know-real-jev` (hướng 1, không có dữ liệu người học).
3. `python scripts/jev_label_errors.py` (đếm) → `--i-know-real-jev` (hướng 2, chỉ khi đồng ý gửi bài làm sai của người lớn).
4. `python scripts/measure_jev_labels.py --report [--human-labels nhan_loi.csv]`.

**Đo thật lần 1 (2026-12-20, hướng 1, jev-1.16.0, 333 bài, 0 lỗi):** trên 83 bài `approved`, Jev khớp bài học 88%
(cận dưới 95%: 79%) nhưng cấp độ chỉ 53% (cận dưới 42%); Jev hay hạ cấp (24/29 bài B1 → A2). Tính cả cấp độ thì cờ
"không đồng ý" bật ở 49% bài đã duyệt đúng — quá nhiễu → chủ dự án quyết định **cờ chỉ xét lệch bài học**; nhãn cấp độ
vẫn lưu, chỉ để tham khảo. Giá trị hướng 1 vẫn **chưa đo được**: DB có 0 bài `rejected_by_human`.

**Rủi ro còn lại:** nhãn Gemini có nhiễu (chuẩn so sánh hướng 2 chưa tin được); danh mục 19 loại lỗi chưa duyệt;
hiện rất ít bài `rejected_by_human` nên hướng 1 có thể "CHƯA ĐO ĐƯỢC"; chưa có ~100 bài do người gán loại lỗi.

## Nguyên tắc chung cho cả hai hướng

1. **Nhãn Jev chỉ là gợi ý cho người duyệt.** Lưu với trạng thái `unreviewed`; không sửa trường nào người học thấy, không tự duyệt bài.
2. **Một bảng `ai_labels` riêng**, không nhét vào cột có sẵn:
   - `attempt.feedback` được trả nguyên cho người học, nên ghi nhãn vào đó là lộ nhãn chưa duyệt.
   - `generation_meta` có code khác đọc (`source_key`) và chỉ áp dụng cho bài tập.
   - Một bảng dùng chung cho hai hướng nghĩa là một migration, một luồng duyệt, và một quy tắc dễ kiểm: API người học không bao giờ đọc bảng này.
3. **Pha 1 chạy ngoài ứng dụng (script)**, không thêm lời gọi Jev vào lúc người học nộp bài: không tăng độ trễ, không có rủi ro trên đường chính.
4. Script mặc định **chỉ đếm**; gọi Jev thật phải có cờ `--i-know-real-jev` và được chủ dự án cho phép (theo mẫu `measure_jev_pregrade.py`).
5. **Quyền riêng tư:** chỉ hướng 2 gửi nội dung của người học, và chỉ của tài khoản **người lớn** (giống chính sách hiện có trong `PRIVACY_NOTES.md`). Hướng 1 chỉ gửi nội dung bài tập, không có dữ liệu người học.
6. Không đụng tập test đóng băng, corpus hay eval queries. Đo trên dữ liệu bài tập và bài làm, không dùng `rag_queries`.
7. Ghim phiên bản `jev-1.16.0`; đổi phiên bản thì phải đo lại.

### Bảng `ai_labels` (migration mới)

| Cột | Ý nghĩa |
| --- | --- |
| `label_id` | UUID |
| `target_kind`, `target_id` | `exercise` hoặc `attempt` + id |
| `kind` | `lesson`, `level` (hướng 1) hoặc `error_type` (hướng 2) |
| `value`, `probability` | nhãn Jev chọn và xác suất của nó |
| `model` | ví dụ `jev-1.16.0` |
| `status` | `unreviewed` (mặc định, bắt buộc khi tạo) / `approved` / `rejected_by_human` |
| `reviewer`, `reviewed_at` | bắt buộc khi duyệt |
| `created_at` | |

- Ràng buộc duy nhất `(target_kind, target_id, kind, model)`, để chạy lại script không nhân đôi nhãn.
- `ai_labels.record()` luôn tạo `unreviewed` và không nhận tham số trạng thái.
- `ai_labels.review()` từ chối khi thiếu tên người duyệt.

## Hướng 1 — Jev gán bài học và cấp độ cho bài tập do AI sinh

**Mục đích.** Bài do Gemini sinh đã mang sẵn `document_id`, `topic` và `level_code` của bài học nguồn. Jev ở đây là **người kiểm tra thứ hai**: bài này có thật sự luyện đúng điểm ngữ pháp và đúng cấp độ không? Những bài Jev không đồng ý sẽ được đẩy lên đầu hàng chờ duyệt, để người duyệt xem trước.

**Cách làm**

- `app/exercises/jev_labels.py`, lớp `JevLabeler`, có hàm `tag_exercise(text, lessons, levels)`.
  - Một lần gọi Jev gồm hai câu hỏi `choice`: `lesson` (lấy tên và đoạn đầu bài học từ corpus) và `level` (A1/A2/B1).
  - Lỗi, nghỉ sau lỗi, hoặc Jev chọn bài không có trong corpus thì trả `None`.
- `scripts/jev_tag_exercises.py` chạy trên bài `validated`, ghi 2 nhãn vào `ai_labels`.
- Trang duyệt (`AdminExerciseRead`) hiện thêm nhãn Jev và cờ "Jev không đồng ý", nhưng chỉ khi `EXERCISE_ADMIN_ENABLED`.

**Cách đo trước khi tin.** Nhãn chuẩn là bài **người đã duyệt** (`review_status=approved`) cùng bài học nguồn của nó.
- Tỉ lệ Jev chọn trùng bài học và trùng cấp độ.
- Ma trận nhầm lẫn theo cấp độ.
- Với bài `rejected_by_human`: Jev có báo "không đồng ý" nhiều hơn với bài được duyệt không? Nếu không hơn, hướng này không có giá trị và nên dừng.

**Không làm:** không tự đổi `document_id`, `level_code` hay `topic`; không tự duyệt hoặc tự loại bài.

**Mở rộng sau (ngoài phạm vi):** áp dụng tương tự cho bộ từ vựng theo chủ đề (`vocab_topics`).

## Hướng 2 — Jev phân loại lỗi cho mục "Lỗi của tôi"

**Mục đích.** Hiện có hai chỗ "Lỗi của tôi" bị thô:
- Bài chấm bằng luật mà sai thì nhận luôn `ex.error_type` của bài.
- Gemini trả loại lỗi lạ thì bị đổi thành `other`.

Jev chọn một loại trong danh mục `languages/en.yaml → error_taxonomy` (19 loại, **chưa duyệt**).

**Cách làm (pha 1: chạy bóng)**

- `JevLabeler.classify_error(question, answer, reference, taxonomy)`: một câu hỏi `choice` trên id danh mục.
  - Jev chọn id ngoài danh mục thì trả `None`, không tự đổi thành `other`.
  - Không gửi user_id, email, age_group hay attempt_id.
- `scripts/jev_label_errors.py`:
  - `load_wrong_attempts()` chỉ lấy bài **sai** của **người lớn**; câu trả lời được che PII lần nữa trước khi gửi.
  - Ghi nhãn `error_type` vào `ai_labels` (`unreviewed`).
- **Trang "Lỗi của tôi" và bảng `error_events` giữ nguyên.** Đã có test khẳng định điều này.

**Cách đo.**
- So nhãn Jev với loại lỗi Gemini đã gán, xem độ khớp từng loại và macro-F1. Nhãn Gemini có nhiễu, nên cần thêm một mẫu khoảng 100 bài do người gán để làm chuẩn.
- Riêng nhóm `other` và nhóm bài chấm bằng luật: Jev có đưa được về loại cụ thể và **đúng** không?

**Pha 2 (chỉ sau khi đo và được duyệt).** Người duyệt xác nhận nhãn trên trang duyệt. Chỉ nhãn `approved` mới được thay `other` hoặc nhãn mặc định trong "Lỗi của tôi". Cần một test mới cho pha này.

**Pha 3 (ngoài phạm vi).** Gọi Jev ngay lúc chấm. Chỉ cân nhắc khi pha 2 cho thấy độ chính xác đủ cao và độ trễ chấp nhận được.

## Thứ tự cài đặt đề xuất

1. Migration `ai_labels` + `app/services/ai_labels.py`. Pass 2 test `record` và `review`.
2. `JevLabeler.tag_exercise` + `scripts/jev_tag_exercises.py` (chế độ chỉ đếm). Pass 3 test hướng 1.
3. `JevLabeler.classify_error` + `scripts/jev_label_errors.py`. Pass 4 test hướng 2.
4. Hiện nhãn Jev trên trang duyệt (chỉ admin).
5. **Hỏi chủ dự án** rồi mới chạy thật: hướng 1 trước (không có dữ liệu người học), hướng 2 sau.
6. Báo cáo số đo. Chỉ khi số đo đạt thì mới tính tới pha 2.

Mỗi bước: test của bước đó chuyển từ `xfail` sang `XPASS` (strict, nên pytest báo đỏ) → bỏ dấu `xfail` → toàn bộ suite xanh.

## Cần chủ dự án quyết định

- ~~**Hướng 2 có gửi đáp án tham chiếu cho Jev không?**~~ Đã chọn **có gửi** (theo yêu cầu cài đặt bước 7); `PRIVACY_NOTES.md` đã cập nhật.
  Lý do ban đầu: Có đáp án thì phân loại lỗi chính xác hơn. Gemini đã nhận đáp án khi chấm, và việc gửi diễn ra giữa server với server, không lộ cho người học. Nhưng như vậy là gửi thêm dữ liệu sang bên thứ ba. Test hiện giả định **có gửi**, và phải cập nhật `PRIVACY_NOTES.md` nếu chọn vậy.
- **Có thêm migration không?** Phương án không cần migration là lưu nhãn hướng 1 vào `generation_meta["jev_tags"]`; hướng 2 thì vẫn cần bảng riêng.
- **Chi phí API TypeSafe** cho số lời gọi dự kiến. Hướng 1 khoảng 1 lời gọi mỗi bài `validated`; hướng 2 khoảng 1 lời gọi mỗi bài sai.
- **Ai duyệt danh mục lỗi.** Danh mục còn "CHƯA DUYỆT", nên phân loại theo một danh mục chưa duyệt sẽ làm số đo kém tin cậy.

## Rủi ro

- Chưa có số đo nào cho hai hướng này. Benchmark trước đó chỉ đo chấm đúng/sai câu dịch, và kết quả là 50/50.
- Nhãn chuẩn của hướng 2 chủ yếu là nhãn Gemini, có nhiễu. Kết luận phải dựa trên mẫu do người gán.
- Hướng 1 có thể chỉ lặp lại bài học nguồn (gần như luôn đồng ý), tức không thêm thông tin. Phép so với bài `rejected_by_human` dùng để phát hiện chuyện này.
