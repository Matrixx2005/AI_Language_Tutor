"""Dashboard (Tuần 6A): chỉ dữ liệu của chính người dùng, đọc từ GET /dashboard (không tính toán lại ở đây)."""
import pandas as pd
import streamlit as st

from api import ApiError
from ui import client, require_login, show_error

st.title("Dashboard")
require_login()
api = client()
try:
    d = api.dashboard()
except ApiError as error:
    show_error(error, "dashboard")
    st.stop()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Chuỗi ngày học", f"{d['streak_days']} ngày")
c2.metric("Hôm nay", f"{d['done_today']}/{d['daily_goal']} bài")
c3.metric("Sao (lần làm đầu đúng)", d["stars"])
c4.metric("Đến hạn ôn hôm nay", d["review"]["due_today"])
st.progress(min(1.0, d["goal_progress"] or 0.0), text="Tiến độ mục tiêu ngày")

if d.get("level_suggestion"):
    s = d["level_suggestion"]
    st.success(f"Bạn có thể lên trình độ {s['to_level']} ({s['strong_topics']} chủ đề vững, {s['attempts']} bài). "
               f"Ngưỡng {s['status']}.")
    if st.button(f"Lên {s['to_level']}"):
        try:
            api.level_up()
            st.rerun()
        except ApiError as error:
            show_error(error, "dashboard")

st.subheader("Hoạt động 14 ngày")
st.bar_chart(pd.DataFrame(d["activity_14d"]).set_index("date")[["attempts", "correct"]])
if d["mastery"]:
    st.subheader("Mức thành thạo theo chủ đề")
    st.bar_chart(pd.DataFrame(d["mastery"]).set_index("title")["mastery"])
if d["top_errors"]:
    st.subheader("Lỗi hay gặp (30 ngày)")
    st.bar_chart(pd.DataFrame(d["top_errors"]).set_index("name_vi")["count"])
st.subheader("Độ chính xác (lần làm đầu)")
st.dataframe(pd.DataFrame([{"dạng bài": k, "tỷ lệ đúng": v} for k, v in d["accuracy_by_type"].items()]), hide_index=True, width="stretch")
st.subheader("10 lần làm gần nhất")
st.dataframe(pd.DataFrame([{"thời gian": a["created_at"][:16], "dạng": a["exercise_type"], "chủ đề": a["document_id"],
                            "kết quả": "chờ chấm" if a["grading_status"] != "graded" else ("đúng" if a["is_correct"] else "sai")}
                           for a in d["recent_attempts"]]), hide_index=True, width="stretch")
