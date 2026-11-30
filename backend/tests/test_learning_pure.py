"""Tuần 6A — hàm thuần: mastery (thuộc tính + ví dụ tay), lịch ôn (múi giờ, lapses), chọn bài v2, dashboard."""
import itertools
import math
from datetime import date, datetime, timedelta, timezone

import pytest

from app.core.languages import get_language_config
from app.learning import dashboard as dash
from app.learning import mastery as m
from app.learning import scheduler as sch
from app.learning import selection as sel

CFG = get_language_config("en").learning
TZ = "Asia/Ho_Chi_Minh"  # UTC+7
UTC = timezone.utc


# ---------- Mastery ----------


def test_mastery_hand_computed_examples():
    # Ví dụ trong docs/PERSONALIZATION.md
    assert m.initial_mastery("d", set(), CFG) == 0.3 and m.initial_mastery("d", {"d"}, CFG) == 0.2
    assert m.update(0.3, 1.0, "mcq", CFG) == pytest.approx(0.405)          # 0,3 + 0,15·(1 − 0,3)
    assert m.update(0.3, 0.0, "translate_vi_en", CFG) == pytest.approx(0.21)  # 0,3 + 0,3·(0 − 0,3)
    assert m.update(0.5, 0.5, "cloze", CFG) == pytest.approx(0.5)
    t0 = datetime(2026, 11, 1, tzinfo=UTC)
    assert m.decayed(0.8, t0, t0 + timedelta(days=30), CFG) == pytest.approx(0.5)  # 0,2 + 0,6·½
    assert m.decayed(0.15, t0, t0 + timedelta(days=300), CFG) == 0.15            # dưới sàn: không đổi


@pytest.mark.parametrize("start,score,etype", list(itertools.product([0.0, 0.2, 0.5, 0.99, 1.0], [0.0, 0.3, 1.0],
                                                                  ["mcq", "cloze", "reorder", "error_correction", "translate_vi_en"])))
def test_mastery_properties(start, score, etype):
    new = m.update(start, score, etype, CFG)
    assert 0.0 <= new <= 1.0
    if score >= start:
        assert new >= start - 1e-12  # đúng/điểm cao không làm giảm
    if score <= start:
        assert new <= start + 1e-12  # sai/điểm thấp không làm tăng
    assert new == m.update(start, score, etype, CFG)  # tất định


def test_correct_always_raises_wrong_always_lowers_and_weights_by_type():
    assert m.update(0.4, 1.0, "mcq", CFG) > 0.4 and m.update(0.4, 0.0, "mcq", CFG) < 0.4
    assert m.update(0.4, 1.0, "translate_vi_en", CFG) > m.update(0.4, 1.0, "mcq", CFG)  # bài mở nặng hơn
    t0 = datetime(2026, 11, 1, tzinfo=UTC)
    values = [m.decayed(0.9, t0, t0 + timedelta(days=d), CFG) for d in (0, 10, 30, 365)]
    assert values == sorted(values, reverse=True) and values[-1] >= CFG.decay_floor


def test_level_up_suggestion_thresholds():
    strong = [m.TopicState(f"d{i}", "A1", 0.8, 3) for i in range(6)]
    assert m.level_up_suggestion(strong, "A1", ("A1", "A2", "B1"), CFG)["to_level"] == "A2"
    assert m.level_up_suggestion(strong[:5], "A1", ("A1", "A2", "B1"), CFG) is None  # thiếu chủ đề
    few = [m.TopicState(f"d{i}", "A1", 0.8, 2) for i in range(6)]
    assert m.level_up_suggestion(few, "A1", ("A1", "A2", "B1"), CFG) is None  # 12 < 15 bài
    assert m.level_up_suggestion(strong, "B1", ("A1", "A2", "B1"), CFG) is None  # cấp cao nhất


# ---------- Lịch ôn ----------


def local(y, mo, d, h, mi=0):  # giờ Việt Nam → UTC
    return datetime(y, mo, d, h, mi, tzinfo=UTC) - timedelta(hours=7)


def test_scheduler_boxes_completion_and_lapses():
    now = local(2026, 11, 30, 10)
    first = sch.start_review(now, TZ, CFG.review_intervals_days)
    assert (first.box, first.lapses) == (1, 0) and first.due_at == local(2026, 12, 1, 0)  # 00:00 ngày mai (giờ VN)
    expected_days = {1: 2, 2: 4, 3: 8, 4: 16}
    box, lapses = 1, 0
    for b, days in expected_days.items():
        s = sch.after_review(box, lapses, True, now, TZ, CFG.review_intervals_days)
        assert s.box == b + 1 and s.due_at == local(2026, 11, 30, 0) + timedelta(days=days)
        box = s.box
    done = sch.after_review(5, 0, True, now, TZ, CFG.review_intervals_days)
    assert done.due_at is None and done.box == 5
    lapse = sch.after_review(4, 2, False, now, TZ, CFG.review_intervals_days)
    assert (lapse.box, lapse.lapses) == (1, 3)


def test_due_today_uses_local_midnight_boundary():
    due = local(2026, 12, 1, 0)  # 00:00 ngày 1/12 giờ VN = 17:00 ngày 30/11 UTC
    assert sch.is_due_today(due, local(2026, 11, 30, 23, 59), TZ) is False   # 23:59 giờ VN ngày 30: chưa đến hạn
    assert sch.is_due_today(due, local(2026, 12, 1, 0, 1), TZ) is True       # 00:01 giờ VN ngày 1/12
    assert sch.is_due_tomorrow(due, local(2026, 11, 30, 23, 59), TZ) is True
    # Cùng thời điểm UTC (17:30 ngày 30/11) nhưng ở UTC thì vẫn là "hôm nay" ngày 30 → khác kết quả: lịch phụ thuộc múi giờ.
    at = datetime(2026, 11, 30, 17, 30, tzinfo=UTC)
    assert sch.is_due_today(due, at, TZ) is True and sch.is_due_today(due, at, "UTC") is True
    assert sch.is_due_today(None, at, TZ) is False


# ---------- Chọn bài v2 ----------

ITEMS = [sel.Item("e1", "d1", "mcq", "A1"), sel.Item("e2", "d2", "cloze", "A1"), sel.Item("e3", "d3", "translate_vi_en", "A1"),
         sel.Item("e4", "d4", "reorder", "A1"), sel.Item("e5", "d5", "mcq", "A2")]


def choose(**kw):
    args = dict(due_review_ids=[], mastery={}, recent_error_docs=set(), attempted_docs=set(), current_level="A1",
                recent_exercise_ids=[], last_type=None, weak_threshold=0.75, rule_graded_types=CFG.rule_graded_types,
                prefer_rule=False, seed=7)
    return sel.choose(ITEMS, **(args | kw))


def test_selection_priorities_and_reasons():
    assert choose(due_review_ids=["e4", "e2"])[1] == "review_due" and choose(due_review_ids=["e4", "e2"])[0].exercise_id == "e4"
    weak = choose(mastery={"d1": 0.9, "d2": 0.2, "d3": 0.5}, attempted_docs={"d1", "d2", "d3"})
    assert weak[1] == "weak_topic" and weak[0].document_id == "d2"  # yếu nhất trước
    assert choose(recent_error_docs={"d3"})[0].document_id == "d3"
    new = choose(mastery={"d1": 0.9, "d2": 0.9, "d3": 0.9, "d4": 0.9}, attempted_docs={"d1", "d2", "d3", "d4"})
    assert new[1] == "practice"
    fresh = choose(attempted_docs={"d1"}, mastery={"d1": 0.9})
    assert fresh[1] == "new_topic" and fresh[0].document_id in {"d2", "d3", "d4"} and fresh[0].level_code == "A1"
    assert set(sel.REASONS) == {"review_due", "weak_topic", "new_topic", "practice"}


def test_selection_avoids_recent_alternates_types_is_deterministic_and_prefers_rule_graded():
    avoid = choose(attempted_docs={"d1"}, mastery={"d1": 0.9}, recent_exercise_ids=["e2", "e3"])
    assert avoid[0].exercise_id == "e4"  # tránh 2 bài vừa làm
    alt = choose(attempted_docs={"d1"}, mastery={"d1": 0.9}, last_type="cloze")
    assert alt[0].exercise_type != "cloze"  # xen kẽ dạng bài
    only = choose(attempted_docs={"d1"}, mastery={"d1": 0.9}, recent_exercise_ids=["e2", "e3"], last_type="reorder")
    assert only[0].exercise_id == "e4"  # chỉ còn 1 bài mới → vẫn chọn dù cùng dạng
    assert choose(seed=3) == choose(seed=3)
    rule = choose(recent_error_docs={"d3"}, prefer_rule=True)
    assert rule[0].exercise_type in CFG.rule_graded_types  # bài dịch (LLM chấm) bị bỏ qua
    assert choose(exercise_type="translate_vi_en", prefer_rule=True)[0].exercise_id == "e3"  # không còn bài khác → vẫn trả
    assert choose(topic="không-có") is None


def test_prefer_rule_graded_modes():
    assert sel.prefer_rule_graded("auto", 141, 200) is True and sel.prefer_rule_graded("auto", 140, 200) is False
    assert sel.prefer_rule_graded("auto", 999, 0) is False  # không giới hạn ngày
    assert sel.prefer_rule_graded("true", 0, 200) is True and sel.prefer_rule_graded("false", 999, 200) is False


# ---------- Dashboard ----------


def row(ex, ok, ts, etype="mcq", doc="d1", graded=True):
    return dash.AttemptRow(ex, doc, etype, ok, ts, graded)


def test_streak_around_midnight_and_breaks():
    today = date(2026, 11, 30)
    assert dash.streak({today, today - timedelta(days=1), today - timedelta(days=2)}, today) == 3
    assert dash.streak({today - timedelta(days=1), today - timedelta(days=2)}, today) == 2  # hôm nay chưa học: chưa đứt
    assert dash.streak({today - timedelta(days=2)}, today) == 0
    # 23:50 và 00:10 giờ VN là hai ngày khác nhau dù cách 20 phút
    a, b = local(2026, 11, 29, 23, 50), local(2026, 11, 30, 0, 10)
    assert dash.local_day(a, TZ) == date(2026, 11, 29) and dash.local_day(b, TZ) == date(2026, 11, 30)
    assert dash.local_day(a, "UTC") == dash.local_day(b, "UTC")  # ở UTC lại cùng ngày


def test_stars_only_first_attempt_and_no_farming():
    t = local(2026, 11, 30, 9)
    rows = [row("e1", False, t), row("e1", True, t + timedelta(minutes=1)), row("e1", True, t + timedelta(minutes=2)),
            row("e2", True, t, "translate_vi_en"), row("e3", True, t, "error_correction", graded=False)]
    assert dash.stars(rows, CFG.stars) == 3  # e1 sai lần đầu → 0; e2 dịch đúng → 3; e3 chưa chấm → 0
    farmed = rows + [row("e2", True, t + timedelta(minutes=k), "translate_vi_en") for k in range(1, 50)]
    assert dash.stars(farmed, CFG.stars) == 3  # làm lại 49 lần không thêm sao
    assert dash.accuracy_by(rows, "exercise_type") == {"mcq": 0.0, "translate_vi_en": 1.0}
    assert [r.exercise_id for r in dash.first_attempts(rows)].count("e1") == 1


def test_activity_14_days_local_time():
    now = local(2026, 11, 30, 8)
    act = dash.activity([row("e1", True, local(2026, 11, 30, 0, 5)), row("e2", False, local(2026, 11, 29, 23, 55))], now, TZ, 14)
    assert len(act) == 14 and act[-1] == {"date": "2026-11-30", "attempts": 1, "correct": 1}
    assert act[-2] == {"date": "2026-11-29", "attempts": 1, "correct": 0}
    assert math.isclose(sum(a["attempts"] for a in act), 2)


def test_scheduler_local_day_boundary_late_night_and_after_utc_midnight():
    """23:30 giờ VN (16:30 UTC) → đến hạn 00:00 ngày mai giờ VN; 06:30 giờ VN (23:30 UTC hôm trước) vẫn là 'hôm nay' giờ VN."""
    late = datetime(2026, 11, 30, 16, 30, tzinfo=UTC)  # 23:30 ngày 30/11 giờ VN
    assert sch.start_review(late, TZ, CFG.review_intervals_days).due_at == local(2026, 12, 1, 0)
    early = datetime(2026, 11, 30, 23, 30, tzinfo=UTC)  # 06:30 ngày 01/12 giờ VN, nhưng còn là 30/11 theo UTC
    assert sch.start_review(early, TZ, CFG.review_intervals_days).due_at == local(2026, 12, 2, 0)
    assert sch.is_due_today(local(2026, 12, 1, 0), early, TZ) and not sch.is_due_today(local(2026, 12, 2, 0), early, TZ)
