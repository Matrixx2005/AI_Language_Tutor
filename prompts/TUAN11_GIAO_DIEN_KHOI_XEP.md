# TUẦN 11 – GIAO DIỆN "KHỐI XẾP ĐỒ CHƠI" + CHỌN BẠN ĐỒNG HÀNH

(Dán nguyên văn cho Claude Code. Đính kèm file `Buddy.tsx` mà leader gửi cùng; đặt vào `frontend/src/components/buddy/Buddy.tsx`.)

## 0. Quy tắc bắt buộc (như các tuần trước)
- Chỉ `git commit`, KHÔNG push. KHÔNG đọc/sửa `.env`.
- Hỏi phép trước khi `npm install` hay tải gì về. Không gọi Gemini trong tuần này (ngân sách LLM = 0).
- Không đụng: frozen config, test split, corpus, prompt tutor, eval. Việc này chỉ là giao diện + 3 trường hồ sơ.
- Nhãn trung thực: cái gì chưa kiểm chứng bằng trình duyệt thật thì ghi "CHƯA KIỂM CHỨNG".
- Báo cáo cuối 7 mục như mọi tuần, kèm ≥8 lần cố ý làm hỏng (mutation) → test đỏ → khôi phục bằng `cmp`.
- Tuyệt đối KHÔNG dùng tên, logo, hình người nhựa hay nhân vật của hãng nào (kể cả LEGO). Chỉ dùng kiểu "khối xếp đồ chơi" chung. Ba nhân vật là nhân vật gốc: **Bé Mèo** (khủng long), **Rùa Bảo** (rùa), **Thỏ Bông** (thỏ).

## 1. Mục tiêu
1. Đổi toàn bộ giao diện sang phong cách khối xếp đồ chơi cho trẻ em (tươi, bo tròn, núm nổi, chữ to).
2. Cho người dùng tự chọn bạn đồng hành: nhân vật (3) × màu (6) × tên, lưu vào hồ sơ, hiện khắp app.
3. Bỏ cảnh 3D ở trang đăng nhập (quyết định mới): thay bằng nhân vật SVG 2D. Mọi trang đều 2D.

## 2. Design tokens (đặt trong `frontend/src/styles/tokens.css` hoặc Tailwind theme; một nguồn duy nhất)
Màu:
- Nền kem `#FFF3DC`, trời `#BFE3FF`, đế cỏ `#2E9F4B`, chữ `#2B2A33`, chữ phụ `#5B5866`.
- Xanh lá chính `#17803A` (bóng `#0E5A28`), xanh dương `#2E8CFF` (bóng `#1B54B8`), cam `#FFA024` (bóng `#C47410`), vàng `#FFC800` (bóng `#C79A00`), đỏ `#F0483E` (bóng `#B72E26`), xám khối chưa mở `#D9D5CB` (bóng `#A8A398`), cảnh báo demo `#FFE08A`.
- Màu từng mục sidebar: Học xanh lá, Bài tập cam nhạt `#FFE3BF`, Ôn tập xanh nhạt `#CFE2FF`, Tiến bộ vàng nhạt `#FFF0B0`, Lỗi của tôi hồng nhạt `#FFD6DC`.
Hình khối:
- Mọi nút, thẻ, ô nhập: bo góc 14–24 px; "bóng khối" = `box-shadow: 0 6px 0 <màu bóng>` (đổ xuống, không mờ). Khi bấm: `translateY(3px)` và bóng giảm còn 3px.
- "Núm" trang trí (studs): một lớp `.studs` dùng `radial-gradient` lặp, cao 12px, đặt trên mép thẻ lớn. Không dùng ảnh.
- Cỡ chữ: thân ≥17px, nút ≥20px, tiêu đề 28–54px. Vùng bấm ≥48px.
- Phông Baloo 2 (tiêu đề, nút) và Nunito (thân). **Tự lưu trong dự án** bằng `@fontsource/baloo-2` và `@fontsource/nunito` (hỏi phép trước khi cài). Cấm tải từ Google Fonts để giữ CSP hiện tại (`style-src`, `font-src 'self'`). Chỉ nhúng các độ đậm 600/700/800.
- Tương phản chữ ≥ 4,5:1. Không dựa vào màu một mình để phân biệt trạng thái (khối đã học có dấu tích, đang học có nhãn "Bắt đầu!", chưa mở có ổ khóa).

## 3. Các thành phần dùng chung (`frontend/src/components/ui/`)
`BrickButton` (variants: green, blue, orange, yellow, red, soft), `BrickCard` (có `studs` tùy chọn), `BrickInput` (nhãn hiện luôn, không dùng placeholder thay nhãn), `BrickBadge`, `ProgressBar` (thanh vàng trong rãnh kem), `SpeechBubble`, `DemoNotice`. Mọi nút là `<button>`/`<a>` thật, có `:focus-visible` viền đậm 4px. Có Vitest cho từng thành phần (render, aria, phím Enter/Space).

## 4. Nhân vật
- Dùng `Buddy.tsx` đã có (3 nhân vật, `BUDDY_PALETTE` 6 màu). Không vẽ lại. Có thể tách thành file riêng nếu quá dài nhưng không đổi hình.
- Chuyển động: chỉ CSS `transform` (thở: scale 1→1.02/1.03, chu kỳ 3,4s). Một vòng lặp duy nhất. Tắt khi `prefers-reduced-motion`, tab ẩn (`visibilitychange`), ngoài màn hình (IntersectionObserver). Không dùng JS vẽ lại mỗi khung hình.
- Xóa cảnh 3D đăng nhập: gỡ `three`/react-three nếu không còn nơi nào dùng (HỎI PHÉP trước khi gỡ package; nếu còn dùng thì giữ package nhưng không import ở trang đăng nhập). Cập nhật `KNOWN_RISKS.md` và tài liệu liên quan.

## 5. Màn hình cần làm (theo mockup)
**5.1 Đăng nhập / Đăng ký** (`AuthPage`): nền trời + mây (div bo tròn), đế cỏ có núm, hai tháp khối màu hai bên (trang trí, `aria-hidden`). Bên trái: nhân vật đã chọn (mặc định Bé Mèo cam) vẫy chào + bong bóng "Chào bạn nhỏ! Mình là <tên>. Cùng xếp từng khối tiếng Anh nào!". Bên phải: một thẻ trắng lớn có núm: hai nút tab "Đăng nhập" / "Tạo tài khoản", tiêu đề "Vào lớp học thôi!", ô Email, ô Mật khẩu + nút "Hiện/Ẩn" (đổi `type`, `aria-pressed`), nút to "Vào học". Giữ nguyên toàn bộ luồng cookie HttpOnly + CSRF + mã mời hiện có; chỉ đổi giao diện. Hộp vàng "Bản demo: đừng nhập thông tin cá nhân…" luôn hiện. Màn hẹp (<720px): xếp dọc, nhân vật thu nhỏ phía trên.
**5.2 Khung ứng dụng**: sidebar dọc rộng 232px (Học, Bài tập, Ôn tập có huy hiệu số thẻ đến hạn, Tiến bộ, Lỗi của tôi) + khu "Minh/Xem thêm" dưới cùng (lấy từ hồ sơ). Dưới 900px: sidebar thành thanh dưới 5 nút, chữ vẫn hiện. Mục đang mở có `aria-current="page"`.
**5.3 Trang Học** (`LearnPage`): thanh trên (chuỗi ngày, mục tiêu hôm nay x/y); khối xanh dương "Bài hôm nay" (dùng DailyPlan Tuần 10: 4 ô tiến độ, nút "Học tiếp", nhân vật nhỏ); "Đường xếp khối của mình" = các chủ điểm thành bậc thang khối (xanh lá đã xong có dấu tích, cam đang học có bong bóng "Bắt đầu!", xám chưa mở có ổ khóa); cột phải: Mục tiêu hôm nay, Thẻ ôn đến hạn + nút "Ôn ngay". Dữ liệu lấy từ API có sẵn, KHÔNG bịa số.
**5.4 Màn "Chọn bạn đồng hành"** (`/buddy`, cũng hiện sau đăng ký lần đầu và trong Hồ sơ): sân khấu bên trái (nhân vật lớn, bong bóng "Mình là <tên>!"); bên phải 3 bước: (1) chọn bạn (3 thẻ có ảnh nhỏ đúng màu đang chọn), (2) chọn màu (6 nút vuông, `aria-label` tên màu, `aria-pressed`), (3) đặt tên (≤14 ký tự); nút "Ngẫu nhiên" và "Chọn bạn này". Chọn xong → lưu và về trang Học.
**5.5 Các trang còn lại** (Chat, Bài tập, Ôn tập, Tiến bộ, Lỗi, Hồ sơ, Phụ huynh nếu có): áp thành phần dùng chung + tokens, giữ nguyên chức năng. Chat: bong bóng tutor có ảnh nhỏ của bạn đồng hành; không đổi logic gửi/nhận, trích dẫn, bộ lọc.

## 6. Backend (nhỏ, có migration)
- Thêm vào hồ sơ người dùng 3 trường: `buddy_kind` (enum `dino|turtle|bunny`, mặc định `dino`), `buddy_color` (enum `cam|xanh_la|xanh_duong|hong|tim|vang`, mặc định `cam`), `buddy_name` (≤14 ký tự, mặc định theo nhân vật). Alembic migration có `downgrade`; kiểm tra upgrade → downgrade → upgrade trên DB thử.
- `PATCH /me/buddy` (cookie + CSRF như các route hiện có): Pydantic `extra=forbid`, enum chặt, `buddy_name`: cắt khoảng trắng, 1–14 ký tự, loại ký tự điều khiển, chạy qua bộ lọc PII/an toàn sẵn có (`redact_pii_checked`); nếu bị chặn trả 422 với thông báo tiếng Việt thân thiện, không lưu. Giới hạn tần suất 20 lần/giờ/người dùng.
- `GET /me` trả thêm 3 trường. Tên bạn đồng hành KHÔNG được đưa vào prompt gửi LLM (tránh rò thông tin); chỉ dùng để hiển thị.
- Test pytest: mặc định, giá trị hợp lệ, enum sai (422), tên quá dài, tên chứa số điện thoại/email (bị chặn), thiếu CSRF (403), người A không sửa được của người B, rate limit.

## 7. Hiệu năng, an toàn, truy cập
- CSP giữ nguyên (không thêm nguồn ngoài). `grep` chứng minh không còn `fonts.googleapis`/`fonts.gstatic` trong `frontend/`.
- Kích thước bundle trang đăng nhập không tăng so với trước (ghi số trước/sau; sau khi gỡ 3D phải giảm).
- Bàn phím: Tab đi hết mọi nút theo thứ tự hợp lý; không bẫy phím; Esc không làm gì lạ.
- 360px, 768px, 1280px: không tràn ngang, không chữ bị cắt.
- `prefers-reduced-motion`: không còn chuyển động nào ngoài chuyển màu tức thời.

## 8. Kiểm thử bắt buộc
- Vitest: các thành phần UI; `Buddy` render đủ 3×6 kiểu, có `role="img"` + `aria-label`; trang chọn bạn (chọn, đổi màu, tên rỗng/quá dài, ngẫu nhiên); AuthPage (tab, hiện/ẩn mật khẩu, lỗi hiển thị, không lộ mật khẩu vào DOM `value` log).
- Pytest cho phần 6. `npm run build`, `tsc --noEmit`, lint phải sạch. Báo số test thật trước/sau.
- Mutation (≥8): bỏ `extra=forbid`, bỏ kiểm CSRF trên PATCH, bỏ lọc PII tên, bỏ giới hạn 14 ký tự, đảo thứ tự enum, bỏ `aria-pressed`, bỏ `aria-current`, bỏ điều kiện `prefers-reduced-motion`. Mỗi lần: test phải đỏ rồi khôi phục bằng `cmp`.
- Danh sách kiểm tay (ghi "CHƯA KIỂM CHỨNG" cho mục nào chưa chạy trên trình duyệt thật): 360px, bàn phím, giảm chuyển động, đăng ký → chọn bạn → vào trang Học, in thử trang Học.

## 9. Tài liệu & commit
- Cập nhật `docs/` (một trang `UI_GUIDE.md`: tokens, thành phần, cách thêm nhân vật/màu), `KNOWN_RISKS.md` (xóa rủi ro 3D, thêm rủi ro: tên bạn đồng hành là chữ tự do của trẻ → đã lọc PII, vẫn cần phụ huynh xem; phông tự lưu).
- Commit nhỏ, theo lớp: tokens+phông → thành phần → Buddy → migration+API → AuthPage → khung+Học → các trang còn lại → tài liệu. Không push.

## 10. Báo cáo cuối (7 mục)
1) Đã làm (liệt kê file). 2) Chưa làm / lệch so với prompt (nói thẳng). 3) Số test/build thật. 4) Mutation đã chạy. 5) Mục CHƯA KIỂM CHỨNG. 6) Rủi ro mới. 7) Việc cần người làm (duyệt giao diện bằng mắt, thử trên điện thoại thật, phụ huynh xem tên bạn đồng hành).
