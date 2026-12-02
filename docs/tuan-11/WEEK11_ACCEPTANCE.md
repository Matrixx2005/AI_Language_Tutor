# Bảng nghiệm thu Tuần 11 & 11B — Giao diện "Khối xếp đồ chơi" + Bạn đồng hành

- **Ngày nghiệm thu:** 2026-12-02
- **Ngân sách LLM:** `0` lời gọi Gemini.
- **Toàn vẹn Tuần 7:** `scripts/eval_freeze.py --check` → `KHỚP manifest`.

## 1. Bảng đối chiếu theo yêu cầu Tuần 11 & 11B

| Mục | Hạng mục | Trạng thái | Bằng chứng / Ghi chú |
|---|---|---|---|
| **11.1–2** | Tokens khối xếp (nền `#FFF3DC`, bóng 6 px, `.studs`, phông tự lưu Baloo 2 + Nunito 600/700/800, 0 Google Fonts, WCAG AA ≥ 4,5:1) | **Làm (ĐẠT)** | `frontend/src/styles/tokens.ts`, `tokens.css`, `main.tsx`; `node:test` 61/61 pass |
| **11.3** | Bộ thành phần dùng chung `ui/` (`BrickButton`, `BrickCard`, `BrickInput`, `BrickBadge`, `ProgressBar`, `SpeechBubble`, `DemoNotice`) + Vitest | **Làm (ĐẠT)** | `frontend/src/components/ui/index.tsx`, `ui_bricks.test.tsx` (4/4 pass) |
| **11.4** | Nhân vật `Buddy.tsx` (3 × 6 kiểu), chuyển động thở CSS duy nhất, tắt theo `lib/motion.ts`, gỡ hoàn toàn `three`/`@react-three/fiber` | **Làm (ĐẠT)** | `AnimatedBuddy.tsx`, `buddy.test.tsx` (3/3 pass); bundle AuthPage giảm **98,9%** (`959,69 kB` → `10,77 kB`) |
| **11.5.1** | `AuthPage` 2D khối xếp (trời, mây, cỏ có núm, tháp khối, Buddy, `BrickCard studs`, `DemoNotice`, giữ HttpOnly + CSRF + mã mời) | **Làm (ĐẠT)** | `AuthPage.tsx`, `auth.test.tsx` (10/10 pass) |
| **11.5.2** | Khung ứng dụng (sidebar 232 px, `< 900 px` thành thanh đáy 5 nút có chữ, `aria-current`) | **Làm (ĐẠT)** | `nav.ts`, `Navigation.tsx`, `AppLayout.tsx`, `nav.test.tsx` (7/7 pass) |
| **11.5.3** | `LearnPage` (TodayCard xanh dương 4 ô tiến độ, Đường xếp khối từ `mastery` thật, không bịa số) | **Làm (ĐẠT)** | `TodayCard.tsx`, `LearnPage.tsx`, `pages.test.tsx` (7/7 pass) |
| **11.5.4** | Màn Chọn bạn đồng hành (`/buddy`: 3 nhân vật × 6 màu × tên ≤ 14 ký tự, Ngẫu nhiên, lưu & về `/learn`) | **Làm (ĐẠT)** | `BuddyPickerPage.tsx`, `buddy_picker.test.tsx` (2/2 pass) |
| **11.5.5** | Các trang còn lại (`ChatPage`, `ProfilePage`, `PacksPage`, `PlacementPage`, `DictationPanel`, `VocabDeck`…) | **Làm (ĐẠT đồng bộ màu & Buddy)** | 0 màu cứng `[#hex]` trong `pages/` và `components/` (test tĩnh bắt tự động); ảnh Buddy trong bong bóng Chat & Hồ sơ |
| **11.6** | Backend `buddy_kind`/`buddy_color`/`buddy_name`, migration có `downgrade`, `GET /me`, `PATCH /me/buddy` (PII, CSRF, rate limit 20/h) | **Làm (ĐẠT)** | Migration `e6c1a9f04b12` (`upgrade → downgrade → upgrade` sạch), `test_buddy_week11.py` (5/5 pass) |
| **11B.A** | Bỏ `DemoBanner` phía trên, giữ `DemoNotice` ở Đăng nhập và thêm dòng + link Chính sách riêng tư cuối Hồ sơ | **Làm (ĐẠT)** | `Bars.tsx`, `AppLayout.tsx`, `ProfilePage.tsx`, `nav.test.tsx` |
| **11B.B** | Ẩn nội dung AI soạn sẵn chưa duyệt (`SHOW_UNREVIEWED_CONTENT=false`), xóa nhãn "chưa duyệt"/"AI soạn", rỗng thân thiện | **Làm (ĐẠT)** | `week10.py`, `exercises.py`, `test_week11b_unreviewed.py` (2/2 pass), `static.test.ts` (0 nhãn cấm) |
| **11B.C** | Xóa sạch `[#hex]`, hợp nhất luật tắt chuyển động (`lib/motion.ts`), bộ câu chữ `copy/vi.ts`, xóa file mascot cũ | **Làm (ĐẠT)** | 0 `[#hex]` còn sót; đã xóa toàn bộ `components/mascot/`, `useMotionGate.ts`, `MascotLabPage.tsx`, `mascot.test.tsx` sau khi được chủ dự án cho phép |

## 2. Danh mục CHƯA KIỂM CHỨNG (cần mở trình duyệt / thiết bị thật)

- [ ] **CHƯA KIỂM CHỨNG:** Kiểm tra bố cục trên màn hình 360 px, 768 px, 1280 px (không tràn ngang, không chữ bị cắt, khoảng trống phía trên gọn sau khi bỏ `DemoBanner`).
- [ ] **CHƯA KIỂM CHỨNG:** Điều hướng bàn phím `Tab` / `Shift+Tab` / `Enter` / `Space` / `Esc` trên trình duyệt thật (không bẫy phím).
- [ ] **CHƯA KIỂM CHỨNG:** Bật `prefers-reduced-motion` ở mức hệ điều hành và xác nhận không còn chuyển động nào ngoài đổi màu tức thời.
- [ ] **CHƯA KIỂM CHỨNG:** Luồng đầu-cuối trên trình duyệt thật: Đăng ký → Đăng nhập → Chọn bạn đồng hành (`/buddy`) → Trang Học (`/learn`).
- [ ] **CHƯA KIỂM CHỨNG:** In thử trang Học và phiếu bài gói ngắn (`Ctrl+P`).
