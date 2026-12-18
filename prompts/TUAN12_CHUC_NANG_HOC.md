# TUẦN 12 – HOÀN THIỆN CHỨC NĂNG HỌC: GỢI Ý BÀI, GIA SƯ AI, BÀI HỌC ĐA DẠNG, SỬA LỖI, ĐỀ XUẤT LUYỆN TẬP

(Dán nguyên văn cho Claude Code. CHỈ chạy sau khi Tuần 11 (giao diện khối xếp) đã commit xong và `git status` sạch. Dùng lại bộ thành phần `BrickButton/BrickCard/...` và `Buddy` của Tuần 11; không viết lại giao diện.)

## 0. Quy tắc bắt buộc (như các tuần trước)
- Chỉ `git commit`, KHÔNG push. KHÔNG đọc/sửa `.env`. Hỏi phép trước khi cài hoặc tải gì.
- Không đụng: cấu hình đóng băng, test split, corpus đóng băng, bộ truy vấn eval. Mọi thay đổi gia sư/chọn bài ghi nhãn "sau đăng ký" trong tài liệu.
- Ngân sách Gemini tuần này: tối đa 40 lời gọi, pace ≥ 4,5 giây/lời gọi, dừng sau 3 lỗi liên tiếp, ghi sổ vào `experiments/week12_llm_budget.json`. Mọi tính năng MẶC ĐỊNH chạy KHÔNG cần LLM (tất định); LLM chỉ để soạn nháp nội dung hoặc diễn giải, và nội dung do LLM soạn luôn ở trạng thái `unreviewed`, không hiện cho người học cho tới khi được duyệt.
- Nội dung cho trẻ em: câu ngắn, từ ngữ lành mạnh; mọi nội dung mới đi qua bộ lọc an toàn trẻ em đã có (Tuần 10) và có nút "Báo câu lạ".
- Nhãn trung thực: cái gì chưa kiểm chứng trên trình duyệt thật/chưa được người duyệt thì ghi "CHƯA KIỂM CHỨNG"/"CHƯA DUYỆT". Không bịa số liệu.
- Báo cáo cuối 7 mục + ≥ 10 lần cố ý làm hỏng (mutation) → test đỏ → khôi phục bằng `cmp`.

## 1. Việc đầu tiên: khảo sát hiện trạng (không sửa gì)
Đọc và tóm tắt trong `docs/tuan-12/HIEN_TRANG.md` (có số thật, lấy bằng truy vấn DB/đếm file, KHÔNG ước lượng): (a) số bài tập theo `exercise_type` × `level` × `document_id` × `review_status`; (b) số bài học (33: 11 A1/11 A2/11 B1) và chủ điểm nào chưa có đủ bài tập tới mức tối thiểu 6 bài (≥ 3 dạng khác nhau); (c) cách `learning.next_exercise_v2` và `learning/selection.py` đang chọn bài, DailyPlan Tuần 10; (d) luồng khi làm sai hiện nay (kết quả chấm, `ErrorEvent`, trang "Lỗi của tôi"); (e) các chỗ gia sư (`chat.py`) nhận ngữ cảnh người học. Kết thúc bằng bảng "khoảng trống" xếp theo mức ưu tiên. Các phần dưới đây là yêu cầu; nếu khảo sát cho thấy một phần đã có, nói thẳng và chỉ làm phần còn thiếu.

## 2. Gợi ý bài học (Học gì tiếp theo)
2.1 **Đồ thị tiên quyết**: file `data/processed/lesson_graph_v1.json` mô tả thứ tự và phụ thuộc giữa 33 bài (ví dụ: động từ be → hiện tại đơn → hiện tại tiếp diễn). Soạn tay theo trình độ, kèm validator (không vòng, mọi id tồn tại, A1 không phụ thuộc B1). Ghi rõ "thứ tự do leader đề xuất, CHƯA DUYỆT bởi giáo viên".
2.2 **Hàm thuần `recommend_lessons(user_state, graph, seed)`** trong `backend/app/learning/` trả tối đa 3 gợi ý, mỗi gợi ý có `lesson_id`, `reason_code`, `reason_vi` (thân thiện cho trẻ, ≤ 90 ký tự), `estimated_minutes`. Mã lý do: `review_due`, `fix_weak`, `next_in_path`, `unlock_new`, `challenge`. Quy tắc: bài đến hạn ôn trước; rồi chủ đề yếu (mastery thấp/lỗi gần đây) mà tiên quyết đã đạt; rồi bài kế tiếp trên đường học; không gợi ý bài mà tiên quyết chưa đạt (trừ khi người học tự chọn, khi đó chỉ cảnh báo nhẹ); mỗi ngày tối đa 1 bài "thử thách" nếu mastery tiên quyết cao. Có `seed` để tái lập.
2.3 **API** `GET /learn/recommendations` (cache theo trạng thái, không gọi LLM) và dùng chung nguồn với DailyPlan để hai nơi không gợi ý mâu thuẫn.
2.4 **Giao diện**: trên trang Học, "Đường xếp khối" lấy trạng thái từng bài từ API (đã xong/đang học/chưa mở/khóa), khối gợi ý hiển thị lý do bằng lời. Không bịa dữ liệu khi chưa có lịch sử: hiển thị bài đầu tiên của cấp từ placement.
2.5 Tiêu chí: bộ test mô phỏng ≥ 12 hồ sơ người học giả (mới, yếu một chủ đề, đã giỏi, đến hạn ôn nhiều, bỏ dở...) kiểm các bất biến: không gợi ý bài khóa, không lặp bài vừa làm, luôn có ít nhất 1 gợi ý nếu còn bài, tất định theo seed.

## 3. Bài học đa dạng, phong phú
3.1 **Mỗi bài học có "thẻ học nhanh"** (2–3 phút) trước khi làm bài tập: tên bài tiếng Việt, 1–2 câu giải thích đơn giản, 3 ví dụ EN–VI, 1 mẹo nhớ, rồi mới tới bài tập. Soạn từ nội dung 33 bài ngữ pháp có sẵn bằng bộ rút gọn tất định (cắt đoạn, chọn ví dụ), phần LLM chỉ dùng để soạn nháp lời giải thích ≤ 30 từ cho trẻ, lưu ở `data/extended/lesson_cards_draft.json` với `review_status: unreviewed`; chỉ hiển thị thẻ đã duyệt, chưa duyệt thì hiện bản rút gọn tất định kèm nhãn nhỏ "Bản tự động".
3.2 **Thêm dạng bài (chấm bằng quy tắc, không LLM)**, mỗi dạng có schema, validator, chấm và test riêng, thêm vào `rule_graded_types`:
 - `match_pairs`: nối 4–5 cặp từ–nghĩa (từ NGSL + `vocab_glosses_vi.json` đã duyệt).
 - `true_false`: đúng/sai với câu cho trước (có đáp án và lý do).
 - `listen_choose`: nghe (Web Speech TTS) rồi chọn câu/từ đúng; có chế độ chỉ đọc chữ khi trình duyệt không có giọng.
 - `word_order_kids`: sắp xếp câu 4–7 từ bằng cách bấm các khối chữ (có thể dùng lại `reorder`, thêm giao diện khối kéo/bấm, bàn phím được).
 - `fix_the_sentence`: sửa lỗi sai trong câu (mở rộng `error_correction`, xem mục 5).
3.3 **Mục tiêu nội dung** (đếm bằng script, không bịa): mỗi chủ điểm ở A1–A2 có ≥ 8 bài đã duyệt thuộc ≥ 4 dạng; B1 ≥ 6 bài thuộc ≥ 3 dạng. Phần thiếu: sinh bằng `scripts/generate_extended_exercises.py` (mở rộng) từ Tatoeba/NGSL/gói truyện, đi qua validator + bộ lọc an toàn trẻ em, lưu `unreviewed` và xuất phiếu duyệt `docs/tuan-12/EXERCISE_REVIEW_W12.md` (có cột "Giữ/Bỏ/Sửa") để chủ dự án duyệt. KHÔNG tự đánh dấu approved.
3.4 **Chủ đề cho trẻ** (từ vựng lành mạnh, tự soạn, ≤ 60 từ/chủ đề): động vật, màu sắc, gia đình, đồ ăn, trường học, cơ thể, thời tiết, đồ chơi. File `data/extended/kids_topics_v1.json` (tự soạn, giấy phép CC BY 4.0 do chủ dự án chốt, ghi trong `THIRD_PARTY_NOTICES`/MANIFEST), mỗi từ có nghĩa tiếng Việt + 1 câu ví dụ ngắn; `unreviewed` cho tới khi duyệt. Hình minh họa: dùng khối SVG đơn giản vẽ tay theo phong cách khối xếp cho tối đa 12 từ mẫu để chứng minh luồng; KHÔNG tải ảnh ngoài, KHÔNG dùng emoji làm hình chính.
3.5 **Xen kẽ dạng bài**: bộ chọn tránh 2 bài cùng dạng liên tiếp (đã có) và đảm bảo một phiên 5–8 bài có ≥ 3 dạng khi kho đủ. Thêm test.

## 4. Gia sư AI (nâng cấp sau Tuần 9, không đụng cấu hình đóng băng)
4.1 **Chế độ trẻ em** (`learner_profile.age_band`: `child` | `teen` | `adult`, mặc định theo hồ sơ; không bắt buộc nhập ngày sinh, chỉ chọn nhóm tuổi): thêm tệp prompt `prompts/en/tutor_child.md` (câu ngắn, ≤ 3 câu mỗi ý, một ví dụ, khen cụ thể rồi sửa nhẹ, không dùng thuật ngữ ngữ pháp nặng nếu không cần) và quy tắc đầu ra (độ dài tối đa, giới hạn 1 câu hỏi cuối). Kiểm tra bằng bộ ca kiểm tất định (độ dài, có ví dụ, không thuật ngữ cấm); KHÔNG tuyên bố chất lượng sư phạm khi chưa có người chấm.
4.2 **Gợi ý câu hỏi tiếp theo (quick replies)**: sau mỗi câu trả lời của gia sư hiện 2–3 nút gợi ý tất định theo `tutor_mode` và chủ đề (ví dụ: "Cho mình thêm ví dụ", "Kiểm tra câu của mình", "Làm bài về chủ đề này"), không gọi LLM. Nút cuối dẫn sang bài luyện đúng chủ đề.
4.3 **Gia sư biết lỗi của bạn**: từ trang kết quả và trang "Lỗi của tôi" có nút "Hỏi gia sư về lỗi này" mở chat với `tutor_mode=explain_attempt` kèm ngữ cảnh lỗi đã được che PII (dùng `attempt_context.md` sẵn có). Tên bạn đồng hành (`buddy_name`) KHÔNG đưa vào prompt.
4.4 **Giải thích theo ba tầng** khi người học bấm "Chưa hiểu": (1) giải thích lại đơn giản hơn bằng tiếng Việt, (2) thêm ví dụ khác, (3) gợi ý quay lại thẻ học nhanh. Tầng 1–2 dùng LLM nhưng chỉ khi còn hạn mức; hết hạn mức thì dùng thẻ học nhanh tất định (hạ cấp an toàn, có thông báo thân thiện).
4.5 **An toàn**: giữ nguyên redact_pii_checked, filter_output, canary, `should_regenerate`. Thêm test: chế độ child không làm lộ prompt hệ thống; quick replies không chứa nội dung do người dùng gõ.

## 5. Sửa lỗi khi sai (vòng phản hồi ngay lập tức)
5.1 **Luồng 3 bước khi trả lời sai** (không chấm xong là hết): (1) báo "chưa đúng" nhẹ nhàng + gợi ý cấp 1 (chỉ ra phần cần xem, chưa lộ đáp án); (2) cho thử lại (tối đa 2 lần); lần thử 2 có gợi ý cấp 2 (ví dụ tương tự hoặc quy tắc ngắn); (3) hiện đáp án đúng + lý do + loại lỗi + liên kết thẻ học nhanh. Mỗi lần thử đều ghi nhận (`attempt_index`), nhưng chỉ lần cuối quyết định mastery; `ErrorEvent` ghi 1 lần cho mỗi bài (không nhân đôi khi thử lại). Thêm cột/bảng cần thiết bằng Alembic (có downgrade; kiểm upgrade→downgrade→upgrade).
5.2 **Giải thích lỗi tất định theo loại lỗi**: mỗi loại trong 19 loại taxonomy có `hint_l1_vi`, `hint_l2_vi`, `explain_vi` trong `languages/en.yaml` (hoặc file riêng), do Claude Code soạn nháp, đánh dấu "CHƯA DUYỆT", ngắn (≤ 25 từ mỗi mục), lời lẽ nhẹ nhàng, không đổ lỗi. Test: mọi loại lỗi đều có đủ 3 trường; không trường nào rỗng; không chứa từ cấm.
5.3 **Dạng `fix_the_sentence`**: người học bấm vào từ sai rồi chọn/gõ từ đúng; chấm bằng quy tắc (so khớp chuẩn hóa, nhiều đáp án chấp nhận được), phản hồi chỉ ra từ nào sai. Có test đáp án thừa/thiếu/đúng một phần.
5.4 **Bài "ghi nhớ lỗi"**: câu sai được đưa vào hàng ôn Leitner với lịch ngắn hơn (đến hạn sau 10 phút trong phiên, rồi 1 ngày, 3 ngày, 7 ngày), có giới hạn tối đa 10 thẻ lỗi/ngày để không quá tải.
5.5 **Giọng điệu cho trẻ**: các chuỗi hiển thị lấy từ một file i18n duy nhất (`frontend/src/copy/vi.ts`), có test không chứa từ tiêu cực ("sai rồi", "ngu", "tệ"...), dùng "chưa đúng", "thử lại nhé", "gần đúng rồi".

## 6. Đề xuất luyện tập (sau khi sai)
6.1 **Hàm thuần `build_practice_set(user_state, error_type|lesson_id, size=5, seed)`**: bộ luyện 5 câu cho một loại lỗi/chủ điểm: 2 câu dễ (cùng dạng đã sai), 2 câu vừa (dạng khác), 1 câu thử thách, không lặp bài đã làm trong 24 giờ; nếu kho không đủ thì giảm kích thước và NÓI RÕ ("Mình mới có 3 câu cho phần này").
6.2 **API** `POST /practice/sets` (body: `error_type` hoặc `lesson_id`; CSRF + giới hạn 20/giờ), trả danh sách bài và `reason_vi`. Không dùng LLM.
6.3 **Giao diện**: trang "Lỗi của tôi" đổi nút thành "Luyện 5 câu về lỗi này" (mở bộ luyện); sau mỗi bài sai ở trang kết quả có thẻ "Gợi ý luyện tiếp" (tối đa 2 mục, có lý do); cuối bộ luyện hiện tóm tắt (đúng x/5, lỗi còn lại, gợi ý tiếp) và cập nhật mục tiêu hôm nay. Dùng `Buddy` làm lời động viên, chuỗi lấy từ `copy/vi.ts`.
6.4 **Mô phỏng nội bộ**: mở rộng `scripts/simulate_learners.py` so sánh 3 chiến lược chọn luyện (ngẫu nhiên, chỉ chủ đề yếu, bộ luyện mới) trên người học giả; báo cáo số liệu kèm nhãn "chỉ chứng minh hành vi hệ thống dưới giả định mô phỏng, KHÔNG chứng minh hiệu quả học". Không đưa vào kết luận luận văn khi chưa có người học thật.

## 7. Dữ liệu, riêng tư, an toàn
- Không lưu câu trả lời tự do của người học vào log; `ErrorEvent` chỉ lưu loại lỗi + mã bài. Câu người học gõ vào `fix_the_sentence`/dịch đi qua redact PII trước khi lưu.
- Mọi endpoint mới: cookie + CSRF, Pydantic `extra=forbid`, giới hạn tần suất, kiểm quyền sở hữu (người A không đọc/đổi dữ liệu của B).
- Cập nhật `docs/KNOWN_RISKS.md` (rủi ro mới: nội dung trẻ em do máy soạn, thứ tự bài chưa duyệt, thẻ lỗi gây áp lực), `docs/PRIVACY_NOTES.md` (nhóm tuổi là dữ liệu mới), `docs/tuan-12/WEEK12_ACCEPTANCE.md` (bảng nghiệm thu, mục sai lệch so với prompt).

## 8. Kiểm thử bắt buộc
- Pytest: đồ thị tiên quyết, `recommend_lessons` (12 hồ sơ), dạng bài mới (chấm đúng/sai/biên), luồng thử lại (không nhân đôi `ErrorEvent`, mastery chỉ tính lần cuối), `build_practice_set` (kích thước, không lặp, đủ dạng, kho thiếu), quick replies, chế độ child, quyền sở hữu, CSRF, rate limit, migration.
- Vitest: thẻ học nhanh, các dạng bài mới (bàn phím, `aria`), luồng thử lại, bộ luyện, copy không có từ cấm.
- Mutation (≥ 10): bỏ kiểm tiên quyết, bỏ chống lặp bài, ghi `ErrorEvent` mỗi lần thử, bỏ giới hạn 2 lần thử, bỏ giới hạn 10 thẻ lỗi/ngày, bỏ CSRF ở `/practice/sets`, bỏ kiểm quyền sở hữu, bỏ redact PII khi lưu, đảo thứ tự ưu tiên `review_due` và `practice`, bỏ điều kiện hạ cấp khi hết hạn mức LLM. Mỗi lần test phải đỏ rồi khôi phục bằng `cmp`.
- Checklist trình duyệt thật (ghi CHƯA KIỂM CHỨNG nếu chưa chạy): 360 px, bàn phím, TTS có/không có giọng, giảm chuyển động, luồng sai→gợi ý→thử lại→đáp án→bộ luyện.

## 9. Commit và báo cáo
Commit nhỏ theo lớp: khảo sát → đồ thị+gợi ý bài → dạng bài mới → thẻ học nhanh+nội dung nháp → luồng sửa lỗi (+migration) → bộ luyện → gia sư (child, quick replies, hỏi về lỗi) → giao diện → tài liệu. Không push. Báo cáo cuối 7 mục: 1) đã làm; 2) chưa làm/lệch (nói thẳng); 3) số test/build thật + số lời gọi Gemini đã dùng; 4) mutation; 5) mục CHƯA KIỂM CHỨNG; 6) rủi ro mới; 7) việc cần người làm (duyệt phiếu bài tập `EXERCISE_REVIEW_W12.md`, duyệt thứ tự bài và thẻ học nhanh, duyệt chuỗi gợi ý lỗi, thử trên điện thoại, người học thật hoặc giáo viên xem nội dung trẻ em).
