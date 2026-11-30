"""Ôn tập hôm nay (Tuần 6A): bài đến hạn từ GET /review/due, nộp bằng ĐÚNG API bài tập (không có đường chấm thứ hai)."""
import streamlit as st

from api import ApiError
from logic import EXERCISE_TYPE_LABELS, exercise_types_allowed
from ui import client, is_public, plain, require_login, show_error

st.title("Ôn tập hôm nay")
require_login()
api = client()
try:
    summary = api.review_summary()
    due = api.review_due()
    provider = api.system_status().get("llm_provider")
except ApiError as error:
    show_error(error, "review")
    st.stop()

allowed = exercise_types_allowed(is_public(), provider)
due = [d for d in due if d["exercise_type"] in allowed]
done = st.session_state.setdefault("review_done", [])
last = st.session_state.get("review_last")
st.caption(f"Đến hạn hôm nay: {summary['due_today']} · ngày mai: {summary['due_tomorrow']} · tối đa {summary['daily_cap']} bài/ngày")
st.progress(len(done) / max(1, len(done) + len(due)), text=f"Phiên này: đã ôn {len(done)} bài")

if last:  # kết quả bài vừa nộp (giữ qua rerun)
    if last.get("grading_status") == "graded":
        if last["is_correct"]:
            st.success("Đúng — bài lên hộp ôn tiếp theo (giãn khoảng cách).")
        else:
            st.error("Chưa đúng — bài quay về hộp 1, sẽ gặp lại ngày mai.")
        for a in (last.get("solution") or {}).get("correct_answers", []):
            plain(f"Đáp án: {a}")
    if st.button("Bài tiếp theo"):
        st.session_state.pop("review_last", None)
        st.rerun()
    st.stop()

if not due:
    st.success("Hết bài đến hạn hôm nay. 🎉")
    st.stop()

ex = due[0]
st.subheader(f"{EXERCISE_TYPE_LABELS.get(ex['exercise_type'], ex['exercise_type'])} · {ex['topic']}")
if ex.get("reason"):
    st.caption(f"Vì sao có bài này? {ex['reason']['message']}")
p = ex["prompt"]
if ex["exercise_type"] == "mcq":
    plain(p["question"])
    answer = st.radio("Chọn đáp án", p["options"], index=None, key=f"rv_{ex['exercise_id']}") or ""
else:
    plain(p.get("sentence") or " / ".join(p.get("tokens") or []) or p.get("source_vi", ""))
    answer = st.text_input("Câu trả lời", key=f"rv_{ex['exercise_id']}")
if st.button("Nộp", disabled=not answer.strip()):
    try:
        st.session_state["review_last"] = api.submit_exercise(ex["exercise_id"], answer)
        done.append(ex["exercise_id"])
        st.rerun()
    except ApiError as error:
        show_error(error, "review")
