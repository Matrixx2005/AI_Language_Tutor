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
- **Xóa tài khoản:** máy chủ **chưa có** chức năng này (tuần này không sửa backend). Trang `/account/delete` nói rõ điều đó và hướng dẫn liên hệ người quản lý bản demo.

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
- **Banner demo:** banner của "bản vá DEPLOY_FREE" **không có** trong repo, nên Tuần 8 thêm `DemoBanner` mới. Banner hiện ở mọi trang, nằm trên cùng và không che thanh dọc.
- **Trang mặc định sau đăng nhập:** vẫn là `/learn` (Bài tập), như Tuần 7A.
