# Tuần 17 — Hiện trạng trước khi sửa (khảo sát, chưa đổi mã)

Nhãn: **sau đăng ký**. Ngày 2026-12-22. Đầu chuỗi Alembic: `a7e3c9d1f428`. DB đo: **DB test** `ai_language_tutor_test` (rollback sau khi đo).

## (a) DailyPlan chọn bài thế nào, có `reason` không

- Hàm thuần `learning/daily_plan.build_daily_plan` (dòng ~180) lấy bước từ 5 nguồn: thẻ ôn đến hạn, chính tả, từ mới, "Luyện lỗi" (bài theo loại lỗi hay mắc), và bài luyện theo gợi ý bài học (`recommend_lessons`).
- Mỗi bước là `PlanStep` (`learning/daily_plan.py:36`) gồm `step_id`, `kind` (`review`/`dictation`/`vocab`/`exercise`), `ref_id`, `title`, `estimated_minutes`, `target_path`.
- **Không có trường lý do.** Khác biệt "Luyện lỗi" và "Bài luyện" chỉ nằm ở tiêu đề hiển thị.
- `ref_id`:
  - bước `exercise` là mã bài tập;
  - bước `review` là mã bài tập, hoặc `v-<từ>` nếu là thẻ từ vựng;
  - bước `dictation` và `vocab` không có bài học ngữ pháp nào.
- **Kết luận B3:** không có mã lý do, nên dùng `reason_code = 'plan_step'` (không bịa mã khác). Chỉ ghi bước có bài tập, tức `exercise` và `review` trỏ tới bài tập; khi đó có `exercise_id` và `document_id` lấy từ bảng `exercises`. Bước chính tả và từ vựng không ghi.

## (b) `recommend_lessons` được gọi ở đâu, vì sao tính lại mỗi lần

| Nơi gọi | Dùng cho | Tính lại? |
|---|---|---|
| `services/week12.py:90` (`get_lesson_recommendations`) ← `GET /learn/recommendations` | Thẻ "Học tiếp" và "Gợi ý học tiếp" ở trang Học (`frontend/src/api/client.ts:408`, `ContinueCard.tsx`) | **Có, mỗi lần tải trang.** Kết quả phụ thuộc mastery, thẻ ôn đến hạn và 3 bài vừa làm, nên đổi ngay sau mỗi lần nộp bài. Seed theo ngày địa phương |
| `services/week10.py:630` | Nguồn bài cho DailyPlan (không hiển thị như "gợi ý") | Có, nhưng kế hoạch được chốt 1 lần/ngày (`_pin_today_plan`) |
| `services/reports.py:171` | 1 bài gợi ý trong thư tuần | Có; không phải danh sách gợi ý của trang Học |

- **Kết luận B2:** chỉ ghi ở `GET /learn/recommendations`, vì đó là lúc người học thấy gợi ý.
- Không lưu bảng kết quả gợi ý, nên tải lại trang sẽ ghi lại nhiều lần. Cần băm cả bộ gợi ý (`lesson_id` + `reason_code`) và so với lần ghi gần nhất trong cùng ngày địa phương.

## (c) Dòng `selection_events` chưa trả lời sau một lượt học có tải lại trang (số thật)

Kịch bản: một người, 3 bài. Gọi `/exercises/next` **5 lần** (tải lại) rồi nộp bài; sau đó **3 lần** rồi nộp. Đây là test tạm, đã xóa sau khi đo.

| Số lần chọn | Số bài khác nhau | Dòng log | Đã gắn bài nộp | **Chưa trả lời** | Chưa trả lời theo bài |
|---|---|---|---|---|---|
| 8 | 2 | 8 | 2 | **6** | 4 và 2 |

- Tỉ lệ "được làm" đọc từ log là 2/8 = 25%, trong khi người học đã làm **cả hai** bài được chọn.
- Nguyên nhân: tải lại trang chọn lại đúng bài cũ (seed không đổi khi chưa nộp), mỗi lần ghi một dòng, nhưng chỉ dòng mới nhất được gắn. Đây là vấn đề Phần A cần xử lý.

## (d) `daily_plan_snapshots` lưu gì, có dùng làm điểm ghi log không

- Bảng (`models/week10.py:139`) lưu cho mỗi (người, ngôn ngữ, ngày): `steps` (danh sách bước, bỏ cờ `completed`), `estimated_minutes`, `min_steps_to_complete`.
- Snapshot được tạo **đúng một lần mỗi ngày**, ở lần tải đầu (`services/week10._pin_today_plan`, có xử lý hai yêu cầu cùng lúc bằng `IntegrityError`).
- **Kết luận:** đây là điểm ghi log sạch cho `daily_plan`. Ghi lúc tạo snapshot thì không nhân đôi khi tải lại trang. Vẫn dùng băm như B2 để chống trường hợp hai yêu cầu cùng lúc.
