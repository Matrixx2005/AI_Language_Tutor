"""AI Language Tutor — Streamlit test console (Tuần 5A).

Chạy: streamlit run streamlit_app/app.py --server.address 127.0.0.1 --server.port 8501
Lớp mỏng: mọi nghiệp vụ qua REST API (streamlit_app/api.py); riêng Retrieval Lab import backend/app/retrieval.
Cổng mã truy cập (STREAMLIT_ACCESS_CODE) chặn MỌI trang; STREAMLIT_PUBLIC_MODE=true ẩn cấu hình và chặn Gemini.
STREAMLIT_WEB_URL (tùy chọn): link web học đầy đủ (React), hiện nút ở thanh bên.
"""
import streamlit as st

from logic import access_code_required, check_access_code, public_mode, web_url

st.set_page_config(page_title="AI Language Tutor — Console", page_icon="📘", layout="wide")


def access_gate() -> None:
    """Chặn toàn app cho đến khi nhập đúng mã (so sánh hằng thời gian). Mã không bao giờ nằm trong mã nguồn."""
    if not access_code_required() or st.session_state.get("access_ok"):
        return
    st.title("AI Language Tutor — Console")
    st.write("Ứng dụng đang ở chế độ chia sẻ. Nhập mã truy cập để tiếp tục.")
    with st.form("access"):
        code = st.text_input("Mã truy cập", type="password")
        if st.form_submit_button("Vào"):
            if check_access_code(code):
                st.session_state["access_ok"] = True
                st.rerun()
            st.error("Mã truy cập không đúng.")
    st.stop()


# Các trang nằm ở views/ (KHÔNG phải pages/): thư mục pages/ khiến Streamlit tự tạo menu và đường dẫn riêng cho từng
# file (vd. /tai_khoan) chạy thẳng trang, VƯỢT cổng mã truy cập. Mọi trang chỉ được mở qua st.navigation sau cổng.
access_gate()

pages = [
    st.Page("views/1_tai_khoan.py", title="Tài khoản", icon="👤", default=True),
    st.Page("views/2_chat.py", title="Chat", icon="💬"),
    st.Page("views/3_placement.py", title="Kiểm tra đầu vào", icon="📝"),
    st.Page("views/4_retrieval_lab.py", title="Retrieval Lab", icon="🔎"),
    st.Page("views/5_thi_nghiem.py", title="Thí nghiệm", icon="📊"),
    st.Page("views/6_corpus.py", title="Corpus", icon="📚"),
    st.Page("views/8_bai_tap.py", title="Bài tập", icon="✏️"),
    st.Page("views/9_loi_cua_toi.py", title="Lỗi của tôi", icon="📉"),
    st.Page("views/10_duyet_bai_tap.py", title="Duyệt bài tập", icon="✅"),
    st.Page("views/14_de_luyen.py", title="Đề luyện", icon="🗂️"),
    st.Page("views/11_chat_luong_bai_tap.py", title="Chất lượng bài tập", icon="🧪"),
    st.Page("views/12_dashboard.py", title="Dashboard", icon="🏠"),
    st.Page("views/13_on_tap.py", title="Ôn tập hôm nay", icon="🔁"),
    st.Page("views/7_he_thong.py", title="Hệ thống", icon="⚙️"),
]
with st.sidebar:
    # Web học đầy đủ (React: Học, Bài hôm nay, lượt 5 bài, Khám phá…) — bảng điều khiển này chỉ là công cụ thử API.
    full_web = web_url()
    if full_web:
        st.link_button("🌐 Mở web học đầy đủ", full_web, width="stretch")
        st.caption("Web học đầy đủ có trang Học, Bài hôm nay, lượt 5 bài và Khám phá. Đăng ký ở đó cần mã mời.")
    if public_mode():
        st.caption("Chế độ công khai: chỉ cho phép LLM giả lập (fake); cấu hình bị ẩn.")
    st.caption("Đã đăng nhập" if st.session_state.get("token") else "Chưa đăng nhập")
st.navigation(pages).run()
