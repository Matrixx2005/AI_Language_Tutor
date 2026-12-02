# Nhật ký kiểm tra — Tuần 8 — giao diện, nhân vật, đăng nhập 3D

Tách nguyên văn từ `docs/ENVIRONMENT_CHECK.md` (bản trước khi sắp xếp lại `docs/` theo tuần).

## Tuần 8 — UI: thanh dọc + nhân vật 2D nhẹ (2026-12-01)

### Claude đã chạy

- **Bước 0:**
  - Repo không có mã 3D/three (chưa từng cài), nên không có gì để gỡ.
  - Không tìm thấy banner của "bản vá DEPLOY_FREE", nên viết `DemoBanner` mới.
  - Dùng lại design tokens và `MascotSlot` 56 px của Tuần 7A.
- **Không** sửa backend (`git diff backend` rỗng), **không** thêm thư viện (`package.json` không đổi), **không** gọi Gemini, **không** sửa `.env`.
- **Làm hỏng code có chủ đích: 8/8 đột biến thật đều làm test đỏ.** Khôi phục xong, mã băm sha256 khớp bản gốc.

  | Đột biến | Test bắt được |
  |---|---|
  | Bỏ điều kiện reduced-motion | `mascot.test.ts` "chuyển động lặp chỉ bật khi…" |
  | Bỏ tạm dừng khi tab ẩn (phần logic) | như trên |
  | Bỏ lắng nghe `visibilitychange` (phần hook) | `mascot.test.tsx` "tab ẩn → dừng" |
  | Animate `box-shadow` trong keyframe | `static.test.ts` "CSS nhân vật chỉ animate transform/opacity" |
  | Hạ ngưỡng tương phản 4,5 → 3 | `tokens.test.ts` |
  | Bỏ ngưỡng máy yếu | `mascot.test.ts` "máy yếu…" |
  | Dùng `requestAnimationFrame` cho chớp mắt | `static.test.ts` "không dùng requestAnimationFrame…" |
  | Bỏ tô nền mục đang chọn (`current = false`) | `nav.test.tsx` "5 mục chính…" (sau khi bổ sung kiểm tra lớp `is-current`) |

  Có thêm một đột biến **tương đương**: bỏ `aria-current` không làm test đỏ, vì `NavLink` của react-router tự gắn `aria-current="page"`. Hành vi không đổi nên đây không phải lỗ hổng của bộ test.
- **Ba lỗi nằm trong chính test, đã sửa:**
  - Biểu thức chính quy cho đường dẫn bị mất dấu `\` do heredoc.
  - Quét `requestAnimationFrame` bắt nhầm chữ nằm trong chú thích.
  - Test chớp mắt giả định sai thời điểm; nay dùng đúng dãy của `blinkScheduler(42)`.
- **Kết quả:**
  - `npm test`: node:test **48/48**, vitest **33/33**.
  - Build sạch, không lỗi/cảnh báo TypeScript.
  - Bundle JS **360,56 kB → 380,20 kB** (gzip 112,67 → 118,55 kB); CSS 34,43 → 40,28 kB.
  - `/mascot-lab` **không** có trong bản build.
  - Quét secret: sạch.

### Chưa kiểm chứng (cần trình duyệt / thiết bị thật)

- FPS/CPU khi mở trang Bài tập 60 giây trên máy yếu.
- Thanh tab dưới đáy ở 360 px.
- Tab không bị kẹt.
- reduced-motion thật của hệ điều hành.
- Chuyển tab rồi quay lại.
- Nhân vật trông ra sao trên màn hình: chưa ai nhìn SVG thật; test chỉ kiểm cấu trúc và kích thước.

## Tuần 8 — UI: Trang đăng nhập / đăng ký 3D nhẹ (2026-12-01)

### Đã chạy

- **Bước 0 & cài gói (sau khi người dùng đồng ý):** `npm install --dry-run` → cài ghim `three@0.187.0`, `@react-three/fiber@9.8.2`, `@types/three@0.187.0` (0 lỗ hổng npm audit). Không cài `drei`.
  - Ghi nhận thiếu ở backend (không tự sửa backend): cookie `HttpOnly` + CSRF (A4) chưa có; cờ mã mời / `invite_code` (B3') chưa có.
- **Cảnh 3D (`LoginScene` + `turtleGeometry.ts`):**
  - Đo thực tế bằng mã: **4.512 tam giác** (≤ 6.000), **15 draw call** (≤ 15).
  - Sửa cấu hình `vite.config.ts` (`manualChunks` chỉ tách `three/`): xác nhận `dist/index.html` **không** có `modulepreload` cho `three`.
- **Làm hỏng code có chủ đích: 5/5 đột biến làm test đỏ**, khôi phục nguyên bản khớp SHA-256:
  1. Bỏ điều kiện máy yếu (`shouldUse3D`) → đỏ (`tests/mascot3d.test.ts`).
  2. Bỏ giới hạn góc nhìn (`clampGaze`) → đỏ (`tests/mascot3d.test.ts`).
  3. Bỏ `forceContextLoss` khi unmount (`disposeSceneResources`) → đỏ (`tests/mascot3d.test.ts`).
  4. Bỏ kiểm tra chuyển hướng nội bộ (`sanitizeRedirect`) → đỏ (`tests/auth.test.ts`).
  5. Ghi token vào `localStorage` trong `AuthPage.tsx` → đỏ (`tests/static.test.ts`).
- **Kết quả:**
  - `npm test`: `node:test` **59/59**, `vitest` **45/45** (6 file).
  - `npm run build`: sạch, 0 lỗi TypeScript.
  - Dung lượng chunk:
    - Chính `index-*.js`: **380,20 kB → 382,58 kB** (gzip **118,55 → 120,02 kB**).
    - `AuthPage-*.js`: **19,18 kB** (gzip **7,14 kB**).
    - `LoginScene-*.js` (tải động): **185,52 kB** (gzip **59,13 kB**).
    - `three-*.js` (tách riêng, chỉ tải cùng `LoginScene`): **752,31 kB** (gzip **192,69 kB**).
    - CSS `index-*.css`: **40,28 kB → 43,39 kB** (gzip **9,28 kB**).
  - Quét secret trong `frontend/src/`: 0 khớp.

### Chưa kiểm chứng (cần trình duyệt / thiết bị thật)

- FPS và CPU trang đăng nhập 60 giây trên máy yếu và điện thoại thật.
- Đăng nhập xong không còn WebGL context (kiểm trong DevTools).
- `prefers-reduced-motion` ra 2D tĩnh.
- Màn hình 360 px và bàn phím ảo không che nút/ô nhập.
- Trình quản lý mật khẩu tự điền và lưu được; Tab không bị kẹt.
- `Set-Cookie` qua rewrite Vercel → tunnel (và backend hiện chưa dùng cookie HttpOnly).
- Trang "Máy chủ demo đang tắt, thử lại sau" khi tắt tunnel thật.
