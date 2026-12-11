# Thông báo bản quyền bên thứ ba (Third-Party Notices)

Dự án sử dụng các thư viện mã nguồn mở và tài nguyên sau (không bao gồm dữ liệu bên thứ ba không rõ bản quyền):

| Thành phần | Giấy phép | Mục đích sử dụng |
|---|---|---|
| **FastAPI**, **Pydantic**, **Starlette**, **Uvicorn** | MIT / BSD | Backend REST API |
| **SQLAlchemy**, **Alembic**, **psycopg** | MIT / LGPL-3.0 | ORM và quản lý migration PostgreSQL |
| **PostgreSQL 18** (`postgres:18-alpine`) | PostgreSQL License | Cơ sở dữ liệu quan hệ |
| **Qdrant** (`qdrant/qdrant:v1.20.2`, `qdrant-client`) | Apache-2.0 | Cơ sở dữ liệu vector cho RAG |
| **BAAI/bge-m3** (`sentence-transformers`, `PyTorch`) | MIT / Apache-2.0 / BSD-3 | Mô hình nhúng đa ngôn ngữ chạy trên CPU |
| **rank-bm25** | Apache-2.0 | Truy xuất thưa BM25 |
| **Google GenAI SDK** (`google-genai`) & Gemini API | Apache-2.0 / Điều khoản dịch vụ Google | Nhà cung cấp LLM (chỉ dùng khi bật `LLM_PROVIDER=gemini`) |
| **React 19**, **React Router**, **Vite**, **Tailwind CSS**, **Lucide React** | MIT / ISC | Giao diện người học |
| **Three.js** (`0.187.0`), **@react-three/fiber** (`9.8.2`) | MIT | Cảnh 3D nhẹ cho Rùa Bảo ở trang chưa đăng nhập |
| **Streamlit**, **Pandas** | Apache-2.0 / BSD-3 | Bảng điều khiển thí nghiệm nội bộ |
| **CEFR-J Grammar Profile** (Tono Laboratory, TUFS) | Miễn phí, yêu cầu trích dẫn nguồn | Chỉ tải cục bộ (không commit vào Git) cho `scripts/coverage_audit.py` |
| **Nội dung ngữ pháp `grammar_lessons_v1.json`** | CC BY 4.0 | Biên soạn mới cho dự án (corpus đóng băng Tuần 7) |
| **NGSL 1.2** (`data/extended/ngsl_1_2.json`, Browne, Culligan & Phillips) | **CC BY-SA 4.0** | Danh sách 2.808 từ cốt lõi để gán mức A1–B1 và hỗ trợ chế độ `vocab` (Tuần 9) |
| **Tatoeba EN–VI** (`data/extended/tatoeba_en_vi.json`, qua ManyThings, không audio) | **CC BY 2.0 FR** | 5.629 câu song ngữ Anh–Việt đã lọc cho ví dụ `vocab`, chép chính tả và bài tập nháp chưa duyệt (Tuần 9–10) |
| **Nghĩa Việt NGSL & Gói bài ngắn (Tuần 10)** (`data/extended/vocab_glosses_vi.json`, `data/extended/packs/*.json`) | **CC BY-SA 4.0** | Nội dung do AI soạn trên cơ sở NGSL 1.2, gắn nhãn `AI soạn, chưa duyệt` (chờ chủ dự án duyệt) |
| **Chủ đề từ vựng trẻ em (Tuần 12)** (`data/extended/kids_topics_v1.json`) | **CC BY 4.0** | 8 chủ đề cơ bản tự biên soạn (≤ 60 từ/chủ đề), kèm 12 hình SVG khối xếp vẽ tay, mặc định `unreviewed` |
| **Nhân vật Rùa Bảo (2D SVG & 3D mã nguồn)** | MIT (nguyên bản của dự án) | Không sao chép hay mô phỏng thương hiệu/nhân vật có sẵn |

## Lưu ý về giấy phép kho mở rộng (`data/extended/`) và tác động tới `LICENSE`

- **Mã nguồn dự án** (`backend/`, `frontend/`, `scripts/`) giữ nguyên giấy phép **MIT** trong [`LICENSE`](../LICENSE).
- **Thư mục `data/extended/`** (chứa dữ liệu phái sinh kết hợp NGSL 1.2 CC BY-SA 4.0 và Tatoeba CC BY 2.0 FR) được phát hành theo **CC BY-SA 4.0** (ShareAlike — chủ dự án đã chấp nhận điều kiện BY-SA). Mọi bản phân phối lại `data/extended/` phải giữ ghi công tác giả gốc và cùng giấy phép CC BY-SA 4.0.
- Dự án **KHÔNG** sử dụng W&I+LOCNESS cho sản phẩm.

## Ghi công Tatoeba (Tuần 13 – Lượt 7)

Câu lấy từ [Tatoeba](https://tatoeba.org) qua gói Anki của [ManyThings](https://www.manythings.org/anki/), giấy phép [CC BY 2.0 FR](https://creativecommons.org/licenses/by/2.0/fr/).

- **Tác giả:** mã câu và tên tác giả của cả 5.629 cặp câu (385 tác giả) ở `data/extended/tatoeba_attribution.json`, lấy từ đúng file gốc có sha256 ghi trong `MANIFEST.json`. Tạo lại bằng `scripts/build_tatoeba_attribution.py --raw <vie-eng.zip>`.
- **Phần đã thay đổi:** lọc câu, gán mức A1–B1; 150 câu ở `data/review/` được dùng để sinh bài tập (xáo trộn từ, khoét từ, thêm dạng rút gọn/đầy đủ).

**Chủ dự án còn cần xem trước khi phát hành công khai:** giao diện mới ghi "nguồn: Tatoeba", chưa dẫn giấy phép hay danh sách tác giả; và việc phát hành cả `data/extended/` theo CC BY-SA 4.0 có phù hợp với phần CC BY 2.0 FR hay không. Đây không phải tư vấn pháp lý.
