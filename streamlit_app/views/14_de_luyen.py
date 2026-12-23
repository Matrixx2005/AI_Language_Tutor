"""Quản lý Đề luyện: tải Excel, xem, làm thử, sửa, duyệt, xuất bản, ẩn, tạo bản mới. Mọi kiểm tra nằm ở backend.
Chỉ mở khi có STREAMLIT_ACCESS_CODE, không ở chế độ công khai, và tài khoản là admin của backend."""
import streamlit as st

from api import ApiError
from logic import EXAM_ACTIONS, EXAM_STATUS_LABELS, EXAM_TYPE_LABELS, admin_page_enabled, exam_row_errors
from ui import client, is_public, plain, require_login, show_error

LEVELS = ["A1", "A2", "B1"]
MINUTES_HELP = "Có số phút thì học viên chọn được Luyện tự do hoặc Thi thử có giờ (đếm ngược, hết giờ tự nộp)."
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

st.title("Đề luyện")
if is_public() or not admin_page_enabled():
    st.info("Trang này chỉ dùng khi đặt STREAMLIT_ACCESS_CODE và không ở chế độ công khai. "
            "Cách nhanh nhất: bấm đúp file quan_ly_de.bat ở thư mục dự án.")
    st.stop()
require_login()
api = client()


def run(action, done: str | None = None):
    """Gọi API; lỗi thì báo tại chỗ, xong thì tải lại trang (kèm lời báo)."""
    try:
        result = action()
    except ApiError as error:
        show_error(error, "exam")
        return None
    if done:
        st.session_state["exam_notice"] = done
        st.rerun()
    return result


try:
    papers = api.exam_admin_list()
except ApiError as error:
    if error.status == 404:
        st.info("Tài khoản này chưa có quyền quản lý đề. Backend cần EXERCISE_ADMIN_ENABLED=true và email của bạn trong EXERCISE_ADMIN_EMAILS "
                "(quan_ly_de.bat tự đặt hai giá trị này).")
    else:
        show_error(error, "exam")
    st.stop()

if notice := st.session_state.pop("exam_notice", None):
    st.success(notice)

# ---------- Tải đề lên ----------
with st.expander("➕ Tải đề mới lên", expanded=not papers):
    st.markdown("**1.** Tải file mẫu, điền câu hỏi (mỗi dòng một câu), lưu lại dạng .xlsx.")
    if "exam_template" not in st.session_state:
        st.session_state["exam_template"] = run(api.exam_template)
    if st.session_state["exam_template"]:
        st.download_button("⬇️ Tải file Excel mẫu", st.session_state["exam_template"], "mau_de_luyen.xlsx", XLSX)
    st.markdown("**2.** Điền thông tin và chọn file.")
    with st.form("upload"):
        title = st.text_input("Tên đề", max_chars=200)
        level = st.selectbox("Trình độ", LEVELS)
        source = st.text_input("Nguồn đề (tự soạn, tên sách…)", max_chars=300)
        minutes = st.number_input("Số phút làm bài (0 = không tính giờ)", help=MINUTES_HELP, min_value=0, max_value=300, value=0)
        file = st.file_uploader("File Excel (.xlsx)", type=["xlsx"])
        if st.form_submit_button("Tải lên và kiểm tra", type="primary"):
            if not title.strip() or file is None:
                st.error("Hãy nhập tên đề và chọn file.")
            else:
                try:
                    paper = api.exam_import(file.getvalue(), title.strip(), level, source.strip(), int(minutes) or None)
                except ApiError as error:
                    show_error(error, "exam")
                    if rows := exam_row_errors(error.details):
                        st.table(rows)
                else:
                    st.session_state["exam_selected"] = paper["paper_id"]
                    st.session_state["exam_notice"] = f"Đã lưu nháp “{paper['title']}” với {paper['question_count']} câu. Hãy xem lại rồi duyệt."
                    st.rerun()

if not papers:
    st.stop()

# ---------- Danh sách ----------
st.subheader("Các đề")
wanted = st.selectbox("Lọc theo trình độ", ["Tất cả", *LEVELS])
shown = [p for p in papers if wanted in ("Tất cả", p["level_code"])]
if not shown:
    st.info("Chưa có đề ở trình độ này.")
    st.stop()
st.dataframe([{"Tên đề": p["title"], "Bản": p["version"], "Trình độ": p["level_code"], "Trạng thái": EXAM_STATUS_LABELS[p["status"]],
               "Số câu": p["question_count"], "Lượt làm": p["attempt_count"]} for p in shown], hide_index=True, width="stretch")

by_id = {p["paper_id"]: p for p in shown}
ids = list(by_id)
selected = st.session_state.get("exam_selected")
paper_id = st.selectbox(
    "Chọn đề để xem và duyệt", ids, index=ids.index(selected) if selected in by_id else 0,
    format_func=lambda i: f"{by_id[i]['title']} · bản {by_id[i]['version']} · {by_id[i]['level_code']} · {EXAM_STATUS_LABELS[by_id[i]['status']]}")
st.session_state["exam_selected"] = paper_id
paper = run(lambda: api.exam_admin_get(paper_id))
if paper is None:
    st.stop()

# ---------- Trạng thái ----------
status = paper["status"]
locked = paper["attempt_count"] > 0 or status == "published"
st.markdown(f"**Trạng thái: {EXAM_STATUS_LABELS[status]}** · {paper['question_count']} câu · {paper['attempt_count']} lượt làm")
if paper["reviewer"]:
    st.caption(f"Người duyệt: {paper['reviewer']}")
columns = st.columns(3)
for action, label, done in EXAM_ACTIONS[status]:
    if columns[0].button(label, type="primary", key=f"status_{action}"):
        run(lambda: api.exam_status(paper_id, action), done)
if columns[1].button("Tạo bản mới để sửa", help="Chép đề này thành bản nháp. Khi xuất bản bản mới, bản cũ tự ẩn."):
    created = run(lambda: api.exam_new_version(paper_id))
    if created:
        st.session_state["exam_selected"] = created["paper_id"]
        st.session_state["exam_notice"] = f"Đã tạo bản {created['version']} (nháp)."
        st.rerun()
if not locked:
    with columns[2].popover("Xóa đề"):
        st.write("Xóa hẳn đề này và mọi câu hỏi của nó?")
        if st.button("Xóa đề này", key="delete_paper"):
            run(lambda: api.exam_delete(paper_id), "Đã xóa đề.")
if status == "draft":
    st.info("Nên mở tab **Làm thử** và làm hết đề trước khi duyệt để bắt lỗi đáp án.")
if locked:
    st.caption("Đề đang xuất bản hoặc đã có người làm nên không sửa trực tiếp được. "
               + ("Bấm “Tạo bản mới để sửa”." if paper["attempt_count"] else "Ẩn đề rồi sửa, hoặc tạo bản mới."))

view_tab, try_tab, edit_tab = st.tabs(["Xem đề và đáp án", "Làm thử", "Sửa"])

with view_tab:
    for q in paper["questions"]:
        with st.container(border=True):
            st.caption(" · ".join(x for x in (f"Câu {q['position']}", EXAM_TYPE_LABELS[q["question_type"]], q["topic"]) if x))
            plain(q["prompt"])
            for letter, option in zip("ABCD", q["options"]):
                plain(f"{'✅' if option in q['answers'] else '▫️'} {letter}. {option}")
            if not q["options"]:
                plain("✅ " + "  hoặc  ".join(q["answers"]))
            if q["explanation"]:
                plain(f"Giải thích: {q['explanation']}")

with try_tab:
    st.caption("Làm như học viên. Kết quả ở đây không được lưu.")
    with st.form(f"try_{paper_id}"):
        answers = {}
        for q in paper["questions"]:
            st.markdown(f"**Câu {q['position']}**")
            plain(q["prompt"])
            key = f"try_{q['question_id']}"
            if q["question_type"] == "mcq":
                picked = st.radio("Chọn đáp án", range(len(q["options"])), index=None, key=key, label_visibility="collapsed",
                                  format_func=lambda i, o=q["options"]: f"{'ABCD'[i]}. {o[i]}")
                answers[q["question_id"]] = "" if picked is None else q["options"][picked]
            else:
                answers[q["question_id"]] = st.text_input("Điền đáp án", key=key, label_visibility="collapsed", max_chars=500)
        tried = st.form_submit_button("Chấm thử", type="primary")
    if tried and (result := run(lambda: api.exam_try(paper_id, answers))):
        st.markdown(f"**Đúng {result['score']}/{result['max_score']} câu**")
        for item in result["review"]:
            if not item["is_correct"]:
                plain(f"Câu {item['position']}: bạn trả lời “{item['answer'] or '(bỏ trống)'}”, đáp án là “{' hoặc '.join(item['correct_answers'])}”.")


def question_form(q: dict | None, form_key: str) -> None:
    """Form một câu. Trắc nghiệm: mỗi dòng một lựa chọn, đáp án ghi chữ cái. Điền từ: mỗi dòng một đáp án được chấp nhận."""
    kinds = list(EXAM_TYPE_LABELS)
    kind = st.radio("Dạng câu", kinds, index=kinds.index(q["question_type"]) if q else 0, format_func=EXAM_TYPE_LABELS.get,
                    horizontal=True, key=f"kind_{form_key}")
    with st.form(f"form_{form_key}_{kind}"):
        same = q if q and q["question_type"] == kind else None
        prompt = st.text_area("Câu hỏi", q["prompt"] if q else "")
        options, answers = [], []
        if kind == "mcq":
            raw = [st.text_input(f"Lựa chọn {x}", same["options"][i] if same and i < len(same["options"]) else "") for i, x in enumerate("ABCD")]
            while raw and not raw[-1].strip():
                raw.pop()
            options = raw
            correct = st.selectbox("Đáp án đúng", range(4), format_func=lambda i: "ABCD"[i],
                                   index=same["options"].index(same["answers"][0]) if same else 0)
            answers = [options[correct]] if correct < len(options) else []
        else:
            answers = [a for a in st.text_area("Đáp án (mỗi dòng một đáp án được chấp nhận)", "\n".join(same["answers"]) if same else "").splitlines()
                       if a.strip()]
        explanation = st.text_area("Giải thích", q["explanation"] if q else "")
        topic = st.text_input("Chủ đề", q["topic"] if q else "")
        if st.form_submit_button("Lưu câu này", type="primary"):
            body = {"question_type": kind, "prompt": prompt, "options": options, "answers": answers, "explanation": explanation, "topic": topic}
            run(lambda: api.exam_save_question(paper_id, q["question_id"] if q else None, body), "Đã lưu. Đề trở về bản nháp, cần duyệt lại.")


with edit_tab:
    if locked:
        st.info("Đề này không sửa trực tiếp được. Xem hướng dẫn ở trên.")
    else:
        with st.expander("Thông tin đề"):
            with st.form(f"info_{paper_id}"):
                new_title = st.text_input("Tên đề", paper["title"], max_chars=200)
                levels = LEVELS if paper["level_code"] in LEVELS else [paper["level_code"], *LEVELS]
                new_level = st.selectbox("Trình độ", levels, index=levels.index(paper["level_code"]))
                new_source = st.text_input("Nguồn đề", paper["source"], max_chars=300)
                new_minutes = st.number_input("Số phút làm bài (0 = không tính giờ)", 0, 300, paper["duration_minutes"] or 0, help=MINUTES_HELP)
                if st.form_submit_button("Lưu thông tin"):
                    run(lambda: api.exam_update(paper_id, title=new_title, level_code=new_level, source=new_source,
                                                duration_minutes=int(new_minutes) or None), "Đã lưu thông tin đề. Cần duyệt lại.")
        questions = {q["question_id"]: q for q in paper["questions"]}
        choice = st.selectbox("Chọn câu để sửa", [*questions, "new"], key=f"pick_{paper_id}",
                              format_func=lambda i: "➕ Thêm câu mới" if i == "new" else f"Câu {questions[i]['position']}: {questions[i]['prompt'][:70]}")
        question_form(questions.get(choice), f"{paper_id}_{choice}")
        if choice != "new" and st.button("Xóa câu này"):
            run(lambda: api.exam_delete_question(paper_id, choice), "Đã xóa câu. Cần duyệt lại đề.")
