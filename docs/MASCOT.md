# Nhân vật Rùa Bảo — quy tắc chuyển động nhẹ (Tuần 8 UI)

**Rùa Bảo** (tên tạm) là gia sư, thiết kế **nguyên bản** của dự án: rùa con, mai màu hổ phách, da xanh lá nhạt, khăn quàng xanh lam, má hồng. Nhân vật không mô phỏng nhân vật hay thương hiệu nào có sẵn.

## Thành phần

| File | Vai trò |
|---|---|
| `src/components/mascot/MascotFigure.tsx` | SVG tĩnh, viewBox 120×120, < 6 KB mỗi biểu cảm (có test). Chia nhóm: `.m-root` (phản ứng), `.m-body` (thân, mai, tay, chân — thở), `.m-head`, `.m-eyes` (chớp mắt) |
| `src/components/mascot/mascot.css` | Keyframes. **Chỉ `transform`/`opacity`** (test quét file) |
| `src/components/mascot/MascotSprite.tsx` | Gắn lớp CSS theo trạng thái; chớp mắt bằng `setTimeout`; `MascotBoundary` (error boundary); `MascotStatic` (hình tĩnh dự phòng) |
| `src/hooks/useMotionGate.ts` | Quyết định có chuyển động không, dựa trên **sự kiện** của trình duyệt (không vòng lặp) |
| `src/lib/mascot.ts` | Hàm thuần: `directMascot` (MascotDirector), `loopMotionAllowed`, `reactionAllowed`, `isLowEndDevice`, `blinkScheduler` (mulberry32, có hạt giống) |
| `src/components/MascotSlot.tsx` | Khung 56 px của Tuần 7A; `character` bật nhân vật, kèm bong bóng thoại tùy chọn |

## Biểu cảm và sự kiện (MascotDirector)

| Sự kiện | Biểu cảm | Phản ứng một lần | Bong bóng |
|---|---|---|---|
| `thinking` (đang gửi/chấm) | think | gật nhẹ 500 ms | "Để mình xem nào…" |
| `answer_correct` | happy | nhảy 600 ms | "Giỏi lắm!" |
| `answer_wrong` | oops (thân thiện, không trừng phạt) | nghiêng 600 ms | "Suýt đúng rồi, mình xem lại nhé!" |
| `level_up` | happy | nhảy | "Bạn tiến bộ rồi đó!" |
| `review_due` | idle | — | "Có n bài cần ôn hôm nay." (khi n > 0) |
| `idle_long` (60 giây không tương tác) | sleepy | — | — |
| `auth_focus_password` (focus ô mật khẩu) | cover_eyes (hai tay che mắt) | — (đổi tức thì, không lặp) | "Mình che mắt đây, bạn cứ nhập nhé!" |
| `auth_error` (lỗi đăng nhập/đăng ký) | oops (thân thiện) | nghiêng 600 ms | "Ôi, mình kiểm tra lại thông tin nhé!" |
| `auth_success` (đăng nhập thành công) | happy | nhảy 600 ms (≤ 700 ms rồi chuyển trang) | "Chào mừng bạn vào học!" |
| `auth_idle` (60 giây không tương tác ở trang đăng nhập) | sleepy | — | "Mình chờ bạn ở đây nhé…" |

Biểu cảm đổi bằng cách hiện phần tử khác (mắt, miệng, tay). **Không** animate hình dạng (`path d`).

## Quy tắc chuyển động

1. **Chỉ một chuyển động lặp:** thở (`scale 1 → 1,03`, chu kỳ 4 s, `cubic-bezier(0.45,0,0.55,1)`) cộng chớp mắt.
2. **Chớp mắt:** mỗi 3–6 s, khoảng chờ do `blinkScheduler(hạt giống)` sinh ra (tất định, test được). Mỗi lần chớp kéo dài 400 ms. Dùng `setTimeout`, **không** `requestAnimationFrame`.
3. **Phản ứng theo sự kiện:** chạy đúng 1 lần, 500–600 ms, easing mềm, rồi về trạng thái nghỉ.
4. **Chỉ animate `transform` và `opacity`.**
   - Không animate width/height/filter/box-shadow/path.
   - `will-change: transform` chỉ đặt trên 3 nhóm (`.m-root`, `.m-body`, `.m-eyes`) và **chỉ khi** đang được phép chuyển động.
5. **Tự tắt chuyển động lặp** (chỉ còn hình tĩnh, biểu cảm đổi tức thì) khi có một trong các điều kiện:
   - hệ điều hành bật `prefers-reduced-motion`;
   - tab bị ẩn (`visibilitychange`);
   - nhân vật ra ngoài khung nhìn (`IntersectionObserver`);
   - người dùng bật **Hồ sơ → Giảm chuyển động** (lưu `localStorage`);
   - máy yếu: `hardwareConcurrency ≤ 2` hoặc `deviceMemory ≤ 2`.

   Phản ứng một lần cũng tắt khi giảm chuyển động hoặc máy yếu.
6. **Mỗi màn hình chỉ một nhân vật:**

   | Trang | Vị trí |
   |---|---|
   | Bài tập (`/learn`) | Ở đầu trang (kèm bong bóng) khi đang làm bài; **chuyển xuống** màn kết quả khi đã nộp — đầu trang lúc đó chỉ còn biểu tượng |
   | Ôn tập (`/review`) | Trên màn kết quả |
   | Học — gia sư (`/chat`) | Góc đầu khung chat (nghĩ khi đang gửi) |
   | Tiến bộ (`/dashboard`) | Đầu trang (nhắc bài ôn hoặc chúc mừng khi có đề xuất lên cấp) |
   | Đăng nhập / Tạo tài khoản (`/login`, `/register`) | Cảnh 3D nhẹ `LoginScene` (hoặc 2D tĩnh `MascotStatic` khi máy yếu/giảm chuyển động/tắt 3D), có `MascotBoundary` |

## Kiến trúc 3D nhẹ ở trang chưa đăng nhập (`LoginScene`)

**Nguyên tắc cốt lõi:** 3D **chỉ** tồn tại ở trang chưa đăng nhập (`/login`, `/register`). Sau khi đăng nhập thành công hoặc rời trang, `LoginScene` unmount và gọi `disposeSceneResources(scene, renderer)` để giải phóng toàn bộ geometry, material, renderer và `forceContextLoss()` — **không còn WebGL context nào**. Mã sau đăng nhập không import `three` hay `@react-three/*` (có test tĩnh kiểm tra).

### Ngân sách thực tế (đo từ `turtleGeometry.ts` + Vite build)

| Hạng mục | Ngân sách | Thực tế |
|---|---|---|
| Số tam giác | ≤ 6.000 | **4.512** |
| Số draw call | ≤ 15 | **15** (15 mesh dùng hình khối cơ bản, không shadow map, bóng giả bằng đĩa mờ) |
| DPR / FPS | ≤ 1,25 / ~30 FPS | `dpr ≤ 1,25`, `frameloop="demand"`, điều tiết ~30 FPS |
| Chunk `three` | Tách riêng, không preload | `three-*.js` **752,31 kB** (gzip 192,69 kB), `LoginScene-*.js` **185,52 kB** (gzip 59,13 kB); `index.html` không preload `three` |

### Quyết định 3D hay 2D (`shouldUse3D` — chạy TRƯỚC khi tải động `three`)
Dùng **2D tĩnh (`MascotStatic`)** và không tải `three` khi có bất kỳ điều kiện nào:
- `VITE_ENABLE_3D=false`;
- `prefers-reduced-motion` hoặc cờ "Giảm chuyển động";
- người dùng bấm nút **"Tắt nhân vật 3D"** (`localStorage` bọc `try/catch`);
- không hỗ trợ WebGL hoặc rơi về 2D trong phiên (`webglcontextlost` / FPS thấp);
- máy yếu (`hardwareConcurrency ≤ 2` hoặc `deviceMemory ≤ 2`);
- thiết bị cảm ứng màn nhỏ (`(pointer: coarse)` và rộng `< 768 px`).

### Bộ điều tiết hiệu năng & tiết kiệm tài nguyên
- Tạm dừng vòng vẽ khi tab ẩn, ngoài khung nhìn, đang gõ form liên tục, hoặc rảnh > 3 giây (chỉ thức dậy khi có sự kiện).
- Hạ bậc có độ trễ (≥ 2 mẫu FPS thấp liên tiếp + thời gian trễ 2 s): `dpr 1,25` → `dpr 1,0` → tắt nhìn theo con trỏ (`±20°` ngang, `±10°` dọc) → `15 FPS` → rơi về 2D tĩnh.
- Nếu sau này thuê họa sĩ làm tệp `.glb`, xem yêu cầu tại [`docs/MASCOT_ARTIST_BRIEF.md`](MASCOT_ARTIST_BRIEF.md).

7. **Ẩn nhân vật:** Hồ sơ → "Ẩn nhân vật Rùa Bảo" (có ghi nhớ) thì chỉ còn biểu tượng tĩnh 56 px như Tuần 7A.
8. **Không làm hỏng trang:** mọi lỗi của nhân vật bị `MascotBoundary` chặn và thay bằng biểu tượng.

## Thêm biểu cảm hoặc nhân vật mới

1. Thêm biểu cảm vào `Expression` (`lib/mascot.ts`) và vẽ phần tử tương ứng trong `MascotFigure`, giữ < 6 KB.
2. Thêm sự kiện vào `directMascot` và test trong `tests/mascot.test.ts`.
3. Màu mới đặt ở `MASCOT` (`styles/tokens.ts`) + `tokens.css`. Nếu có chữ thì thêm cặp tương phản vào `CONTRAST_PAIRS`.
4. Keyframe mới **chỉ** được dùng `transform`/`opacity`, thời lượng 400–700 ms, không lặp vô hạn; `tests/static.test.ts` sẽ kiểm.
5. Xem thử ở `/mascot-lab` (chỉ chạy khi `npm run dev`; bản build không có trang này):
   - chọn biểu cảm, kích hoạt sự kiện;
   - ép giảm chuyển động, xem hình tĩnh;
   - đếm animation CSS đang chạy (`document.getAnimations`, cập nhật mỗi giây);
   - xem bảng tương phản token.
