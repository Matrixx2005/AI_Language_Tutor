# Duyệt bộ ca đánh giá Gia sư AI phân tích sâu (Tuần 9 — C1)

- **Trạng thái bộ ca:** `AI soạn, CHỜ NGƯỜI DUYỆT` (60 ca `analyze_text` + 20 ca `vocab`/`compare`/`check_translation`).
- **Lưu ý quan trọng:** Bảng phân loại 19 mã lỗi trong `languages/en.yaml` hiện đang ở trạng thái **`CHƯA DUYỆT`**.
- **Nhiệm vụ chủ dự án:** duyệt/sửa ít nhất **20 câu đầu** dưới đây (gồm câu đúng và câu có lỗi) trước khi dùng kết quả trong luận văn.

## 20 ca ưu tiên duyệt đầu tiên (10 câu đúng + 10 câu có lỗi)

| # | Mã ca | Nhóm | Mức | Câu đầu vào | Đáp án vàng (mã lỗi / câu sửa) | Duyệt |
|---|---|---|---|---|---|---|
| 1 | `AT-C01` | correct | A1 | I live in Hanoi with my family. | Đúng hoàn toàn | [ ] |
| 2 | `AT-C02` | correct | A1 | She is a student at a primary school. | Đúng hoàn toàn | [ ] |
| 3 | `AT-C03` | correct | A1 | We have two cats and a dog. | Đúng hoàn toàn | [ ] |
| 4 | `AT-C04` | correct | A1 | My father goes to work by motorbike every morning. | Đúng hoàn toàn | [ ] |
| 5 | `AT-C05` | correct | A1 | There are five books on the table. | Đúng hoàn toàn | [ ] |
| 6 | `AT-C06` | correct | A1 | He can swim very well. | Đúng hoàn toàn | [ ] |
| 7 | `AT-C07` | correct | A1 | I usually wake up at six o'clock. | Đúng hoàn toàn | [ ] |
| 8 | `AT-C08` | correct | A2 | Yesterday I visited my grandparents in the countryside. | Đúng hoàn toàn | [ ] |
| 9 | `AT-C09` | correct | A2 | She is reading an interesting book right now. | Đúng hoàn toàn | [ ] |
| 10 | `AT-C10` | correct | A2 | My sister is taller than me. | Đúng hoàn toàn | [ ] |
| 11 | `AT-S01` | single_error | A1 | She is teacher. | `article` → She is a teacher. | [ ] |
| 12 | `AT-S02` | single_error | A1 | I have two book. | `plural_countable` → I have two books. | [ ] |
| 13 | `AT-S03` | single_error | A1 | He work in a hospital. | `subject_verb_agreement` → He works in a hospital. | [ ] |
| 14 | `AT-S04` | single_error | A1 | She very happy today. | `missing_be_auxiliary` → She is very happy today. | [ ] |
| 15 | `AT-S05` | single_error | A1 | I was born on 2008. | `preposition` → I was born in 2008. | [ ] |
| 16 | `AT-S06` | single_error | A1 | I go always to school by bus. | `word_order` → I always go to school by bus. | [ ] |
| 17 | `AT-S07` | single_error | A1 | She can to swim very fast. | `modal_verb` → She can swim very fast. | [ ] |
| 18 | `AT-S08` | single_error | A1 | My mother loves his job. | `pronoun_possessive` → My mother loves her job. | [ ] |
| 19 | `AT-S09` | single_error | A1 | There is three apples on the desk. | `quantity_degree` → There are three apples on the desk. | [ ] |
| 20 | `AT-S10` | single_error | A1 | i live in vietnam. | `spelling_capitalization` → I live in Vietnam. | [ ] |

## Phần còn lại (chưa duyệt)
- Còn **40 ca `analyze_text`** (`AT-C11..C20`, `AT-S11..S30`, `AT-M01..M10`) và **20 ca chế độ khác** (`VC-01..07`, `CP-01..07`, `TR-01..06`) trong `data/evaluation/tutor_v2_eval_v1.json`.
- Mọi ca chưa được người duyệt phải ghi rõ trạng thái `CHỜ NGƯỜI DUYỆT` trong báo cáo.
