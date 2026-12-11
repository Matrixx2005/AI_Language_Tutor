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

## Ghi công Tatoeba: CẦN KIỂM (Tuần 13 – Lượt 6)

Câu lấy từ Tatoeba qua gói Anki của ManyThings, giấy phép CC BY 2.0 FR. Giấy phép này yêu cầu ghi tên tác giả, dẫn giấy phép và nêu rõ phần đã thay đổi. Bản gốc của ManyThings có cột ghi công từng câu (mã câu và tên thành viên Tatoeba).

**Hiện trạng:** dự án ghi công chung ở bảng trên nhưng **không lưu file gốc và không có tên tác giả từng câu**. Chưa thể khẳng định như vậy là đủ. Dữ liệu ở `data/review/` (150 câu) cùng tình trạng này. Phần đã thay đổi: lọc câu, sinh bài tập, thêm dạng rút gọn/đầy đủ của câu Anh.

**Việc chủ dự án cần làm trước khi phát hành công khai:**

1. Tải lại `https://www.manythings.org/anki/vie-eng.zip`, so sha256 với `raw_sha256` trong `data/extended/MANIFEST.json` (bản trên mạng có thể đã đổi).
2. Lấy cột ghi công, ghép theo câu Anh–Việt, lưu thành `data/extended/tatoeba_attribution.json`.
3. Xem lại việc phát hành cả `data/extended/` theo CC BY-SA 4.0 có phù hợp với phần CC BY 2.0 FR hay không.
