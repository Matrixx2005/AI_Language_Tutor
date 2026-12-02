# Nhật ký kiểm tra — Tuần 10 — Bài hôm nay, chép chính tả, từ vựng

Tách nguyên văn từ `docs/ENVIRONMENT_CHECK.md` (bản trước khi sắp xếp lại `docs/` theo tuần).

## Tuần 10 — Bài hôm nay, Chép chính tả, Từ vựng & Gói bài ngắn (2026-12-02)

- **Kiểm thử tự động trên Docker thật (`postgres` + `qdrant` healthy):**
  - Toàn bộ `pytest backend/tests`: **784 passed, 8 skipped, 0 failed** (sau khi cập nhật `test_extended_corpus_week9.py` chấp nhận `len(manifest["sources"]) >= 2` cho 2 nguồn mở rộng mới của Tuần 10).
  - 8 đột biến có chủ ý trên `dictation.py`, `daily_plan.py`, `story_packs.py`, `services/week10.py`, `account.py`: **8/8 đỏ (`KILLED`)**, khôi phục nguyên bản khớp SHA-256, chạy lại xanh hoàn toàn.
  - Frontend: `node:test` **64/64 passed**, `vitest` **47/47 passed** (7/7 file), `tsc -b && vite build` sạch, `npm audit --audit-level=moderate` **0 vulnerabilities**.
  - `alembic heads` & `alembic check` trên `ai_language_tutor` và `ai_language_tutor_test`: `d5b9e3f28a03 (head)`, `No new upgrade operations detected.`
  - `scripts/eval_freeze.py --check`: `KHỚP manifest` (exit 0).
  - Quét bí mật toàn repo (`git ls-files`): `SECRET_HITS: []`.
- **Ngân sách Gemini thật Tuần 10:** `56/60` lời gọi (`experiments/week10_llm_budget.json`, giãn nhịp ≥ 4,5 s, tách riêng Tuần 8 & Tuần 9): 20 lời gọi B1 (`510/600` từ NGSL hợp lệ, 85,0%) + 36 lời gọi B2 (`4/12` StoryPack vượt kiểm tất định NGSL ≥ 90%, đã xóa 8 gói giả).
- **Đánh giá tất định D1 (0 LLM):** `experiments/week10_d1_metrics.json` — chính tả 225/225 (100%, 0/125 sai giả), DailyPlan 500/500 (100% đúng ngân sách, 0 trùng lặp, 60/60 cold-start hợp lệ), bộ lọc an toàn trẻ em 0/40 rò rỉ câu xấu & 40/40 câu an toàn đạt.
- **Chưa kiểm chứng:** `pip-audit` (chưa cài trong `.venv`), giọng đọc Web Speech / màn hình 360 px / in `@media print` trên trình duyệt và thiết bị thật (xem `docs/WEEK10_ACCEPTANCE.md`).
