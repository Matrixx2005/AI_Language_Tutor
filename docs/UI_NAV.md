# Cấu trúc điều hướng (Tuần 8 UI)

Bố cục thanh dọc bên trái kiểu ứng dụng học cho trẻ em. Màu, chữ và nhân vật đều là của dự án; không sao chép giao diện của ứng dụng nào.

```
┌──────────────────────── banner "Bản demo — đừng nhập thông tin cá nhân" ────────────────────────┐
│ Thanh dọc    │ Thanh trên: 🔥 chuỗi ngày · 🎯 n/mục tiêu bài · [Tiếng Việt ▾]                     │
│  Học (chat)  ├────────────────────────────────────────────────────────────┬─────────────────────┤
│  Bài tập     │                                                            │ Cột phải (≥ 1100px) │
│  Ôn tập ●12  │   Nội dung trang (một hành động chính, chữ lớn, nút ≥ 48px) │ Mục tiêu hôm nay    │
│  Tiến bộ     │                                                            │ Thẻ ôn đến hạn      │
│  Lỗi của tôi │                                                            │ Bài nên làm tiếp    │
│  … Xem thêm  │                                                            │                     │
│  « Thu gọn   │                                                            │                     │
└──────────────┴────────────────────────────────────────────────────────────┴─────────────────────┘
< 768 px: không có thanh dọc; 5 mục chính thành thanh tab dưới đáy; "Xem thêm" chuyển lên thanh trên.
```

## Mục chính (tối đa 5) — `src/lib/nav.ts`

| Nhãn | Đường dẫn | Màu tính năng | Ghi chú |
|---|---|---|---|
| Học | `/chat` | xanh lá | Học cùng gia sư AI |
| Bài tập | `/learn` | cam | Trang "Bài tập hôm nay" (Tuần 7A gọi là "Học hôm nay") |
| Ôn tập | `/review` | xanh lam | Chấm đỏ = số thẻ đến hạn ("9+" khi > 9) |
| Tiến bộ | `/dashboard` | trung tính ấm | |
| Lỗi của tôi | `/errors` | cam | |

**Xem thêm** (cuối thanh dọc; trên màn hẹp nằm ở thanh trên): Hồ sơ, Kiểm tra đầu vào, Xuất dữ liệu, Xóa tài khoản, Đăng xuất.
- **Xuất dữ liệu:** gom từ các API GET có sẵn (hồ sơ, tiến bộ, lịch sử bài làm, tổng hợp lỗi, các cuộc trò chuyện) thành tệp JSON tải về máy. Không có endpoint mới.
- **Xóa tài khoản:** trang `/account/delete` gọi `POST /api/v1/account/delete` (yêu cầu nhập lại mật khẩu và đánh dấu xác nhận; sai mật khẩu trả 403 không tự đăng xuất; thành công xóa phiên và chuyển về `/login`).

## Hành vi

- **Rộng ≥ 768 px:** thanh dọc gồm icon 44 px + nhãn. Nút "Thu gọn" chỉ để lại icon (tên nằm ở `aria-label`/`title`). Lựa chọn được nhớ trong `localStorage`; mọi truy cập bọc try/catch nên vẫn chạy khi bị chặn.
- **Hẹp < 768 px:** thanh tab cố định dưới đáy, 5 mục, cao 56 px. Nội dung được chừa đệm dưới nên không bị che. Nhân vật luôn nằm trong luồng trang, không ghim đè lên nội dung.
- **Cột phải ≥ 1100 px:** mục tiêu hôm nay, số thẻ ôn đến hạn, "Bài nên làm tiếp".
  - Lấy từ `/dashboard` và `/exercises/next` sẵn có.
  - `/next` **chỉ** được gọi khi cột phải đang hiện.
- **Thanh trên:** chuỗi ngày, mục tiêu hôm nay, chọn ngôn ngữ giao diện. Hiện chỉ có Tiếng Việt; English hiển thị "sắp có" và bị khóa. Không có nút mạng xã hội, không quảng cáo.
- **Trợ năng:**
  - Mỗi bố cục có đúng **một** `<nav aria-label="Điều hướng chính">`; mục đang chọn có `aria-current="page"` và được tô nền theo màu tính năng.
  - Vùng chạm ≥ 48 px. Có link "Bỏ qua điều hướng".
  - "Xem thêm" là nút `aria-expanded`, đóng bằng Esc hoặc bấm ra ngoài; không bẫy Tab.
- **Nút viên thuốc** (`.pill-button`, `.feature-button`): bóng đáy **tĩnh** (`box-shadow: 0 4px 0`). Khi nhấn chỉ dịch `transform` 3 px; không filter/blur.
- **Banner demo:** banner của "bản vá DEPLOY_FREE" **không có** trong repo, nên Tuần 8 thêm `DemoBanner` mới: `"Bản demo – đừng nhập thông tin cá nhân; gói miễn phí của Gemini có thể dùng dữ liệu."` kèm liên kết nội bộ tới `/privacy` (Chính sách riêng tư). Banner hiện ở mọi trang, nằm trên cùng và không che thanh dọc.
- **Trang mặc định sau đăng nhập:** vẫn là `/learn` (Bài tập), như Tuần 7A.

## Luồng đăng nhập / tạo tài khoản (chưa đăng nhập — Tuần 8 UI)

- **Tuyến đường:** `/login` và `/register` cùng dùng trang `AuthPage` (chunk riêng `AuthPage-*.js`), hai tab `role="tablist"` ("Đăng nhập" / "Tạo tài khoản"), chuyển bằng mũi tên trái/phải và nhớ tab theo `?mode=login|register`.
- **Bố cục:** nền sáng ấm (`--base-page`), nền khung trái là họa tiết SVG tĩnh, canvas 3D trong suốt, không WebGL ở các trang sau đăng nhập, không nút mạng xã hội hay liên kết ngoài (chỉ có liên kết nội bộ `/privacy`).
  - Màn rộng (≥ 768 px): 2 cột — trái là khung giới thiệu có **Rùa Bảo 3D** (`LoginScene`, tải động qua `React.lazy` + `Suspense`, tự rơi về 2D tĩnh `MascotStatic` khi máy yếu/tắt 3D/giảm chuyển động) + bong bóng thoại HTML phủ lên + nút **"Tắt nhân vật 3D / Bật nhân vật 3D"**; phải là thẻ form to rõ.
  - Màn < 768 px: 1 cột — nhân vật phía trên form (thiết bị cảm ứng < 768 px mặc định dùng 2D tĩnh), nút chính dính đáy (`.auth-sticky-submit`) không che ô nhập. Form dùng được ngay không chờ 3D tải.
- **Chuyển hướng sau đăng nhập:** `ProtectedRoute` gắn `?next=<path>` nội bộ. `sanitizeRedirect` chỉ chấp nhận đường dẫn nội bộ cùng nguồn; từ chối `//evil.com`, `https://…`, `/\…`, `javascript:…`, hoặc trỏ ngược về `/login`/`/register`. Rời trang đăng nhập sẽ unmount và giải phóng toàn bộ WebGL context.
- **Mã mời & máy chủ tắt:** đọc cấu hình công khai qua `/health` và `/system/status`. Nếu máy chủ tắt → hiện màn hình "Máy chủ demo đang tắt, thử lại sau" + nút "Thử lại". Ô Mã mời chỉ hiện khi cờ chế độ mã mời bật (backend hiện chưa có cờ này nên mặc định ẩn).
- **Trang tĩnh `/privacy`:** tóm tắt `docs/PRIVACY_NOTES.md`, xem được cả khi chưa đăng nhập.
