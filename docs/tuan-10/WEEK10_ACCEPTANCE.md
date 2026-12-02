# Bảng nghiệm thu Tuần 10 — Bài hôm nay, Chép chính tả, Từ vựng & Gói bài ngắn

- **Ngày nghiệm thu:** 2026-12-02
- **Tác giả / GVHD:** [ĐIỀN]
- **Ngân sách Gemini thật:** `56/60` lời gọi (`experiments/week10_llm_budget.json`, giãn nhịp ≥ 4,5 s, tách riêng Tuần 8 & Tuần 9).
- **Trạng thái corpus đóng băng Tuần 7:** `KHỚP manifest` (`scripts/eval_freeze.py --check`).

## 1. Bảng tiêu chí nghiệm thu

| Mục | Hạng mục | Trạng thái | Bằng chứng / Ghi chú |
|---|---|---|---|
| **D0** | Đăng ký trước (`docs/tuan-10/WEEK10_PREREGISTRATION.md`) & thiết kế (`docs/tuan-10/WEEK10_DESIGN.md`) | **ĐẠT** | Commit `b360fc8` trước mọi lời gọi Gemini thật |
| **A1** | Thẻ từ vựng NGSL + ví dụ Tatoeba + lặp lại ngắt quãng (`vocab_progress`, idempotent) | **ĐẠT** | `backend/app/services/week10.py`, `test_week10_backend.py` |
| **A2** | Chép chính tả (lọc an toàn trẻ em, chấm tất định, báo xấu ẩn ngay & ẩn toàn cục ≥ 2) | **ĐẠT** | `backend/app/learning/dictation.py`, 0/40 rò rỉ câu không an toàn |
| **A3** | Kế hoạch "Bài hôm nay" (`DailyPlan` thuần, 5–10 phút, 0 trùng, chống hoàn thành giả) | **ĐẠT** | `backend/app/learning/daily_plan.py`, 500/500 hồ sơ tổng hợp đạt |
| **A4** | Gói bài ngắn (`StoryPack` validator, quiz, phiếu in) | **ĐẠT** | `backend/app/learning/story_packs.py`, 4/4 gói trên đĩa đạt validator |
| **A5** | Tích hợp 5 bảng mới vào Export JSON & Delete tài khoản (cô lập người dùng) | **ĐẠT** | `backend/app/services/account.py`, `test_week10_backend.py` |
| **B1** | Nghĩa Việt cho 500–600 từ đầu NGSL (`vocab_glosses_vi.json`, `unreviewed`) | **ĐẠT** | `510/600` từ hợp lệ (85,0%, 20 lời gọi Gemini thật); phiếu duyệt 60 từ tại `docs/tuan-10/VOCAB_REVIEW.md` |
| **B2** | 12 gói bài ngắn (`StoryPack`, `AI soạn, chưa duyệt`) | **CHƯA ĐẠT ĐỦ 12/12** | Thực tế **4/12 gói** đạt kiểm tất định NGSL ≥ 90% & 60–100 từ (`pack-a2-02`, `pack-b1-01..03`, 36 lời gọi Gemini thật: 24 lượt đầu gặp cắt ngắn JSON do `max_output_tokens` + lỗi false-positive `"apple"`, 12 lượt sau đạt 4/12). Đã xóa 8 gói giả, không chỉnh tay âm thầm; phiếu duyệt tại `docs/tuan-10/PACKS_REVIEW.md` |
| **B3** | Cập nhật `data/extended/MANIFEST.json` & `docs/THIRD_PARTY_NOTICES.md` | **ĐẠT** | Hash SHA-256 đầy đủ, giữ nguyên hash corpus đóng băng Tuần 7 |
| **C1–C5** | Giao diện Bài hôm nay, Từ vựng, Chép chính tả, Gói bài ngắn + phiếu in, Khu vực phụ huynh | **ĐẠT (build & unit test)** | `node:test` 64/64, `vitest` 47/47, `tsc -b && vite build` sạch, `npm audit` 0 lỗ hổng |
| **D1** | Đánh giá tất định (0 LLM): 225 biến thể chính tả, 500 hồ sơ DailyPlan, 80 câu an toàn | **ĐẠT** | `experiments/week10_d1_metrics.json`: chính tả 100% (0% sai giả), DailyPlan 100%, an toàn 0/40 lọt |
| **D2** | Phiếu duyệt người thật (60 từ vựng, các gói bài ngắn, 60 câu chính tả) | **ĐẠT (chờ chủ dự án duyệt)** | `docs/tuan-10/VOCAB_REVIEW.md`, `docs/tuan-10/PACKS_REVIEW.md`, `docs/tuan-10/DICTATION_REVIEW.md` |
| **E** | 8 đột biến có chủ ý, kiểm thử đầy đủ, Alembic, quét bí mật | **ĐẠT** | 8/8 đột biến làm test ĐỎ, khôi phục khớp SHA-256; `alembic check` sạch; 0 bí mật |
| **E-ext** | `pip-audit` | **CHƯA KIỂM CHỨNG** | Chưa cài `pip-audit` trong `.venv` (không tự cài khi chưa xin phép) |
| **E-ui** | Trải nghiệm thực tế trên trình duyệt/thiết bị/máy in thật | **CHƯA KIỂM CHỨNG** | Xem mục 2 bên dưới để chủ dự án tự kiểm tra |

## 2. Danh mục chủ dự án cần tự kiểm tra trên thiết bị thật

- [ ] **Giọng đọc Web Speech (`speechSynthesis`)**: thử nút Nghe & Nghe chậm (0.7x) trên Chrome/Edge/Safari, kiểm tra có giọng tiếng Anh cục bộ hay không, và chế độ dự phòng không âm thanh khi tắt tiếng.
- [ ] **Màn hình nhỏ 360 px**: kiểm tra `TodayCard`, thẻ từ vựng (nút chạm ≥ 48 px), tab Chép chính tả và trang `/packs`.
- [ ] **In phiếu bài (`@media print`)**: mở `/packs/pack-a2-02/print` → Ctrl+P → kiểm tra bố cục 1–2 trang A4 sạch, không dính thanh điều hướng, không chữ bị cắt.
- [ ] **Duyệt nội dung trước khi mở cho trẻ em**: duyệt đủ `docs/tuan-10/VOCAB_REVIEW.md` (60 mẫu), `docs/tuan-10/PACKS_REVIEW.md` (4 gói hiện có), `docs/tuan-10/DICTATION_REVIEW.md` (60 câu mẫu).
- [ ] **Quyết định Khu vực phụ huynh**: xác nhận có giữ mục "Khu vực phụ huynh" trong `ProfilePage` cho đợt thử nghiệm hay bổ sung khóa PIN phụ huynh ở giai đoạn sau.
