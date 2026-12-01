# Yêu cầu mỹ thuật 3D — Nhân vật Rùa Bảo (nếu sau này thuê họa sĩ)

Tài liệu này dùng khi dự án muốn thay mô hình 3D dựng bằng mã hiện tại (`src/components/mascot3d/turtleGeometry.ts`) bằng một tệp `.glb` do họa sĩ thiết kế.

## 1. Nhân vật và tính nguyên bản
- **Một nhân vật duy nhất:** **Rùa Bảo** — rùa con hoạt hình thân thiện cho người học tiếng Anh, mai hổ phách (`#d9a24e`), da xanh lá nhạt (`#8fcf9f`), bụng kem ấm (`#f6e7c1`), khăn quàng xanh lam (`#3f7fc7`), kính tròn gọng tối (`#8a5a1c`).
- **Tuyệt đối nguyên bản:** không sao chép hay mô phỏng hình dáng, tỷ lệ, bảng màu hoặc tên của bất kỳ nhân vật/thương hiệu nào đã có.

## 2. Ngân sách kỹ thuật (nhẹ cho web & máy yếu)
- Định dạng giao nộp: `.glb` (glTF 2.0 nhị phân), nén Draco/Meshopt nếu cần, kích thước tệp mục tiêu **≤ 300 KB**.
- Đa giác: **≤ 6.000 tam giác** (khuyến nghị 2.000–4.000 tam giác, thấp poly sạch).
- Vật liệu & draw call: **≤ 15 draw call** (khuyến nghị 1–3 vật liệu phẳng/toon hoặc 1 bảng màu palette texture ≤ 512×512). Không dùng normal/roughness/metallic map nặng, không cần bóng thời gian thực hay HDR.
- Khung xương (rig) gọn nhẹ (≤ 25 xương), đặt gốc tọa độ `(0, 0, 0)` ở đế chân, hướng mặt về trục `+Z`.

## 3. Danh sách clip hoạt hình bắt buộc
| Tên clip | Mô tả | Thời lượng | Lặp |
|---|---|---|---|
| `idle` | Thở nhẹ tự nhiên (thân phồng 2–3%) | ~4,0 s | Có (dịu nhẹ) |
| `wave` | Vẫy tay chào thân thiện khi mở trang | ≤ 1,2 s | Không (1 lần) |
| `blink` | Chớp mắt nhanh | ~0,2–0,4 s | Không (gọi theo lịch 3–6 s) |
| `hide-eyes` | Đưa hai tay che mắt khi nhập mật khẩu | ≤ 0,3 s | Không (giữ tư thế) |
| `cheer` | Nhảy mừng vui vẻ khi đăng nhập thành công | ≤ 0,6 s | Không (1 lần) |

*(Tùy chọn bổ sung: `shake` lắc đầu nhẹ ≤ 0,6 s khi lỗi, `sleepy` nghiêng đầu chậm khi rảnh 60 s.)*

## 4. Bản quyền và nguồn tài sản
- **Chuyển giao quyền sở hữu** hoặc cấp phép không độc quyền, vĩnh viễn, không giới hạn phạm vi cho dự án (có thể phát hành mã nguồn mở/đồ án).
- Mọi tài sản bên thứ ba (nếu dùng làm thành phần phụ) **chỉ chấp nhận** giấy phép **CC0** hoặc **CC BY** có ghi rõ nguồn và tác giả; ưu tiên 100% tự làm mới.
- Bàn giao kèm tệp nguồn (`.blend`) và danh sách nguồn/giấy phép (nếu có).
