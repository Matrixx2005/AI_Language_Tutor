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
| **Nội dung ngữ pháp `grammar_lessons_v1.json`** | CC BY 4.0 | Biên soạn mới cho dự án |
| **Nhân vật Rùa Bảo (2D SVG & 3D mã nguồn)** | MIT (nguyên bản của dự án) | Không sao chép hay mô phỏng thương hiệu/nhân vật có sẵn |
