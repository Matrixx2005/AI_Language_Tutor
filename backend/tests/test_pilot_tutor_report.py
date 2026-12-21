"""Tuần 16: script báo cáo pilot Gia sư — ngưỡng đặt trước, tiêu chí dừng, phiếu chấm mù không lộ nhánh. 0 LLM, DB test."""
from __future__ import annotations

import uuid

from sqlalchemy import select

from app.models import ChatMessageRow, ChatSession, Feedback, User
from scripts import pilot_tutor_report as rep
from tests.test_tutor_pilot import SESSIONS, tutor  # noqa: F401  (fixture)


def T(user="u1", arm="jev", rating=None, outcome="used", ok=True, latency=1000, day="2027-01-05", cited=True):
    return rep.Turn(user_hash=user, day=day, arm=arm, outcome=outcome, ok=ok, latency_ms=latency, cited=cited, rating=rating)


def _balanced(n_users=5, per_arm=7, jev_up=5, control_up=4):
    out = []
    for u in range(n_users):
        for i in range(per_arm):
            out.append(T(f"u{u}", "jev", "up" if i < jev_up else "down"))
            out.append(T(f"u{u}", "control", "up" if i < control_up else "down", outcome="not_asked"))
    return out


def test_too_little_data_is_never_a_conclusion():
    r = rep.analyze(_balanced(n_users=2, per_arm=5))
    assert r["verdict"].startswith("CHƯA KẾT LUẬN ĐƯỢC") and r["arms"]["jev"]["rated"] == 10
    assert rep.analyze([])["verdict"].startswith("CHƯA KẾT LUẬN ĐƯỢC")


def test_verdict_follows_preregistered_thresholds():
    good = rep.analyze(_balanced(jev_up=5, control_up=4))  # 35 đánh giá mỗi nhánh, 5 người, jev hơn ở mọi người
    assert good["verdict"].startswith("ĐẠT điều kiện (a)") and good["paired"]["users"] == 5
    assert good["paired"]["median"] == round(5 / 7 - 4 / 7, 4) and good["paired"]["ci95"][0] > rep.NON_INFERIORITY
    bad = rep.analyze(_balanced(jev_up=2, control_up=6))
    assert bad["verdict"].startswith("KHÔNG ĐẠT") and bad["paired"]["median"] < 0
    assert rep.analyze(_balanced())["paired"] == good["paired"]  # bootstrap tất định theo seed


def test_paired_difference_only_counts_users_with_both_arms():
    turns = [T("a", "jev", "up"), T("a", "control", "down"), T("b", "jev", "up")]  # b không có control
    assert rep.paired_difference(turns)["users"] == 1


def test_arm_stats():
    turns = [T(latency=1000), T(latency=3000, rating="up"), T(ok=False, outcome="error", latency=None),
             T(arm="control", outcome="not_asked", cited=False, latency=500, rating="down")]
    a = rep.analyze(turns)["arms"]
    assert a["jev"] == {"turns": 3, "errors": 1, "rated": 1, "up_rate": 1.0, "cited_rate": 1.0, "latency_median_ms": 2000,
                        "latency_p90_ms": 3000, "outcomes": {"error": 1, "used": 2}}
    assert a["control"]["cited_rate"] == 0.0 and a["control"]["outcomes"] == {"not_asked": 1}


def test_stop_criteria():
    errors = [T(outcome="error") for _ in range(3)] + [T() for _ in range(7)]  # 30% lỗi, đủ 10 lượt
    assert any("Jev lỗi 3/10" in f for f in rep.stop_checks(errors))
    assert rep.stop_checks(errors[:9]) == []  # 3/9 lỗi nhưng chưa đủ 10 lượt trong ngày → chưa xét
    assert rep.stop_checks([T(outcome="error")] * 2 + [T()] * 8) == []  # đúng 20% → chưa dừng
    slow = [T(latency=4000) for _ in range(30)] + [T(arm="control", latency=1500) for _ in range(30)]
    assert any("chậm hơn 2500 ms" in f for f in rep.stop_checks(slow))
    assert rep.stop_checks(slow[:29] + slow[30:]) == []  # chưa đủ 30 lượt mỗi nhánh


def test_collect_report_and_blind_sheet_from_db(tutor, client, db_session):  # noqa: F811
    tutor["mode"] = "split"
    h, sid = tutor["start"]()
    for i in range(10):
        tutor["ask"](h, sid, content=f"Khi nào dùng an? email minh.{i}@example.com")
    uid = db_session.scalar(select(ChatSession.user_id).where(ChatSession.session_id == uuid.UUID(sid)))
    answers = [r for r in tutor["rows"](sid) if r.role == "assistant"]
    for m in answers[:4]:
        assert client.post("/api/v1/feedback", headers=h, json={"target_type": "chat_message", "target_id": str(m.message_id),
                                                                 "rating": "up"}).status_code in (200, 201)
    turns = rep.collect(db_session, b"muoi")
    mine = [t for t in turns if t.user_hash == rep.hash_user(uid, b"muoi")]
    assert len(mine) == 10 and {t.arm for t in mine} == {"jev", "control"}
    assert sum(1 for t in mine if t.rating == "up") == 4
    report = rep.render(rep.analyze(mine))
    email = db_session.scalar(select(User.email).where(User.user_id == uid))
    assert str(uid) not in report and email not in report and "minh." not in report

    sheet, key = rep.blind_sheet(db_session, mine, 6)
    assert len(sheet) == len(key) == 6 and [k["muc"] for k in key] == [s["muc"] for s in sheet]
    text = repr(sheet).lower()
    assert "jev" not in text and "control" not in text and "nhanh" not in text  # phiếu không lộ nhánh
    assert "@example.com" not in text and all("Khi nào dùng an?" in s["cau_hoi"] for s in sheet)  # câu hỏi đúng lượt, đã che PII
    by_id = {t.message_id: t.arm for t in mine}
    assert {k["nhanh"] for k in key} <= {"jev", "control"} and len(by_id) == 10


def test_feedback_model_is_what_the_script_reads():
    assert {"target_type", "target_id", "rating", "user_id"} <= set(Feedback.__table__.columns.keys())
    assert {"pilot_arm", "jev_outcome", "latency_ms", "citations"} <= set(ChatMessageRow.__table__.columns.keys())
