# Hướng dẫn Giao diện "Khối xếp đồ chơi" (Tuần 11)

Tài liệu mô tả hệ thống design tokens, thư viện thành phần dùng chung và cách mở rộng nhân vật/màu cho bạn đồng hành trong `frontend/`.

> **Nguyên tắc thương hiệu:** Chỉ dùng phong cách "khối xếp đồ chơi" chung (bo góc, bóng khối, núm tròn). Tuyệt đối không dùng tên, logo hay hình người nhựa của bất kỳ hãng thương mại nào. Ba nhân vật đều là nhân vật gốc của dự án: **Bé Mèo** (`dino`), **Rùa Bảo** (`turtle`), **Thỏ Bông** (`bunny`).

## 1. Design Tokens (một nguồn duy nhất)

- **Nguồn sự thật:** [`frontend/src/styles/tokens.ts`](../frontend/src/styles/tokens.ts) và [`frontend/src/styles/tokens.css`](../frontend/src/styles/tokens.css) (được kiểm tra khớp tự động + tương phản WCAG AA ≥ 4,5:1 bởi `frontend/tests/tokens.test.ts`).
- **Bảng màu nền & chữ:**
  - Nền kem `#FFF3DC`, trời `#BFE3FF`, đế cỏ `#2E9F4B`, chữ chính `#2B2A33`, chữ phụ `#5B5866`.
  - Màu khối: Xanh lá `#17803A` (bóng `#0E5A28`), Xanh dương `#2E8CFF` (bóng `#1B54B8`), Cam `#FFA024` (bóng `#C47410`), Vàng `#FFC800` (bóng `#C79A00`), Đỏ `#F0483E` (bóng `#B72E26`), Xám chưa mở `#D9D5CB` (bóng `#A8A398`), Cảnh báo demo `#FFE08A`.
  - Màu thanh điều hướng: Học (xanh lá), Bài tập (`#FFE3BF`), Ôn tập (`#CFE2FF`), Tiến bộ (`#FFF0B0`), Lỗi của tôi (`#FFD6DC`).
- **Hình khối & chuyển động:**
  - Bo góc `14–24 px`, bóng khối `0 6px 0 <màu bóng>` (đổ xuống, không mờ; nhấn xuống `translateY(3px)`).
  - Lớp `.studs` dùng `radial-gradient` thuần CSS (cao `12px`, không dùng ảnh).
  - Vùng chạm ≥ `48px`, viền `:focus-visible` đậm `4px`.
- **Phông chữ tự lưu (CSP `font-src 'self'`):**
  - `@fontsource/baloo-2` (tiêu đề, nút) và `@fontsource/nunito` (văn bản thân), chỉ import độ đậm `600/700/800` trong `frontend/src/main.tsx`. Không tải Google Fonts.

## 2. Thành phần dùng chung (`frontend/src/components/ui/index.tsx`)

| Thành phần | Mô tả ngắn |
|---|---|
| `BrickButton` | Nút khối xếp 6 màu (`green`, `blue`, `orange`, `yellow`, `red`, `soft`), `<button>` thật, hỗ trợ `aria-pressed`, bóng 6px → 3px khi bấm |
| `BrickCard` | Thẻ bo tròn `22px`, bóng khối `6px`, tùy chọn `studs` hiển thị thanh núm trên mép |
| `BrickInput` | Ô nhập luôn gắn `<label htmlFor>` hiện rõ (không thay nhãn bằng placeholder), hỗ trợ `error` (`role="alert"`, `aria-invalid`) và `hint` |
| `BrickBadge` | Nhãn bo tròn viền `2px` theo 6 biến thể màu |
| `ProgressBar` | Thanh tiến độ vàng trong rãnh kem, đủ `role="progressbar"` và `aria-value*` |
| `SpeechBubble` | Bong bóng lời thoại cho bạn đồng hành, tùy chọn `live` (`aria-live="polite"`) |
| `DemoNotice` | Hộp vàng cảnh báo bản demo (`role="note"`), chỉ đặt ở trang Đăng nhập/Đăng ký (không dùng banner dính phía trên khung ứng dụng; trang Hồ sơ có dòng ghi chú + liên kết Chính sách riêng tư) |

## 3. Cách thêm nhân vật hoặc màu mới cho Bạn đồng hành

1. **Thêm màu mới:**
   - Thêm khóa màu (chữ thường, gạch dưới) và 4 sắc độ `{ label, c, d, l, e }` vào `BUDDY_PALETTE` trong [`frontend/src/components/buddy/Buddy.tsx`](../frontend/src/components/buddy/Buddy.tsx).
   - Cập nhật `BuddyColor` trong `frontend/src/types.ts`, `backend/app/schemas/profile.py` (`BUDDY_COLORS` & `BuddyColor`), và tạo migration Alembic cập nhật `CheckConstraint("buddy_color_valid")` trên bảng `learner_profiles`.
2. **Thêm nhân vật mới:**
   - Thêm loại mới vào `BuddyKind`, `BUDDY_DEFAULT_NAME`, `BUDDY_LABEL` và nhánh `<g>` SVG trong `Buddy.tsx`.
   - Cập nhật `BUDDY_KINDS` + `BUDDY_DEFAULT_NAMES` ở backend (`schemas/profile.py`) và tạo migration Alembic cập nhật `CheckConstraint("buddy_kind_valid")`.
   - Bổ sung kiểm thử vào `frontend/tests/components/buddy.test.tsx` và `backend/tests/test_buddy_week11.py`.

## 4. Chuyển động & Hiệu năng

- Toàn bộ ứng dụng (kể cả trang đăng nhập) chạy **100% 2D SVG**; đã gỡ hoàn toàn `three` và `@react-three/fiber`.
- `AnimatedBuddy` chỉ dùng **1 vòng lặp CSS `transform`** duy nhất (`buddy-breathe`, chu kỳ `3,4s`), tự động dừng khi `prefers-reduced-motion: reduce`, tùy chọn "Giảm chuyển động", tab ẩn (`visibilitychange`), hoặc ngoài khung nhìn (`IntersectionObserver`).
