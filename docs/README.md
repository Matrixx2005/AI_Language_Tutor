# Tài liệu dự án — mục lục

Tài liệu dùng chung nằm ngay trong `docs/`. Tài liệu gắn với một tuần (prompt, nghiệm thu, phiếu duyệt, đăng ký trước, nhật ký kiểm chứng) nằm trong `docs/tuan-XX/`. Tài liệu luận văn nằm trong `docs/luan-van/`.

## Dùng chung

| File | Nội dung |
|---|---|
| [PROJECT_MASTER_PLAN.md](PROJECT_MASTER_PLAN.md) | Kế hoạch tổng, lộ trình 10 tuần, trạng thái từng tuần |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Kiến trúc hệ thống |
| [DATABASE_DESIGN.md](DATABASE_DESIGN.md) | Thiết kế cơ sở dữ liệu |
| [PERSONALIZATION.md](PERSONALIZATION.md) | Công thức cá nhân hóa, Leitner, `/next` (tham số tạm thời) |
| [ERROR_TAXONOMY.md](ERROR_TAXONOMY.md) | Danh mục lỗi người Việt học tiếng Anh (chưa duyệt) |
| [TUTOR_V2.md](TUTOR_V2.md) | Kiến trúc Gia sư phân tích sâu (Tuần 9) |
| [TU_VUNG.md](TU_VUNG.md) | Trang Từ vựng: cách ôn, bộ từ, duyệt bằng Excel |
| [THE_HOC_NHANH.md](THE_HOC_NHANH.md) | Ví dụ cho thẻ học nhanh: nguồn, duyệt bằng Excel |
| [UI_NAV.md](UI_NAV.md) · [MASCOT.md](MASCOT.md) | Điều hướng giao diện · nhân vật Rùa Bảo |
| [MULTILINGUAL_EXTENSION.md](MULTILINGUAL_EXTENSION.md) | Phác thảo mở rộng ngôn ngữ khác |
| [KNOWN_RISKS.md](KNOWN_RISKS.md) · [PRIVACY_NOTES.md](PRIVACY_NOTES.md) | Rủi ro đã biết · quyền riêng tư, cổng trước pilot |
| [DEMO_SCRIPT.md](DEMO_SCRIPT.md) · [DEPLOY_FREE.md](DEPLOY_FREE.md) | Kịch bản demo 10 phút · triển khai bản demo miễn phí |
| [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) | Giấy phép bên thứ ba |
| [ENVIRONMENT_CHECK.md](ENVIRONMENT_CHECK.md) | Kết quả `scripts/check_env.py` + liên kết tới nhật ký từng tuần |
| [figures/](figures/) | Hình dùng trong báo cáo đánh giá và luận văn |

## Luận văn — [luan-van/](luan-van/)

[THESIS_DRAFT.md](luan-van/THESIS_DRAFT.md) (bản nháp 5 chương) · [SLIDES_OUTLINE.md](luan-van/SLIDES_OUTLINE.md) (15 slide, kịch bản nói, câu hỏi hội đồng) · [REFERENCES_TODO.md](luan-van/REFERENCES_TODO.md) · [FINAL_CHECKLIST.md](luan-van/FINAL_CHECKLIST.md)

## Theo tuần

Mỗi thư mục có `NHAT_KY.md`: nhật ký kiểm chứng của tuần (tách nguyên văn từ `ENVIRONMENT_CHECK.md` cũ).

| Tuần | Nội dung chính | File |
|---|---|---|
| [1](tuan-01/) | Thiết kế, dataset v1 | `EVALUATION_REVIEW.md` (duyệt dữ liệu Tuần 1) |
| [2](tuan-02/) | Docker, PostgreSQL, backend nền | chỉ có nhật ký |
| [3](tuan-03/) | Gemini, chat, placement | `PROMPT_WEEK3.md` (quy tắc cổng chất lượng dùng cho mọi tuần), `WEEK3_ACCEPTANCE.md` |
| [4](tuan-04/) | RAG | `WEEK4_ACCEPTANCE.md`, `CORPUS_REVIEW.md` |
| [5](tuan-05/) | Streamlit, bài tập, chấm bài | `WEEK5_ACCEPTANCE.md` (5A + 5B), `EVAL_REVIEW_V2.md`, `EXERCISE_REVIEW.md`, `COVERAGE_AUDIT.md` |
| [6](tuan-06/) | Mô hình người học, ôn tập, dashboard | `WEEK6A_ACCEPTANCE.md` |
| [7](tuan-07/) | React UI, đánh giá đăng ký trước | `WEEK7_ACCEPTANCE.md`, `EVAL_PREREGISTRATION.md`, `EVALUATION_REPORT.md`, `HUMAN_RATING.csv`, `PILOT_PLAN.md` |
| [8](tuan-08/) | Giao diện, nhân vật, triển khai, xóa tài khoản | `WEEK8_ACCEPTANCE.md`, `WEEK8_UI_ACCEPTANCE.md` |
| [9](tuan-09/) | Gia sư phân tích sâu, kho mở rộng | `WEEK9_ACCEPTANCE.md`, `TUTOR_EVAL_PREREGISTRATION.md`, `TUTOR_EVAL_REVIEW.md`, `TUTOR_V2_HUMAN_RATING.csv`, `EXTENDED_REVIEW.md` |
| [10](tuan-10/) | Bài hôm nay, chép chính tả, từ vựng, gói bài | `WEEK10_ACCEPTANCE.md`, `WEEK10_DESIGN.md`, `WEEK10_PREREGISTRATION.md`, `VOCAB_REVIEW.md`, `DICTATION_REVIEW.md`, `PACKS_REVIEW.md` |

## Đường dẫn cũ (trước khi sắp xếp ngày 2026-12-02)

Một số nơi **cố ý giữ đường dẫn cũ** `docs/<TÊN>.md` vì sửa sẽ phá bằng chứng:

- Ba file đăng ký trước (`EVAL_PREREGISTRATION.md`, `TUTOR_EVAL_PREREGISTRATION.md`, `WEEK10_PREREGISTRATION.md`): nội dung không đổi kể từ commit đăng ký.
- `scripts/eval_answers.py`, `scripts/eval_common.py`: nằm trong manifest đóng băng (`experiments/eval_freeze_manifest.json`); sửa sẽ làm `eval_freeze.py --check` báo lệch. Chấm phiếu mù: `python scripts/eval_answers.py --score-rating docs/tuan-07/HUMAN_RATING.csv`.
- Kết quả trong `experiments/` và các file `tuan-XX/NHAT_KY.md` (nhật ký nguyên văn).

Gặp đường dẫn cũ `docs/<TÊN>` thì tìm `<TÊN>` trong bảng "Theo tuần" ở trên. Các file đã bỏ (còn trong lịch sử Git): `PROMPT_WEEK1.md`, `PROMPT_WEEK2.md`, `DEFENSE_SLIDES.md` (đã gộp vào `SLIDES_OUTLINE.md`), `THESIS_OUTLINE.md` (thay bằng `THESIS_DRAFT.md`), `MASCOT_ARTIST_BRIEF.md`, `WEEK5A_ACCEPTANCE.md` và `WEEK5B_ACCEPTANCE.md` (gộp thành `tuan-05/WEEK5_ACCEPTANCE.md`).
