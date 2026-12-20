# Kiểm tra tổng hợp — nhánh `feat/jev-buoc-7` (2026-12-20, sau đăng ký)

Phạm vi: toàn bộ tính năng, kiểm bằng AI giả (`FakeLLM`, `httpx2.MockTransport`) trên **DB test `ai_language_tutor_test`**.
Không gọi Gemini hay Jev thật, không mở DB chính, không đọc `.env`. Phiên kiểm này **chưa sửa gì trong mã**.

**Kết luận ngắn:**
- **Không tìm thấy lỗi chặn demo.** Mọi test tự động đều đạt (backend, frontend, migration).
- Còn ba khoảng trống: chưa kiểm được bảo mật thư viện Python vì máy chưa cài `pip-audit`; chưa thử trên trình duyệt hay điện thoại thật; bộ chấm bằng luật có thể còn chấm sai nhầm ở bài sắp xếp câu.

## 0. Cập nhật sau khi sửa (cùng ngày, chủ dự án duyệt cả 4 nhóm)

| Nhóm | Kết quả | Commit |
| --- | --- | --- |
| 1. Kiểm phụ thuộc (Q1) | Đã cài `pip-audit 2.10.1`, chạy `-r backend/requirements.txt`: **không có lỗ hổng đã biết**. `torch 2.15.0+cpu` vẫn bị bỏ qua (R8). Trên Windows cần đặt `PYTHONUTF8=1`. | `a06abd4` |
| 2. Tài liệu và cảnh báo vặt (N2, N4) | Hết cảnh báo Pydantic: chạy với `-W error::DeprecationWarning` vẫn đạt. R8 và R9 trong `KNOWN_RISKS.md` đã cập nhật. | `a06abd4` |
| 3. Bài sắp xếp câu chỉ có 1 đáp án (Q2) | Phiếu duyệt nhắc người duyệt tìm cách xếp đúng khác. Đã xuất lại `BAI_TAP_CON_LAI_CHUA_DUYET.xlsx`: 52 dòng có cảnh báo, 12 trong đó đã có lượt làm (ghi vào ghi chú). Cách chấm không đổi. | `2e3e509` |
| 4. Lint Python (N1) | `ruff.toml` chỉ bật quy tắc bắt lỗi thật (E9 và F). Đã sửa 22 import thừa hoặc f-string rỗng. `test_lint.py` giữ mã luôn sạch lint. | `d0c5c29` |

Sau khi sửa: `ruff`: All checks passed; `pytest`: 1797 đạt, 9 bỏ qua, 0 cảnh báo.
**Tách gói JS (N3), chủ dự án yêu cầu làm thêm:**
- Mọi trang trong `App.tsx` nạp lười. React và React Router nằm ở chunk `vendor` riêng (`vite.config.ts`).
- Gói chính: **631,6 kB → 141,7 kB** (gzip 190,5 → 44,7 kB). Thêm `vendor` 261,6 kB (gzip 83,2 kB), được trình duyệt giữ cache giữa các lần cập nhật.
- Mở `/login` lần đầu: khoảng 416 kB (gzip 133 kB), thay vì 631 kB (gzip 190 kB).
- Hết cảnh báo vượt 500 kB.
- Test mới: `app_lazy_routes.test.tsx` (hiện "Đang tải…" rồi tới trang thật) và `static.test.ts` (chặn import trang nạp ngay).
- Chưa thử trên trình duyệt thật: cần xem màn "Đang tải…" khi chuyển trang trên mạng di động.

**N6, phát hiện mới: test Vitest chập chờn khi máy bận.**
- Khi CPU bận, chạy cả bộ có 3–29 test quá giờ. Tổng thời gian 33–156 giây, so với 8,6 giây lúc máy rảnh.
- Nhóm test hỏng khác nhau giữa các lần chạy. **Mã gốc cũng hỏng như vậy**: 3 test, 34 giây, đã kiểm bằng `git stash`.
- Từng file chạy riêng đều đạt.
- Nguyên nhân: test dùng giới hạn chờ mặc định 1–5 giây.
- **Đã sửa:** `tests/setup.ts` đặt `asyncUtilTimeout: 5000`. `vitest.config.ts` đặt `testTimeout`/`hookTimeout` 30 giây và `maxWorkers` bằng một nửa số luồng CPU (tối đa 8).
- Kiểm lại: 3 lần chạy cả bộ, kể cả khi cố tình tạo tải bằng cách vừa build vừa chạy test, đều đạt 28/28 file (thời gian 33–110 giây).

**Còn mở:** Q3 (thử trên thiết bị thật). N5 đã sửa (xem bảng).

## 1. Bảng tổng

| Mục kiểm | Kết quả | Bằng chứng |
| --- | --- | --- |
| Backend `pytest` toàn bộ | **OK**: 1792 đạt, 0 hỏng, 9 bỏ qua, 0 xfail | `pytest -rsxX`. 9 test bỏ qua đều là smoke gọi API thật và cố ý tắt (`test_llm_smoke`, `test_rag_smoke` ×4, `test_exercise_smoke` ×2, `test_week6_smoke`), cộng `test_independent_check.py:122` ("đã có kết quả duyệt thật"). Có 1 cảnh báo Pydantic (mục 2.3, N2). |
| Frontend `npm run build` | **OK**, có cảnh báo | `tsc -b && vite build` thành công. Gói `index-*.js` nặng 631,6 kB (gzip 190 kB), vượt ngưỡng cảnh báo 500 kB (N3). |
| Frontend `npm test` | **OK**: 108/108 (node:test) và 183/183 (Vitest, 27 file) | `npm test` |
| Migration | **OK** | Một head duy nhất `d5a2b8c4e617`. Hạ một bậc rồi nâng lại đạt. Hạ về gốc rồi nâng lại đạt. `alembic check`: "No new upgrade operations detected". |
| Ràng buộc bảng `ai_labels` | **OK** | Có PK `pk_ai_labels`, unique `(target_kind, target_id, kind, model)`, 4 ràng buộc kiểm tra (kind, target_kind, status, xác suất 0–1) và chỉ mục `ix_ai_labels_target`. Chèn xác suất 1,5 thì bị `IntegrityError`. |
| Lint | **Dự án không quy định lint** | Không có `pyproject.toml`/ruff/flake8, cũng không có script lint trong `frontend/package.json`. Kiểm tĩnh duy nhất là `tsc` trong lúc build (đạt). Thay vào đó, mình quét import thừa bằng `ast` trên các file bước 7: không có. |
| Chốt chặn: API người học không đọc `ai_labels` | **OK** | `test_only_allowed_modules_touch_ai_labels`, `test_learner_exercise_api_hides_internal_metadata`, `test_unreviewed_error_labels_do_not_change_my_errors_page` đều đạt. |
| Chốt chặn: nhãn luôn `unreviewed` | **OK** | `services/ai_labels.py:35` là nơi tạo duy nhất, luôn `status="unreviewed"`. Trạng thái chỉ đổi ở `review()` (dòng 51), hàm bắt buộc tên người duyệt. Ứng dụng chưa gọi `review()` ở đâu (đúng với pha 1). |
| `npm audit` | **OK**: 0 lỗ hổng | `npm audit` |
| `pip-audit` | **CHƯA KIỂM** | Không có trong `.venv` lẫn trên máy. Cần bạn đồng ý cài gói (Q1). |
| Rủi ro "đã giảm thiểu" trong `KNOWN_RISKS.md` có test bảo chứng | **OK** | R2 (`test_safety_week8`, `test_adversarial`), R3 (`test_safety_week8`), R4 (`static.test.ts`, `test_week8_security`), R9 (`test_account_delete`, `account_delete.test.tsx`…): mọi file đều tồn tại và đạt. R9 vẫn ghi "chờ chạy test DB thật", nay đã lỗi thời (N4). |

### Phần B: luồng tính năng (AI giả, DB test, tài khoản người lớn và bé)

Có hai nguồn bằng chứng:
- Các test có sẵn, đều đạt trong lần chạy ở trên.
- Một kịch bản kiểm luồng riêng gồm 6 test, chạy trên DB test rồi rollback, đạt 6/6. Kịch bản này chỉ dùng để kiểm, không đưa vào repo.

| Luồng | Kết quả | Bằng chứng |
| --- | --- | --- |
| Đăng ký, đăng nhập bằng cookie HttpOnly + CSRF | **OK** | Kịch bản kiểm luồng: `alt_session` có HttpOnly và SameSite=Lax; `alt_csrf` không HttpOnly. POST thiếu `X-CSRF-Token` → 403, có header → thành công. Thêm `test_week8_security.py`, `auth.test.tsx`. |
| Đánh giá đầu vào | **OK** (theo test) | `test_placement_api.py`, `test_placement_lifecycle.py`, `test_week13_g3_placement.py`, `placement_g3.test.tsx` |
| Học mới `/lesson`, menu 4 mục | **OK** (theo test) | `lesson_page.test.tsx`, `nav.test.tsx`, `learn_hub.test.tsx`, `learn_open.test.tsx` |
| Làm bài mcq, cloze, reorder, error_correction, translate_vi_en | **OK** | Kịch bản kiểm luồng: mỗi dạng chấm đúng/sai như mong đợi. error_correction nhận cả câu lẫn "chỉ gõ từ đã sửa". |
| Chấm lại bài pending | **OK ở API**; **CHƯA KIỂM trên trình duyệt** | Kịch bản kiểm luồng: AI quá giờ → bài `pending` → `/regrade` → `graded`. Thêm `test_llm_failure_keeps_attempt_pending_and_regrade_is_idempotent`, `errors_pending.test.tsx`. |
| Ôn tập | **OK** (theo test) | `test_learning_api.py`, `test_e2e_week6.py` (`/review/due`) |
| Gia sư chat (RAG + trích dẫn) | **OK với retriever giả** | `test_chat_rag.py`: trích dẫn hợp lệ, retriever lỗi thì về chế độ llm_only, không lộ nguồn sang người khác. RAG thật (BGE-M3/Qdrant) chỉ có smoke và đang tắt. |
| Khám phá | **OK** (theo test) | `explore.test.tsx` |
| "Lỗi của tôi" và Tiến bộ | **OK** | Kịch bản kiểm luồng: sai 3 lần cùng một bài → `top_error_types.count = 1`, dù có 3 ErrorEvent. Ẩn "- → -", ẩn mã `gram-en-…`, đáp án không lặp: `week14_seven_fixes.test.tsx` (các ca ở dòng 48–109). **Lưu ý:** API vẫn trả mã bài làm khóa (`accuracy_by_topic`, `needs_practice`); việc ẩn mã là ở giao diện, đúng thiết kế. |
| Từ vựng theo chủ đề | **OK** (theo test) | `test_vocab_*.py`, `vocab.test.tsx` |
| Xuất và xóa tài khoản | **OK** | Kịch bản kiểm luồng: export có dữ liệu, xóa → 204, token cũ → 401. Thêm `test_account_delete.py` (có nhãn AI của bài làm), `test_account_export_full.py`. |
| Tài khoản bé: không có nút dẫn tới trang trống | **OK** (theo test) | `week14_seven_fixes.test.tsx:148–159` |
| Tài khoản bé: không gửi gì sang Jev | **OK** | Kịch bản kiểm luồng: bật bộ chấm sơ bộ giả, bé nộp bài dịch → 0 lời gọi; người lớn → 1 lời gọi, `feedback.source = "jev_pregrade"`. Thêm `test_minors_never_reach_jev`. |
| Trang duyệt (`EXERCISE_ADMIN_ENABLED`) | **OK** | `test_exercises.py` (tắt cờ → 404, không nhận reviewer từ client), `test_admin_queue_shows_jev_labels_and_disagreement` |
| Màn 375 px và máy tính bàn | **CHƯA KIỂM** | Không có trình duyệt hay thiết bị thật trong phiên này. Test jsdom không đo được bố cục. |

### Phần C: Jev

| Mục | Kết quả | Bằng chứng |
| --- | --- | --- |
| `JEV_PREGRADE_ENABLED` mặc định false | **OK ở code** | `jev_pregrade.py`: `jev_pregrade_enabled: bool = False`; `test_flag_off_behaves_as_before`. Giá trị trong `.env` không được đọc (theo quy tắc). |
| Bật cờ: chỉ người lớn, chỉ translate_vi_en | **OK** | `test_minors_never_reach_jev`, `test_other_exercise_types_never_reach_jev`, kịch bản kiểm luồng |
| Jev lỗi hoặc không chắc → về Gemini | **OK** | `test_errors_fall_back`, `test_unsure_jev_keeps_gemini_path`, `test_cooldown_after_error` |
| Bài Jev chấm có `feedback.source = "jev_pregrade"` | **OK** | `test_confident_jev_skips_llm`, kịch bản kiểm luồng |
| Rà commit `6805655` (chấm lại trên DB chính) | **OK** | Nhật ký `data/private/regrade/regrade_rule_20261220T100549Z.jsonl` (file duy nhất trong thư mục): 6 dòng, 6 mã bài làm khác nhau, cả 6 chuyển sai → đúng, **trùng đúng** 6 bài người duyệt đánh `KHONG_PHAI_LOI`, xóa tổng 4 ErrorEvent `[1,1,1,1,0,0]`. Script chỉ ghi bài trong danh sách tìm được (`find_fixable`); lần xem trước ngay sau đó báo còn 0. Không mở DB chính trong phiên kiểm này. |

## 2. Danh sách lỗi theo mức

### 2.1 Chặn demo

Không có.

### 2.2 Quan trọng

**Q1. Chưa kiểm lỗ hổng thư viện Python.**
- **Tái hiện:** `python -m pip_audit` → "No module named pip_audit".
- **Nguyên nhân:** chưa cài `pip-audit`.
- **Ảnh hưởng:** không biết các gói Python có lỗ hổng đã công bố hay không. Phía frontend đã sạch.

**Q2. Bộ chấm bằng luật có thể còn chấm sai nhầm ở bài sắp xếp câu.**
- **Bằng chứng:** trên 47 bài sai người lớn, người duyệt thấy 6 bài (13%) thật ra đúng. Đã sửa hai nguyên nhân (commit `6805655`).
- **Còn lại:** bài `reorder` chỉ nhận đúng các câu trong `accepted`. Bộ từ có thể xếp được nhiều câu đúng (ví dụ "These are new shoes"), nhưng hiện mới biết một bài như vậy trên 53 bài sắp xếp.
- **Nguyên nhân:** nội dung do AI sinh chỉ có một đáp án và chưa được duyệt.
- **Ảnh hưởng:** người học đúng mà bị chấm sai, đồng thời "Lỗi của tôi" ghi lỗi oan.

**Q3. Giao diện chưa được thử trên trình duyệt hay thiết bị thật.**
- Màn 375 px, máy tính bàn, và chấm lại bài pending trên trình duyệt đều **CHƯA KIỂM**.
- **Ảnh hưởng:** chưa có bằng chứng giao diện dùng được trên điện thoại.

### 2.3 Nhỏ

| # | Mô tả | Tái hiện, bằng chứng | Nguyên nhân gốc | Ảnh hưởng |
| --- | --- | --- | --- | --- |
| N1 | Dự án không có lint Python | Không có cấu hình lint | Chưa từng thiết lập | Lỗi vặt (import thừa, biến chết) không bị bắt tự động |
| N2 | Cảnh báo Pydantic sẽ thành lỗi ở Pydantic v3 | `test_week11b_unreviewed.py:176` đọc `model_fields` từ instance | Test viết theo cách cũ | Chỉ ảnh hưởng test, khi nâng Pydantic |
| N3 | Gói JS chính 631 kB | Cảnh báo trong `vite build` | Chưa tách mã theo trang cho phần lõi | Tải lần đầu chậm hơn trên mạng di động |
| N4 | Tài liệu lỗi thời | `KNOWN_RISKS.md` R9 vẫn ghi "chờ chạy test DB thật", trong khi `test_account_delete.py` đã chạy trên Postgres | Chưa cập nhật tài liệu | Người đọc hiểu sai trạng thái |
| N5 | Chấm lại không tính lại điểm thành thạo chính xác | `regrade_rule_attempts.py` chỉ cộng số câu đúng ở lần nộp đầu; 2 bài qua luồng "làm lại" có thể lệch nhẹ | **ĐÃ SỬA** (2026-12-20): `scripts/recompute_mastery.py` phát lại lịch sử theo đúng quy tắc app. `--check` trên DB chính: khớp 16/16 dòng có lịch sử thật (5 dòng lệch còn lại là điểm giả của tài khoản demo do `seed_demo_learner.py` ghi, không có lịch sử). Đã ghi 2 cặp: 0,862 → 0,898 và 0,756 → 0,865 (số lần làm/đúng không đổi) | — |

## 3. Phương án sửa

Thứ tự sửa xếp theo tỉ lệ tác động trên công sức, việc cao nhất trước.

| Thứ tự | Nhóm (nguyên nhân chung) | Gồm | Công sức | Rủi ro khi sửa | Test cần thêm |
| --- | --- | --- | --- | --- | --- |
| 1 | **Kiểm phụ thuộc** | Q1 | ~15 phút | Thấp: chỉ cài `pip-audit` để kiểm, không đổi gói ứng dụng. Nếu có lỗ hổng thì báo riêng, không tự nâng cấp. | Không (là việc kiểm) |
| 2 | **Tài liệu và cảnh báo vặt** | N2, N4 | ~15 phút | Rất thấp | N2: test cũ vẫn đạt, hết cảnh báo |
| 3 | **Chấm sai nhầm do nội dung có một đáp án** | Q2 | ~1 giờ | Thấp: chỉ thêm cảnh báo vào phiếu duyệt, không đổi cách chấm | Test phiếu: bài `reorder` có ≥ 4 từ mà chỉ có một đáp án thì hiện cảnh báo "kiểm có cách xếp đúng khác không" |
| 4 | **Lint Python** | N1 | ~30 phút | Trung bình: mã cũ có thể có nhiều cảnh báo. Chỉ bật cho file mới hoặc vừa sửa, không sửa hàng loạt mã cũ. Cần cài `ruff` (hỏi trước). | Không |
| 5 | **Thử giao diện thật** | Q3 | ~30 phút người dùng làm | Không | Ghi kết quả thủ công vào tài liệu |

Chi tiết cách làm nhóm 3: trong `export_exercise_review.py`, thêm cảnh báo cho bài `reorder` có từ 4 từ trở lên và chỉ một đáp án. Người duyệt sẽ thêm cách xếp đúng ngay trong phiếu, rồi áp dụng bằng `apply_reviewed_xlsx.py` như hiện nay.

**Nên KHÔNG sửa lúc này:**
- **Tự chấp nhận mọi cách xếp dùng đủ từ, hoặc gửi bài sắp xếp sai sang Gemini.** trong 9 bài sắp xếp bị chấm sai, 7 bài còn lại không được người duyệt đánh là đúng; gửi sang Gemini tốn hạn mức (sổ Tuần 7 đã ở mức 189/150).
- **Tách gói JS (N3).** Đụng tới định tuyến, dễ gây lỗi ngay trước demo. Chỉ làm nếu thử trên điện thoại thật thấy chậm.
- **Pha 2 của Jev.** Chưa đủ chuẩn: 34/100 nhãn người, 0 bài bị loại.

## 4. Việc cần người làm tay

1. **Duyệt nội dung:**
   - Điền các phiếu `docs/bai-tap/BAI_DICH_CHUA_DUYET.xlsx` và `BAI_TAP_CON_LAI_CHUA_DUYET.xlsx` (dòng 207 và 208 không được "Giữ"), `docs/DANH_MUC_LOI_DUYET.xlsx` (danh mục 19 loại lỗi), `docs/GOI_Y_LOI_DUYET.xlsx`.
   - Những bài bạn đánh "Bỏ" cũng là đối chứng cho hướng 1 của Jev (cần ít nhất 10 bài).
2. **Gán thêm khoảng 66 nhãn lỗi** để đủ 100 bài chuẩn: hiện có 34 bài dùng được trong 47 bài đã gán.
   - DB mới có 47 bài sai của người lớn, nên phải chờ có thêm bài làm.
   - Khi đã có thêm bài làm: import phiếu hiện tại ra CSV trước, rồi mới chạy `error_label_xlsx.py export --force` để lấy phiếu mới.
3. **Thử trên điện thoại thật (375 px) và máy tính bàn.** Đi qua các bước: đăng nhập → đánh giá đầu vào → `/lesson` (5 bài, có bài dịch) → tắt mạng khi đang chấm bài dịch rồi bật lại để thấy chấm lại pending → "Lỗi của tôi" → Tiến bộ → đăng nhập tài khoản bé → xuất và xóa tài khoản thử.
4. **Đo ngưỡng chấm sơ bộ của Jev trên bài dịch thật:** `scripts/measure_jev_pregrade.py`, cần đồng ý gọi Jev thật. Hiện chỉ có khoảng 11 bài dịch do Gemini chấm, nên chưa đủ để bật cờ.
