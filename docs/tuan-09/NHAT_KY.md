# Nhật ký kiểm tra — Tuần 9 — Gia sư phân tích sâu, kho mở rộng

Tách nguyên văn từ `docs/ENVIRONMENT_CHECK.md` (bản trước khi sắp xếp lại `docs/` theo tuần).

## Tuần 9 — Gia sư phân tích sâu & Kho mở rộng (2026-12-01)

- **Kiểm thử tự động đã chạy:**
  - Backend thuần (không cần DB/Docker): `pytest backend/tests/test_tutor_v2_week9.py backend/tests/test_extended_corpus_week9.py backend/tests/test_eval_tutor_v2_week9.py backend/tests/test_safety_week8.py backend/tests/test_week8_security.py backend/tests/test_smoke_prod.py` → **82 passed**.
  - Frontend: `node:test` **63/63 passed**, `vitest` **47/47 passed** (7/7 file), `npm run build` sạch, `npm audit` **0 vulnerabilities**.
  - `alembic heads`: 1 nhánh duy nhất `b91c4e2d7f01 (head)` (migration thêm cột `error_events.source`).
  - Quét secret toàn repo + lịch sử gần đây: `0` khớp.
  - 8 đột biến có chủ đích trên `tutor_v2.py` và `chat.py`: **8/8 đỏ**, khôi phục nguyên bản khớp SHA-256.
- **Kho mở rộng (`data/extended/`):** tải NGSL 1.2 (2.808 từ, CC BY-SA 4.0) và Tatoeba EN–VI (5.629 câu sau lọc, CC BY 2.0 FR; A1: 1.170, A2: 2.449, B1: 2.010; 60 bài tập nháp hợp lệ, tất cả `unreviewed`). Corpus đóng băng Tuần 7 giữ nguyên hash.
- **Đánh giá Gemini thật:** đã commit `docs/TUTOR_EVAL_PREREGISTRATION.md` (`f71ce1f`) trước khi gọi; chạy thử Gemini thật gặp 31/31 lượt `llm_rate_limited` / `llm_provider_error` (503) nên đã dừng sớm giữ 69/100 lượt còn lại (`experiments/week9_llm_budget.json`). Đường ống `fake` 80/80 chạy sạch.
- **Kiểm chứng bổ sung trên Docker thật (`postgres` + `qdrant` healthy, 2026-12-01 23:10):**
  - `alembic upgrade head` & `alembic check` trên cả 2 DB (`ai_language_tutor` và `ai_language_tutor_test`): `No new upgrade operations detected.` (`b91c4e2d7f01`).
  - `scripts/eval_freeze.py --check`: `KHỚP manifest` (exit 0).
  - Toàn bộ `pytest backend/tests` trên PostgreSQL thật: **765 passed, 8 skipped, 0 failed** (sau khi cố định canary theo `session_id` và giữ hợp đồng `/chat/rag-config`).
- **Chưa kiểm chứng:** `pip-audit` (chưa cài) và checklist trình duyệt thật.
