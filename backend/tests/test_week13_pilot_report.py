"""Tuần 13 – Bước 5: báo cáo dùng thử (scripts/pilot_report.py). Hàm thuần + 1 test đọc DB test (rollback). 0 LLM."""
import csv
import sys
import uuid
from collections import Counter
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from app.core.config import PROJECT_ROOT
from app.models import ErrorEvent, LearnerProfile, LlmUsage, TeacherSession, User
from app.models.teacher import TeacherTurn
from app.schemas.auth import RegisterRequest
from app.services.auth import register_user

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
import pilot_report as pr  # noqa: E402

# ---------- SUS / Wilson ----------


def test_sus_score_standard_scoring():
    assert pr.sus_score([3] * 10) == 50.0
    assert pr.sus_score([5, 1] * 5) == 100.0
    assert pr.sus_score([1, 5] * 5) == 0.0
    assert pr.sus_score([4, 2, 4, 2, 4, 2, 4, 2, 4, 2]) == 75.0
    for bad in ([3] * 9, [3] * 9 + [6], [0] + [3] * 9):
        with pytest.raises(ValueError):
            pr.sus_score(bad)


def test_wilson_and_pct():
    lo, hi = pr.wilson(0, 10)
    assert lo == 0.0 and 0.25 < hi < 0.35
    lo, hi = pr.wilson(5, 10)
    assert lo < 0.5 < hi
    assert pr.pct(0, 0) == "—"
    assert pr.pct(7, 83).startswith("7/83 = 8%")


# ---------- phiếu khảo sát ----------


def _write(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=pr.SURVEY_COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in pr.SURVEY_COLUMNS})


def test_survey_template_round_trip_is_empty(tmp_path):
    path = tmp_path / "phieu.csv"
    pr.write_survey_template(path)
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")  # BOM: Excel mở đúng tiếng Việt
    rows, errors = pr.parse_survey(path)
    assert rows == [] and errors == []
    with path.open(encoding="utf-8-sig") as f:
        codes = [r["MA"] for r in csv.DictReader(f)]
    assert codes == [f"P{i:02d}" for i in range(1, 11)]


def test_survey_parses_vietnamese_values_and_flags_errors(tmp_path):
    path = tmp_path / "phieu.csv"
    full = {f"SUS{i}": "3" for i in range(1, 11)}
    _write(path, [
        {"MA": "p01", "TU_DANH_GIA": "a2", **full, "GV1": "4", "BC1": "2", "BC2_SO_LUONG": "Nhiều", "THU_DA_DOC": "Có",
         "THU1": "5", "PL1": "4", "Y1": "rất thích", "Y3": "ổn"},
        {"MA": "P02", "TU_DANH_GIA": "không rõ", "SUS1": "4", "GV1": "7", "BC2_SO_LUONG": "hơi nhiều"},
        {"MA": "X9", "GV1": "3"},
        {"MA": "P01", "GV2": "4"},
        {"MA": "P03"},  # chỉ có mã: chưa nhập → bỏ qua
    ])
    rows, errors = pr.parse_survey(path)
    assert [r.code for r in rows] == ["P01", "P02", "P01"]
    p1 = rows[0]
    assert p1.self_level == "A2" and p1.sus == 50.0 and p1.open_answers == 2
    assert p1.likert == {"GV1": 4, "BC1": 2, "THU1": 5, "PL1": 4}
    assert p1.choices == {"TU_DANH_GIA": "A2", "BC2_SO_LUONG": "nhieu", "THU_DA_DOC": "co"}
    p2 = rows[1]
    assert p2.self_level is None and p2.choices["TU_DANH_GIA"] == "khong_ro" and p2.sus is None and p2.likert == {}
    joined = " | ".join(errors)
    for part in ("P02: SUS chưa đủ 10 câu", "P02/GV1: '7' không thuộc 1..5", "P02/BC2_SO_LUONG", "mã 'X9'", "mã P01 bị nhập 2 lần"):
        assert part in joined, part


def test_survey_missing_column(tmp_path):
    path = tmp_path / "phieu.csv"
    path.write_text("MA,SUS1\nP01,3\n", encoding="utf-8")
    rows, errors = pr.parse_survey(path)
    assert rows == [] and errors[0].startswith("thiếu cột:")


# ---------- email / log ----------


def test_read_emails_codes(tmp_path):
    path = tmp_path / "e.txt"
    path.write_text("# danh sách\nA@x.vn\n\nb@x.vn\nP07, C@X.vn\n", encoding="utf-8")
    assert pr.read_emails(path) == [("P01", "a@x.vn"), ("P02", "b@x.vn"), ("P07", "c@x.vn")]


LOG = """INFO [app.services.teacher] teacher turn session={s1} idx=1 message_chars=20 reply_chars=80 structured=True corrections=1 dropped=0 error_events=1 pii_redacted=False output_filtered=False truncated=False question_check=ok reason=- questions_before=1 questions_after=1 llm_calls=1
INFO [app.services.teacher] teacher turn session={s1} idx=3 message_chars=20 reply_chars=80 structured=False corrections=0 dropped=0 error_events=0 pii_redacted=False output_filtered=False truncated=False question_check=regen reason=two_questions questions_before=2 questions_after=1 llm_calls=2
INFO [app.services.teacher] teacher turn session={s2} idx=1 message_chars=20 reply_chars=80 structured=True corrections=0 dropped=0 error_events=0 pii_redacted=False output_filtered=False truncated=False question_check=fallback reason=repeat questions_before=1 questions_after=1 llm_calls=2
INFO [app.services.teacher] teacher session_created user=abcd1234 scenario=family age=adult goals_from_card=False
"""


def test_parse_log_filters_cohort_sessions():
    s1, s2 = str(uuid.uuid4()), str(uuid.uuid4())
    lines = LOG.format(s1=s1, s2=s2).splitlines()
    only = pr.parse_log(lines, {s1})
    assert only.turns == 2 and only.actions == Counter(ok=1, regen=1) and only.unstructured == 1
    assert only.llm_calls == Counter({1: 1, 2: 1})
    allx = pr.parse_log(lines, None)
    assert allx.turns == 3 and allx.actions["fallback"] == 1


# ---------- báo cáo & ngưỡng đặt trước ----------


def _report(**kw):
    data, survey, log = pr.demo_data()
    for k, v in kw.items():
        if k == "log":
            log = v
        elif k == "survey":
            survey = v
        else:
            setattr(data, k, v)
    return pr.render_report(data, survey, [], log, generated="t")


def test_demo_report_verdicts_and_no_personal_data():
    text = _report()
    assert "DỮ LIỆU GIẢ LẬP" not in text  # chỉ main(--demo) mới gắn nhãn demo
    assert "giữ nguyên prompt" in text and "giữ ngưỡng hiện tại" in text and "giữ thư tuần" in text
    assert "chưa cần hiệu chuẩn" in text and "pl-a2-07 (1/8)" in text and "pl-a1-01 (8/8)" in text
    assert "@" not in text and "rất thích" not in text


@pytest.mark.parametrize(("actions", "turns", "expected"), [
    (Counter(ok=90, regen=10), 100, "giữ nguyên prompt"),           # đúng 10% → chưa vượt
    (Counter(ok=89, regen=11), 100, "chỉnh prompt giáo viên"),       # 11% > 10%
    (Counter(ok=94, fallback=6), 100, "xem lại câu hỏi soạn sẵn"),  # fallback 6% > 5%
    (Counter(ok=10, regen=9), 19, "Chưa đủ dữ liệu"),                # < 20 lượt
])
def test_regen_thresholds(actions, turns, expected):
    log = pr.LogSummary(turns=turns, actions=actions)
    assert expected in _report(log=log)


def test_without_log_only_upper_bound_no_decision():
    text = _report(log=None)
    assert "Cận trên từ `llm_usage`" in text and "chưa quyết định** (cần log)" in text


def test_weakness_letter_placement_thresholds():
    rows = [pr.SurveyRow(f"P{i:02d}", lv, None, {"BC1": 2, "THU1": 2, "PL1": 2}, {"BC2_SO_LUONG": "nhieu", "THU_DA_DOC": "co"}, 0)
            for i, lv in enumerate(["B1", "B1", "B1", "A2", "A1", "A1", "A1", "A1"], 1)]
    text = _report(survey=rows)
    assert "ngưỡng chưa sát" in text and "quá nhiều" in text and "nâng ngưỡng" in text
    assert "đơn giản hóa thư" in text
    assert "đáng hiệu chuẩn" in text and "≥ 30 người/câu" in text
    few = _report(survey=rows[:4])
    assert few.count("Chưa đủ phiếu") == 2 and "Chưa đủ dữ liệu** (< 5 cặp" in few


def test_child_and_synthetic_warnings():
    text = _report(ages=Counter(adult=6, child=1), synthetic=1)
    assert "CHỈ nhận người lớn" in text and "tài khoản giả lập" in text


def test_main_modes(tmp_path, capsys):
    out = tmp_path / "phieu.csv"
    assert pr.main(["--make-survey", str(out)]) == 0 and out.exists()
    rep = tmp_path / "r.md"
    assert pr.main(["--demo", "--out", str(rep)]) == 0
    assert "DỮ LIỆU GIẢ LẬP (--demo), KHÔNG PHẢI KẾT QUẢ THẬT" in rep.read_text(encoding="utf-8")
    with pytest.raises(SystemExit):
        pr.main([])


# ---------- đọc DB test (transaction rollback) ----------


def test_collect_reads_cohort_only_and_writes_nothing(db_session):
    now = datetime.now(UTC)
    emails = [f"pilot-{uuid.uuid4().hex[:8]}@example.com" for _ in range(2)]
    users = []
    for idx, e in enumerate(emails):
        register_user(db_session, RegisterRequest(email=e, password=uuid.uuid4().hex, age_group="adult" if idx == 0 else "child"))
        users.append(db_session.scalar(select(User).where(User.email == e)))
    outsider = f"other-{uuid.uuid4().hex[:8]}@example.com"
    register_user(db_session, RegisterRequest(email=outsider, password=uuid.uuid4().hex, age_group="adult"))
    other = db_session.scalar(select(User).where(User.email == outsider))

    s = TeacherSession(user_id=users[0].user_id, scenario_id="family", level_code="A1", age_group="adult", status="ended")
    db_session.add(s)
    db_session.flush()
    db_session.add_all([
        TeacherTurn(session_id=s.session_id, turn_index=0, role="teacher", content="mở đầu"),  # câu mở đầu: không tính
        TeacherTurn(session_id=s.session_id, turn_index=1, role="user", content="hi"),
        TeacherTurn(session_id=s.session_id, turn_index=2, role="teacher", content="ok"),
        TeacherTurn(session_id=s.session_id, turn_index=3, role="user", content="hi"),
        TeacherTurn(session_id=s.session_id, turn_index=4, role="teacher", content="", status="error"),
        LlmUsage(purpose="chat", status="ok", user_id=users[0].user_id, calls=1),
        LlmUsage(purpose="rewrite", status="ok", user_id=users[0].user_id, calls=1),
        LlmUsage(purpose="chat", status="error", user_id=users[1].user_id, calls=2),
        LlmUsage(purpose="chat", status="ok", user_id=other.user_id, calls=5),  # ngoài nhóm: không tính
        *[ErrorEvent(user_id=users[0].user_id, language_code="en", error_type="article", source="teacher",
                     created_at=now - timedelta(days=d)) for d in (1, 2, 3)],
        *[ErrorEvent(user_id=users[1].user_id, language_code="en", error_type="preposition", source="teacher",
                     created_at=now - timedelta(days=d)) for d in (1, 2)],  # đúng 2 lần: đạt "lặp ≥ 2", không đạt "lặp ≥ 3"
    ])
    db_session.flush()
    before = {m: db_session.scalar(select(func.count()).select_from(m)) for m in (User, TeacherTurn, LlmUsage, ErrorEvent)}

    cohort = [("P01", emails[0]), ("P02", emails[1].upper()), ("P03", "khong-ton-tai@example.com")]
    data = pr.collect(db_session, cohort, None, now)
    assert (data.listed, data.found, data.synthetic) == (3, 2, 0)
    assert data.ages == Counter(adult=1, child=1)
    assert (data.teacher_sessions, data.teacher_sessions_ended, data.teacher_turns_ok, data.teacher_turns_error) == (1, 1, 1, 1)
    assert data.session_ids == {str(s.session_id)}
    assert data.usage == Counter(chat=3, rewrite=1) and data.usage_errors == 2
    assert len(data.weak_items) == 2 and data.weak_items[0] >= 1  # 3 lỗi mạo từ trong 14 ngày → có điểm cần luyện
    assert set(data.sensitivity) == set(pr.SENSITIVITY) and all(len(v) == 2 for v in data.sensitivity.values())
    assert data.sensitivity[(3, 0.5)][0] >= 1 and data.weak_triggers  # lặp 3 lần vẫn đạt ngưỡng "lặp ≥ 3"
    assert data.sensitivity[(2, 0.5)][1] == 1 and data.sensitivity[(3, 0.5)][1] == 0  # bảng độ nhạy thật sự đổi ngưỡng
    assert data.placement_done == 0
    after = {m: db_session.scalar(select(func.count()).select_from(m)) for m in (User, TeacherTurn, LlmUsage, ErrorEvent)}
    assert before == after

    since = pr.collect(db_session, cohort, now + timedelta(minutes=1), now)
    assert since.teacher_sessions == 0 and since.usage == Counter()
    text = pr.render_report(data, None, [], None, generated="t")
    assert all(e.lower() not in text.lower() for e in emails) and "@" not in text


# ---------- G6: sự kiện log có cấu trúc `teacher_regen` & ghi chú cận trên DB ----------


def test_parse_log_reads_structured_teacher_regen_events_and_report_notes_db_upper_bound():
    s_cohort = "11111111-2222-3333-4444-555555555555"
    s_other = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    lines = [
        f"INFO [app.teacher] teacher_regen session={s_cohort[:8]} reason=json_broken detail=- outcome=regen llm_calls=2 err=-",
        f"INFO [app.teacher] teacher turn session={s_cohort} idx=1 message_chars=15 reply_chars=50 structured=True corrections=1 dropped=0 error_events=1 pii_redacted=False output_filtered=False truncated=False question_check=regen reason=json_broken questions_before=1 questions_after=1 llm_calls=2",
        f"INFO [app.teacher] teacher_regen session={s_cohort[:8]} reason=both detail=no_question outcome=fallback llm_calls=2 err=-",
        f"INFO [app.teacher] teacher turn session={s_cohort} idx=2 message_chars=12 reply_chars=44 structured=False corrections=0 dropped=0 error_events=0 pii_redacted=False output_filtered=False truncated=False question_check=fallback reason=both questions_before=0 questions_after=1 llm_calls=2",
        f"INFO [app.teacher] teacher_regen session={s_other[:8]} reason=question_check detail=repeat outcome=regen llm_calls=2 err=-",
    ]
    parsed = pr.parse_log(lines, {s_cohort})
    assert parsed.turns == 2
    assert parsed.regen_events == 2
    assert parsed.regen_reasons == Counter(json_broken=1, both=1)

    report_md = _report(log=parsed)
    assert "Sự kiện `teacher_regen` từ log: 2 lần" in report_md
    assert "'json_broken': 1" in report_md and "'both': 1" in report_md
    assert "chỉ là **cận trên**" in report_md


def test_teacher_service_emits_structured_teacher_regen_parsed_by_pilot_report_without_content(
    client, db_session, register_and_login, monkeypatch, caplog
):
    import json as _json
    import logging as _logging

    from app.api.deps import get_llm
    from app.core.config import get_settings
    from app.core.limits import AppLimits
    from app.llm.fake import FakeLLM, Reply
    from app.llm.service import LLMService

    settings = get_settings().model_copy(update={"teacher_enabled": True, "teacher_per_minute": 0})
    client.app.state.limits = AppLimits(settings)
    monkeypatch.setattr("app.services.teacher.get_settings", lambda: settings)

    secret_user_text = "I want a apple secretphrase987"
    secret_teacher_text = "SecretTeacherReply987! What size would you like?"
    fake = FakeLLM(
        steps=[
            Reply('{"reply": "Broken JSON with closing.", "corrections": [', truncated=True),
            Reply(_json.dumps({"reply": secret_teacher_text, "corrections": []})),
        ],
        consumes_quota=True,
    )
    client.app.dependency_overrides[get_llm] = lambda: LLMService(fake, model="fake-g6", max_retries=0, sleep=lambda _: None)

    caplog.set_level(_logging.INFO, logger="app.teacher")
    h = register_and_login("g6-log@example.com", age_group="adult")
    sid = client.post("/api/v1/teacher/sessions", headers=h, json={"scenario_id": "ordering_food"}).json()["session_id"]
    r = client.post(f"/api/v1/teacher/sessions/{sid}/turn", headers=h, json={"content": secret_user_text})
    assert r.status_code == 200

    regen_lines = [ln for ln in caplog.text.splitlines() if "teacher_regen " in ln]
    assert len(regen_lines) == 1
    line = regen_lines[0]
    for field in (f"session={sid[:8]}", "reason=both", "detail=no_question", "outcome=regen", "llm_calls=2"):
        assert field in line
    assert secret_user_text not in caplog.text
    assert "secretphrase987" not in caplog.text
    assert secret_teacher_text not in caplog.text

    summary = pr.parse_log(caplog.text.splitlines(), {sid})
    assert summary.turns == 1 and summary.regen_events == 1
    assert summary.regen_reasons == Counter(both=1)
