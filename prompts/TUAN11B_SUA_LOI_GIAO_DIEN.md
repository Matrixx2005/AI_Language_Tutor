# TUẦN 11B – VÁ GIAO DIỆN: BỎ BANNER CẢNH BÁO, ẨN NỘI DUNG AI CHƯA DUYỆT, ĐỒNG BỘ PHONG CÁCH

(Dán cho Claude Code. Nối tiếp Tuần 11 (Lớp 1–8). Không đụng backend ngoài mục B. Chỉ commit, không push; không đọc/sửa `.env`; hỏi phép trước khi cài/xóa package.)

## Quy tắc
- Báo cáo 7 mục như mọi tuần, có số test thật (`npm test`, `tsc -b`, `vite build`, pytest phần đã sửa). Thêm ≥ 6 lần cố ý làm hỏng → test đỏ → khôi phục bằng `cmp`.
- Cái gì chưa mở trình duyệt thật thì ghi "CHƯA KIỂM CHỨNG".

## A. Bỏ thanh cảnh báo phía trên
1. Xóa `DemoBanner` (`components/nav/Bars.tsx`), 2 chỗ gọi trong `AppLayout.tsx`, và CSS `.demo-banner` trong `tokens.css`. Sau khi xóa, khoảng trống phía trên khung phải gọn lại (kiểm 360/768/1280 px).
2. Lời nhắc riêng tư không mất hẳn: giữ `DemoNotice` ở trang đăng ký/đăng nhập và thêm một dòng nhỏ + liên kết "Chính sách riêng tư" ở cuối trang Hồ sơ. Không thêm banner mới.
3. Cập nhật test (`nav.test.tsx`, `pages.test.tsx`, `ui_bricks.test.tsx` nếu có kiểm banner) và `docs/UI_GUIDE.md`, `docs/KNOWN_RISKS.md` (ghi: banner đã bỏ theo quyết định của chủ dự án; cảnh báo còn ở đăng ký + Hồ sơ).

## B. Không hiển thị nội dung AI soạn chưa được duyệt
Hiện trạng đã kiểm: 510/510 nghĩa tiếng Việt NGSL, 4/4 gói truyện và các câu chép chính tả đều `unreviewed`, và giao diện đang hiện nhãn "AI soạn, chưa duyệt"/"(chưa duyệt)" (`VocabDeck.tsx`, `DictationPanel.tsx`, `PacksPage.tsx`, `week10.py` trả `label`).
1. **Backend** (`services/week10.py`): thêm cấu hình `SHOW_UNREVIEWED_CONTENT` (mặc định `false`, bật `true` chỉ ở máy dev/Streamlit duyệt). Khi `false`, các API từ vựng, chép chính tả, gói truyện chỉ trả mục `review_status == "approved"`; ví dụ Tatoeba `unreviewed` trong thẻ từ cũng bị ẩn. Không đổi dữ liệu nguồn.
2. **Frontend**: xóa mọi nhãn "AI soạn, chưa duyệt", "(chưa duyệt)", "Bản tự động"; không còn đoạn hiển thị `review_status`. Khi chưa có nội dung đã duyệt, hiện trạng thái rỗng thân thiện: "Phần này đang được chuẩn bị. Bạn quay lại sau nhé!" (không nhắc tới AI).
3. Hệ quả cần ghi rõ trong báo cáo: tới khi chủ dự án duyệt nội dung (phiếu duyệt có sẵn), Thẻ từ vựng, Chép chính tả và Gói bài ngắn sẽ trống ở bản người dùng. "Bài hôm nay" phải tự bỏ các bước không có nội dung, không báo lỗi, không hiện ô trống.
4. Tuần sau phần gia sư AI vẫn trả lời bằng LLM (đó là tính năng chứ không phải nội dung lưu sẵn); chỉ ẩn nội dung SOẠN SẴN chưa duyệt. Bài tập `unreviewed` đã không được phục vụ cho người học: viết test chứng minh điều này vẫn đúng.
5. Test: flag `false` → API không trả mục unreviewed (từ vựng, chép chính tả, packs, ví dụ); flag `true` → trả đủ; trang giao diện không còn chuỗi "chưa duyệt" (test quét toàn bộ `src/` không còn các chuỗi đó, ngoại trừ file tài liệu).

## C. Đồng bộ phong cách (lỗi Tuần 11 để sót)
Đã kiểm: chỉ AuthPage, LearnPage, TodayCard, BuddyPickerPage, ProfilePage dùng `Brick*`; các nơi còn lại vẫn dùng màu cứng kiểu cũ (số màu `[#xxxxxx]`): ChatPage 46, PlacementPage 27, PacksPage 15, ProfilePage 12, DictationPanel 11, VocabDeck 7, LearnPage 6, TodayCard 6, FormMessage 2, Loading 1. Một nửa app còn kiểu xanh-lục cũ, nửa kia khối xếp.
1. Chuyển ChatPage, PlacementPage, PacksPage, DictationPanel, VocabDeck, ExerciseRunner, ResultPanel, ErrorsPage, ReviewPage, DashboardPage, FormMessage, Loading, States sang `Brick*` + biến màu trong `tokens.css`. Không còn `[#hex]` trong `pages/` và `components/` (script kiểm trong test: grep thất bại nếu còn). Giữ nguyên logic.
2. Nhân vật cũ (`MascotSlot`, `components/mascot`, `mascot.css`, `useMotionGate`) vẫn còn dùng ở Chat/Dashboard/Errors/Review/Learn/ResultPanel, trùng với `Buddy` mới. Thay bằng `AnimatedBuddy` cỡ nhỏ theo hồ sơ người dùng; gộp luật tắt chuyển động về MỘT chỗ (`AnimatedBuddy`/`useMotionGate`, bỏ bản trùng); xóa mã nhân vật cũ không còn dùng (liệt kê file định xóa, hỏi phép trước, test không còn tham chiếu).
3. Mọi chuỗi hiển thị mới/được chạm vào lấy từ `frontend/src/copy/vi.ts` với giọng nhẹ nhàng ("chưa đúng", "thử lại nhé"); không "sai rồi".

## D. Việc còn thiếu của Tuần 11
1. Môi trường của leader không chạy được vitest (thiếu rollup bản Linux), nên số test Tuần 11 là CHƯA KIỂM CHỨNG độc lập. Chạy `npm test` đầy đủ trên máy Windows, dán số thật (pass/fail/skip) vào báo cáo; `tsc -b` và `vite build` kèm kích thước bundle trang đăng nhập trước/sau (so với commit trước Lớp 1).
2. Tạo `docs/tuan-11/WEEK11_ACCEPTANCE.md` (hiện thư mục chỉ có `NHAT_KY.md`): bảng nghiệm thu theo prompt Tuần 11 (mục 1–9), cột Làm/Chưa/Lệch, cột Bằng chứng, danh sách "CHƯA KIỂM CHỨNG" (360 px, bàn phím, giảm chuyển động, đăng ký → chọn bạn → Học, in trang Học).
3. Kiểm lại backend bạn đồng hành bằng test bổ sung nếu thiếu: người A không sửa được bạn của B (đã có?), tên bị lọc PII không được lưu một phần, `GET /me` luôn có đủ 3 trường sau migration cho tài khoản cũ (dữ liệu mặc định), downgrade → upgrade sạch.

## E. Báo cáo cuối (7 mục)
1) Đã làm; 2) Chưa làm/lệch; 3) Số test/build thật + bundle; 4) Mutation; 5) CHƯA KIỂM CHỨNG; 6) Rủi ro mới (Thẻ từ/Chép chính tả/Gói trống tới khi duyệt); 7) Việc cần người (duyệt nội dung để mở lại các phần ẩn; mở trình duyệt xem các trang đã đổi kiểu).
