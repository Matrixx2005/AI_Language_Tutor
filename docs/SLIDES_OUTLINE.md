# Đề cương Slide bảo vệ (15 slide) + Kịch bản nói 10 phút + 10 câu hỏi hội đồng

*(Hợp nhất và mở rộng từ `docs/DEFENSE_SLIDES.md` theo yêu cầu mục C2.)*

## Phần 1 — Đề cương 15 slide & Kịch bản nói 10 phút

| Slide | Tiêu đề | Thời lượng | Nội dung chính trên slide | Ghi chú người nói |
|---|---|---|---|---|
| 1 | Trang bìa | 0:20 | AI Language Tutor — Gia sư tiếng Anh A1–B1 kết hợp RAG & Cá nhân hóa | Giới thiệu đề tài: kết hợp nghiên cứu thực nghiệm RAG và sản phẩm web hoàn chỉnh. |
| 2 | Bài toán & Câu hỏi nghiên cứu | 0:45 | Hạn chế của LLM thuần; Câu hỏi: Hybrid RAG có hơn LLM-only và Dense RAG? | Nhấn mạnh bài toán xuyên ngôn ngữ: người học hỏi tiếng Việt, tài liệu ngữ pháp tiếng Anh. |
| 3 | Phạm vi đã làm & đã cắt | 0:40 | Đã làm: 33 bài ngữ pháp, 5 dạng bài, Leitner, React + Streamlit; Cắt: từ vựng, bài đọc, pilot thật | Nêu rõ phần cắt phạm vi để thể hiện quản trị rủi ro và tính trung thực. |
| 4 | Kiến trúc hệ thống | 0:55 | React/Vite → FastAPI → PostgreSQL 18 + Qdrant + BGE-M3 + Gemini; Luồng RAG + hạ cấp an toàn | Chỉ rõ: che PII trước LLM, lọc đầu ra + kiểm trích dẫn `[n]`, Qdrant tắt vẫn không chết chat. |
| 5 | Thiết kế DB & Đa ngôn ngữ | 0:40 | 14 bảng (7 migration), `language_code` không hardcode CEFR, `llm_usage`, `is_synthetic` | Giải thích điểm mở rộng sang ngôn ngữ khác chỉ bằng file YAML và prompt. |
| 6 | Vòng học & Cá nhân hóa | 0:50 | Placement → `/exercises/next` v2 → 5 dạng bài → Lỗi → Leitner 5 hộp → Dashboard → Hỏi gia sư | Nêu rõ chốt an toàn: đáp án chỉ hiện sau khi chấm; tham số tạm thời, chưa hiệu chỉnh trên người thật. |
| 7 | Giao diện & Rùa Bảo 2D/3D | 0:45 | WCAG AA ≥ 4,5:1, nút ≥ 48 px; Rùa Bảo 2D sau đăng nhập, 3D nhẹ ở trang đăng nhập (≤ 6k tris, 15 draw call) | Nhấn mạnh tối ưu hiệu năng: chunk `three` tách riêng, tự rơi về 2D trên máy yếu, `forceContextLoss` khi rời trang. |
| 8 | Phương pháp thực nghiệm | 0:45 | Đăng ký trước (`3607836`), đóng băng hash, test 31 câu chạy 1 lần, bootstrap 2000, McNemar | Giải thích vì sao không tối ưu lại trên tập test sau khi xem kết quả. |
| 9 | Kết quả Truy xuất (B1) | 1:00 | Chèn `fig1_retrieval_test.svg`: Dense R@3=1,00/MRR=0,934 vs Hybrid 0,93/0,818 vs BM25 0,57 | Kết luận thẳng thắn: H1 không đủ bằng chứng; BM25 chỉ đạt 0,31 với câu tiếng Việt nên kéo Hybrid xuống. |
| 10 | Kết quả Câu trả lời (B2) | 0:55 | Chèn `fig2_answers_test.svg`: trích dẫn vàng Dense 0,93 / Hybrid 0,82 / LLM-only 0,00; nhóm none 6/6 vs 0/3 | Nêu phát hiện 19/93 câu bị cắt do trần 1024 token → đã sửa lên 2048 cho bản sau. |
| 11 | Đối kháng & Thử tải (B3–B4) | 0:50 | Chèn `fig3_load_chat_latency.svg`: 9/10 ca Gemini thật đạt; 0 lỗi 5xx ở 20 users; RAM ~2,1 GB | Chỉ ra nút thắt BGE-M3 trên CPU và khả năng hạ cấp 60/60 khi Qdrant tắt. |
| 12 | Bảo mật & Quyền riêng tư | 0:45 | Cookie HttpOnly + CSRF, che PII, lọc prompt leak, xuất/xóa dữ liệu, cổng gói trả phí trước pilot | Khẳng định không lưu token ở storage và không chạy pilot trên gói miễn phí. |
| 13 | Demo trực tiếp | 1:00 | Luồng trên React (theo `docs/DEMO_SCRIPT.md`); dự phòng `.\start.bat -Fake` | Trình bày nhanh vòng học thực tế (nếu thời gian cho phép). |
| 14 | Hạn chế & Bài học | 0:30 | Corpus nhỏ 33 bài, truy vấn chưa có chuyên gia duyệt, chưa có pilot người thật | Nhấn mạnh bài học không giả định trước Hybrid luôn tốt hơn Dense. |
| 15 | Kết luận & Hướng phát triển | 0:20 | Tóm tắt đóng góp + kế hoạch mở rộng; cảm ơn hội đồng | Chuyển sang phần hỏi đáp. |

---

## Phần 2 — 10 câu hỏi hội đồng thường gặp & câu trả lời trung thực

1. **Tại sao Hybrid RAG lại thua Dense RAG? Có phải triển khai RRF sai không?**
   → Không phải lỗi RRF mà do bản chất xuyên ngôn ngữ: 13/28 truy vấn test là tiếng Việt trong khi tài liệu là tiếng Anh, nên BM25 chỉ đạt Recall@3 = 0,31 và đưa nhiễu vào RRF trọng số đều. Đây là phát hiện thực nghiệm có giá trị; hướng xử lý trên dữ liệu mới là đặt trọng số RRF hoặc tắt BM25 với truy vấn tiếng Việt.
2. **Corpus chỉ có 33 bài thì Recall@3 = 1,00 có quá dễ không?**
   → Đúng, báo cáo đã ghi rõ đây là hạn chế lớn nhất: mỗi bài 1 chunk và chỉ 33 bài nên bài toán truy xuất dễ hơn thực tế. Tuy vậy, ngay trên tập nhỏ này vẫn thấy rõ sự chênh lệch giữa Dense và BM25 xuyên ngôn ngữ.
3. **Tại sao không chấm lại 19 câu bị cắt trên tập test sau khi tăng token lên 2048?**
   → Vì tập test đã đăng ký trước chỉ chạy một lần. Sinh lại có chọn lọc các câu xấu sẽ vi phạm nguyên tắc thực nghiệm và làm sai lệch so sánh công bằng; thay vào đó, lỗi cấu hình được báo cáo trung thực và sửa cho phiên bản vận hành.
4. **Cá nhân hóa Leitner có chứng minh được người học tiến bộ hơn không?**
   → Chưa. Hệ thống mới chạy mô phỏng giả lập (`simulate_learners.py`), chưa chạy pilot có nhóm đối chứng trên người học thật, nên báo cáo không tuyên bố cải thiện kết quả học tập.
5. **Tại sao không dùng LLM làm giám khảo (LLM-as-a-judge) trong đánh giá B2?**
   → Để tránh thiên vị cùng họ mô hình (self-preference bias) và tiết kiệm hạn mức; thay vào đó dùng chỉ số tự động khách quan (trích dẫn đúng bài vàng, từ chối ngoài phạm vi) kết hợp phiếu chấm mù thủ công `HUMAN_RATING.csv`.
6. **Chạy BGE-M3 trên CPU tốn ~2,1 GB RAM và chậm khi 20 người dùng đồng thời — triển khai thật thì sao?**
   → Máy chủ cần tối thiểu 4 GB RAM cho 1 worker; nếu mở rộng quy mô cần tách dịch vụ embedding ra GPU hoặc API embedding chuyên dụng và chuyển bộ đếm rate limit từ bộ nhớ tiến trình sang Redis.
7. **Hệ thống chống prompt injection và rò rỉ dữ liệu như thế nào?**
   → Phòng thủ nhiều lớp: tách hoàn toàn nội dung người dùng khỏi system prompt, che email/SĐT/CCCD trước khi gửi LLM, bọc tài liệu bằng dấu phân cách và gắn mã canary theo phiên, hậu kiểm lọc rò rỉ prompt và hướng dẫn nguy hiểm, xóa trích dẫn giả `[n]`. Vẫn ghi nhận trung thực ca A03 và giới hạn của bộ lọc quy tắc.
8. **Tại sao chưa chạy thử nghiệm với học sinh/người học thật?**
   → Vì đang dùng Gemini API gói miễn phí (điều khoản cho phép Google dùng nội dung để cải thiện sản phẩm). Đồ án đặt cổng quyền riêng tư bắt buộc: phải chuyển gói trả phí và chỉ mời người lớn ≥ 18 tuổi ký mẫu đồng ý mới chạy pilot.
9. **Nhân vật 3D trên trang đăng nhập có làm nặng trang học hay gây giật trên máy yếu không?**
   → Không. Chunk `three` được tách riêng hoàn toàn (không `modulepreload` ở `index.html`), chỉ tải động ở trang chưa đăng nhập khi qua bộ lọc `shouldUse3D` (tắt trên máy ≤ 2 nhân/≤ 2 GB RAM, cảm ứng < 768 px, hoặc `prefers-reduced-motion`). Khi rời trang sẽ `dispose` và `forceContextLoss` toàn bộ.
10. **Nếu muốn mở rộng sang tiếng Nhật hoặc tiếng Hàn thì phải sửa bao nhiêu phần?**
    → Schema DB đã có `language_code` dạng chuỗi (không hardcode CEFR), prompt nằm trong `prompts/<code>/`, cấu hình trình độ nằm trong `languages/<code>.yaml`. Chỉ cần thêm bộ file cấu hình/prompt/corpus mới và điều chỉnh tokenizer BM25 phù hợp ngôn ngữ đích.
