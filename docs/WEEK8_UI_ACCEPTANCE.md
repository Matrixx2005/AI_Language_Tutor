# Nghiệm thu Tuần 8 — Phần UI (thanh dọc + nhân vật 2D nhẹ)

Ngày lập: 2026-12-01.
- Tài liệu: `docs/UI_NAV.md`, `docs/MASCOT.md`.
- Nhật ký kiểm chứng: `docs/ENVIRONMENT_CHECK.md`, mục "Tuần 8 — UI".

Ý nghĩa trạng thái:
- **ĐẠT**: Claude đã chạy và có bằng chứng.
- **CHƯA ĐẠT**: đã kiểm và không đạt.
- **CHƯA KIỂM CHỨNG**: cần trình duyệt hoặc thiết bị thật.

| # | Tiêu chí | Trạng thái | Bằng chứng |
|---|---|---|---|
| 0 | Dùng lại tokens + MascotSlot; gỡ 3D nếu có; báo dung lượng chunk | **ĐẠT** | Repo không có three. Chunk JS 360,56 → 380,20 kB (gzip 112,67 → 118,55) |
| 1a | Thanh dọc 5 mục chính có icon + nhãn; mục phụ trong "Xem thêm" | **ĐẠT** | `nav.test.tsx`: đủ 5 nhãn, đúng thứ tự. "Xem thêm" chứa 5 mục phụ, các mục này không nằm trong thanh chính. Esc đóng menu |
| 1b | Thu gọn còn icon, nhớ lựa chọn (localStorage bọc try/catch) | **ĐẠT** | Test: thu gọn rồi mở lại trang vẫn thu gọn. localStorage bị chặn vẫn chạy |
| 1c | Dưới 768 px chuyển thành thanh tab dưới đáy; nhân vật không che nội dung | **ĐẠT** (bố cục thật **CHƯA KIỂM CHỨNG**) | Test ở 360 px: thanh tab 5 mục, không có thanh dọc. CSS chừa đệm đáy; nhân vật nằm trong luồng trang |
| 1d | Mục đang chọn tô màu tính năng; vùng chạm ≥ 48 px; `<nav>` + `aria-current`; không bẫy Tab | **ĐẠT** (Tab thật **CHƯA KIỂM CHỨNG**) | Test: `aria-current` và `is-current` chỉ ở đúng 1 mục. Mục thanh dọc cao 52 px, tab đáy 56 px. Không có focus trap |
| 1e | Thanh trên: chuỗi ngày, mục tiêu n/mục tiêu, chọn ngôn ngữ | **ĐẠT** | Có test. Chỉ dùng được Tiếng Việt; "English (sắp có)" bị khóa |
| 1f | Cột phải ≥ 1100 px dùng `/next` sẵn có, không thêm endpoint | **ĐẠT** | Test: hiện ở 1280 px; ở 1000 px không hiện và **không gọi `/next`** |
| 1g | Nút viên thuốc bóng đáy tĩnh, không filter/blur | **ĐẠT** | `static.test.ts` quét `tokens.css` |
| 1h | Mục phụ "Xuất dữ liệu", "Xóa tài khoản" | **ĐẠT một phần** | Xuất dữ liệu: gom từ các API GET sẵn có thành file JSON (hàm thuần, có test).<br>**Xóa tài khoản: máy chủ chưa hỗ trợ**, tuần này không được sửa backend. Trang `/account/delete` nói rõ điều này, không giả vờ đã xóa |
| 2a | Rùa Bảo: SVG < 6 KB, chia nhóm bộ phận, 5 biểu cảm | **ĐẠT** (thẩm mỹ **CHƯA KIỂM CHỨNG**) | Test: mỗi biểu cảm < 6 KB, đủ các nhóm `.m-root/.m-body/.m-head/.m-eyes` |
| 2b | Chỉ animate transform/opacity; will-change ≤ 3 nhóm; 400–700 ms; lặp duy nhất là thở + chớp mắt | **ĐẠT** | `static.test.ts` quét `mascot.css`: thuộc tính, thời lượng, đúng 1 animation `infinite` |
| 2c | Chớp mắt mỗi 3–6 s, ngẫu nhiên có hạt giống | **ĐẠT** | `blinkScheduler` tất định theo hạt giống (có test); test component theo đúng dãy của hạt giống 42 |
| 2d | Tự tắt chuyển động khi: reduced-motion, tab ẩn, ngoài khung nhìn, người dùng bật cờ, máy yếu | **ĐẠT** (thiết bị thật **CHƯA KIỂM CHỨNG**) | 6 test component + test hàm thuần cho đủ 5 điều kiện |
| 2e | Không WebGL, không requestAnimationFrame, không thêm thư viện | **ĐẠT** | `static.test.ts`; `package.json` không đổi |
| 2f | Chỉ MỘT nhân vật trên màn hình | **ĐẠT** | Trang Bài tập: nhân vật chuyển từ đầu trang xuống màn kết quả. Các trang khác đặt đúng một chỗ |
| 2g | MascotDirector xử lý mọi sự kiện | **ĐẠT** | `mascot.test.ts` |
| 2h | Nút ẩn nhân vật (nhớ lựa chọn), error boundary, hình tĩnh dự phòng | **ĐẠT** | Hồ sơ → "Ẩn nhân vật Rùa Bảo" (test). Có test cho boundary. Hình tĩnh: `MascotStatic` |
| 3a | Màu nhân vật đưa vào tokens, kiểm tương phản | **ĐẠT** | Thêm bộ màu `MASCOT`. 42 cặp màu đều đạt, gồm chữ trong bong bóng thoại; chữ "z" được tính là chữ lớn |
| 3b | Chữ lớn, nút ≥ 48 px | **ĐẠT** (cảm nhận thật **CHƯA KIỂM CHỨNG**) | Cỡ chữ gốc 17 px; mọi nút ≥ 48 px |
| 3c | Banner "bản demo" không che thanh dọc | **ĐẠT** | `DemoBanner` nằm trên khung chính (có test). Banner gốc của DEPLOY_FREE không có trong repo nên viết mới |
| 3d | `/mascot-lab` chỉ ở môi trường dev | **ĐẠT** | Chỉ đăng ký khi `import.meta.env.DEV`; không có trong `dist/` |
| 4 | Test, làm hỏng ≥ 4 chỗ, build, quét secret | **ĐẠT** | node:test 48, vitest 33. **8/8** đột biến thật làm test đỏ (thêm 1 đột biến tương đương, đã giải thích). Build sạch, quét secret sạch |

## Checklist cho bạn (trình duyệt / thiết bị thật)

1. **Máy yếu, mở trang 60 giây:** mở trang Bài tập, bật DevTools → Performance (giả lập CPU chậm 4×) hoặc xem Task Manager.
   - Rùa Bảo thở và chớp mắt không giật.
   - CPU của tab gần 0% khi không thao tác.
   - Ở `/mascot-lab`, số animation đang chạy chỉ 1–2.
2. **Màn hình 360 px** (DevTools → Responsive 360×740):
   - Thanh tab dưới đáy đủ 5 mục và không che nút "Nộp bài".
   - Mở được "Xem thêm" ở thanh trên.
   - Không có thanh cuộn ngang.
3. **Bàn phím:**
   - Tab đi qua thanh dọc rồi tới nội dung theo thứ tự hợp lý.
   - "Xem thêm" mở bằng Enter, đóng bằng Esc; Tab không bị kẹt.
4. **Giảm chuyển động:**
   - Bật "Reduce motion" của hệ điều hành → Rùa Bảo đứng yên.
   - Tắt cài đặt đó, bật Hồ sơ → "Giảm chuyển động" → Rùa Bảo cũng đứng yên.
5. **Chuyển tab rồi quay lại:** nhân vật dừng khi tab bị ẩn và chạy lại khi quay về (kiểm bằng DevTools → Rendering → Paint flashing).
6. **Nhìn nhân vật:**
   - Rùa Bảo có dễ thương không; các biểu cảm, nhất là oops và sleepy, có rõ không.
   - Màu mai và da có hợp với nền ấm không.
7. **Xuất dữ liệu:** vào Xem thêm → Xuất dữ liệu; tải được file JSON và file không chứa mật khẩu.

---

## Phần 2 — Trang Đăng nhập / Đăng ký có Rùa Bảo 3D nhẹ (chưa đăng nhập)

Ngày lập: 2026-12-01.
- Tài liệu: `docs/UI_NAV.md` (mục Luồng đăng nhập), `docs/MASCOT.md` (kiến trúc 3D/2D, ngân sách), `docs/MASCOT_ARTIST_BRIEF.md`.
- Nhật ký kiểm chứng: `docs/ENVIRONMENT_CHECK.md`, mục "Tuần 8 — UI: Trang đăng nhập / đăng ký 3D nhẹ".
- **Ghi chú Bước 0 (backend chưa có — không tự sửa backend):**
  - Cookie `HttpOnly` + CSRF (A4) chưa có ở backend; `frontend/src/api/client.ts` giữ nguyên cơ chế hiện hành (`sessionStorage`), còn mã trang đăng nhập không đọc/ghi storage cho mật khẩu/token và không log ra console.
  - Chế độ mã mời (B3') chưa có cờ trên `/system/status` và `RegisterRequest` chưa nhận `invite_code`; mặc định ẩn ô Mã mời và không gửi `invite_code`.

| # | Tiêu chí | Trạng thái | Bằng chứng |
|---|---|---|---|
| L1 | Bố cục 2 cột rộng (trái: 3D Rùa Bảo + bong bóng HTML + nút Tắt/Bật 3D; phải: form to rõ) / 1 cột < 768 px (cảm ứng nhỏ mặc định 2D tĩnh, nút dính đáy); form dùng được ngay; canvas `aria-hidden` | **ĐẠT** (360 px & bàn phím ảo **CHƯA KIỂM CHỨNG**) | `AuthPage.tsx`, `LoginScene.tsx`, `tokens.css` |
| L2 | Hai tab `role="tablist"` + `?mode=`; thanh độ mạnh mật khẩu theo đúng quy tắc backend; ô Mã mời theo cờ; banner demo + `/privacy`; lỗi không lộ email/mật khẩu; máy chủ tắt `/health`; chống gửi trùng; chuyển hướng chỉ nội bộ | **ĐẠT** (mã mời backend thật: **chưa có ở backend**; tắt tunnel thật **CHƯA KIỂM CHỨNG**) | `auth.test.ts`, `auth.test.tsx`, `PrivacyPage.tsx` |
| L3 | Quyết định 3D/2D (`shouldUse3D`) chạy TRƯỚC import động `three`: reduced-motion, "Tắt nhân vật 3D", không WebGL, máy yếu (≤ 2 nhân / ≤ 2 GB), cảm ứng < 768 px, `VITE_ENABLE_3D=false` | **ĐẠT** | `mascot3d.test.ts` (đủ mọi điều kiện) |
| L4 | Cảnh 3D `LoginScene`: 1 Canvas, `frameloop="demand"`, `dpr ≤ 1,25`, bóng giả, toon/flat, ≤ 6k tam giác, ≤ 15 draw call, ~30 FPS, thở/chớp mắt hạt giống/nhìn theo chuột `±20°`/`±10°`/vẫy/nhún/sự kiện form, tạm dừng khi ẩn/rảnh > 3 s, bộ điều tiết có độ trễ, `webglcontextlost` → 2D, `MascotBoundary` | **ĐẠT** (FPS/CPU 60 s trên máy yếu & điện thoại thật **CHƯA KIỂM CHỨNG**) | **4.512 tam giác**, **15 draw call** (`mascot3d.test.tsx`); `mascot3d.test.ts` (bộ điều tiết, kẹp góc nhìn, tư thế) |
| L5 | Dọn dẹp WebGL khi unmount (`dispose` geometry/material/renderer + `forceContextLoss`); mã sau đăng nhập không import `three`/`@react-three/*`; chunk `three` tách riêng, không preload | **ĐẠT** (kiểm WebGL context thật trên DevTools **CHƯA KIỂM CHỨNG**) | `mascot3d.test.ts`, `mascot3d.test.tsx`, `static.test.ts`; `dist/index.html` không preload `three` |
| L6 | Test, làm hỏng ≥ 5 chỗ, build sạch, quét secret, báo dung lượng chunk | **ĐẠT** | `node:test` **59/59**, `vitest` **45/45**; **5/5** đột biến đỏ; `index-*.js` **382,58 kB** (gzip 120,02 kB), `AuthPage-*.js` **19,18 kB** (gzip 7,14 kB), `LoginScene-*.js` **185,52 kB** (gzip 59,13 kB), `three-*.js` **752,31 kB** (gzip 192,69 kB); quét secret 0 |

### Checklist trình duyệt cho Trang đăng nhập / đăng ký 3D (CHƯA KIỂM CHỨNG)

1. **Máy yếu & điện thoại thật (60 giây):** mở `/login`, đo FPS và CPU trong DevTools → Performance / Task Manager; xác nhận tự nghỉ khi rảnh > 3 s và điện thoại cảm ứng < 768 px rơi về 2D tĩnh.
2. **Đăng nhập xong không còn WebGL context:** đăng nhập thành công → vào `/learn` → kiểm tra DevTools không còn WebGL context hoạt động.
3. **`prefers-reduced-motion`:** bật trên hệ điều hành → tải `/login` chỉ hiện Rùa Bảo 2D tĩnh, không tải chunk `three`.
4. **Màn hình 360 px & bàn phím ảo:** không cuộn ngang, nút chính dính đáy không che ô đang nhập.
5. **Trình quản lý mật khẩu & bàn phím:** tự điền `username` + `current-password`/`new-password`; Tab không bị kẹt; dùng được nút "Tắt nhân vật 3D / Bật nhân vật 3D" bằng phím.
6. **Cookie `Set-Cookie` qua rewrite Vercel → tunnel:** chưa kiểm chứng (và backend hiện chưa dùng cookie HttpOnly).
7. **Tắt tunnel / backend:** mở `/login` → thấy `"Máy chủ demo đang tắt, thử lại sau"`, bật lại và bấm `"Thử lại"` → hiện lại form.
