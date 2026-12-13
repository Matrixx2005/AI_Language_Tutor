"""Tuần 13 – Lượt 2 (C5): Test toàn diện cho Báo cáo điểm cần luyện, Thư Bé Mèo và Bài học nhỏ từ lỗi.
Không gọi LLM. Sau đăng ký, KHÔNG thuộc thí nghiệm.
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.core import limits as limits_module
from app.core.config import PROJECT_ROOT, get_settings
from app.core.languages import get_language_config
from app.core.limits import AppLimits
from app.learning.weakness_report import (
    CODE_TO_GROUP,
    ERROR_GROUPS_SPEC,
    NEW_LEARNER_MESSAGE_VI,
    ErrorEventInput,
    MasteryRowInput,
    TrendComparison,
    build_error_minilesson,
    build_weakness_report,
)
from app.learning.weekly_letter import (
    MAX_WORDS_ADULT,
    MAX_WORDS_CHILD,
    build_weekly_letter,
    select_template_index,
)
from app.models import DictationAttempt, ErrorEvent, LearnerProfile, TopicMastery, User

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

NOW = datetime(2026, 12, 5, 4, 0, 0, tzinfo=UTC)
FORBIDDEN_CHILD_WORDS = re.compile(r"\b(sai|kém|yếu)\b", re.IGNORECASE)


@dataclass
class DummyProfile:
    current_level_code: str = "A1"
    age_group: str = "adult"
    buddy_kind: str = "dino"
    buddy_name: str = "Bé Mèo"


# ---------- 1. Hàm thuần C1: build_weakness_report ----------


def test_error_groups_cover_exact_18_codes_and_exclude_other():
    cfg = get_language_config("en")
    tax_ids = set(cfg.error_type_ids)
    assert len(tax_ids) == 19 and "other" in tax_ids
    grouped = [code for _, _, codes in ERROR_GROUPS_SPEC for code in codes]
    assert len(grouped) == 18 and len(set(grouped)) == 18
    assert set(grouped) == tax_ids - {"other"}
    assert "other" not in CODE_TO_GROUP

    expected_groups = {
        "articles_nouns": {"article", "plural_countable", "pronoun_possessive", "quantity_degree"},
        "verbs": {
            "subject_verb_agreement",
            "tense_form",
            "missing_be_auxiliary",
            "modal_verb",
            "verb_pattern",
            "future_form",
            "passive",
            "conditional",
        },
        "sentence_structure": {"word_order", "linking_clause", "comparison"},
        "preposition_lexical": {"preposition", "word_choice_literal"},
        "spelling": {"spelling_capitalization"},
    }
    actual_groups = {gid: set(codes) for gid, _, codes in ERROR_GROUPS_SPEC}
    assert actual_groups == expected_groups


def test_weakness_report_deterministic_and_thresholds():
    prof = DummyProfile(current_level_code="A2", age_group="adult")
    mastery = [
        MasteryRowInput("gram-en-a1-articles-003", 0.25, "Articles"),  # < 0.5 -> yếu
        MasteryRowInput("gram-en-a1-plurals-004", 0.50, "Plurals"),  # == 0.5 -> KHÔNG yếu nếu lỗi < 2
        MasteryRowInput("gram-en-a2-past-simple-006", 0.85, "Past simple"),  # điểm mạnh
    ]
    events = [
        ErrorEventInput("preposition", NOW - timedelta(days=1)),
        ErrorEventInput("preposition", NOW - timedelta(days=13)),  # đúng 2 lần trong 14 ngày -> yếu
        ErrorEventInput("word_order", NOW - timedelta(days=2)),  # chỉ 1 lần trong 14 ngày -> KHÔNG yếu
        ErrorEventInput("word_order", NOW - timedelta(days=16)),  # ngoài 14 ngày -> KHÔNG tính lặp 14 ngày
        ErrorEventInput("other", NOW - timedelta(days=1)),
        ErrorEventInput("other", NOW - timedelta(days=2)),
        ErrorEventInput("other", NOW - timedelta(days=3)),  # `other` không vào điểm yếu
    ]
    r1 = build_weakness_report(prof, mastery, events, NOW)
    r2 = build_weakness_report(prof, mastery, events, NOW)
    assert r1 == r2

    codes = [w.error_code for w in r1.weaknesses]
    assert "article" in codes
    assert "preposition" in codes
    assert "plural_countable" not in codes
    assert "word_order" not in codes
    assert "other" not in codes
    assert all(w.label_tag == "gợi ý" for w in r1.weaknesses)
    prep = next(w for w in r1.weaknesses if w.error_code == "preposition")
    assert "2 lần trong 14 ngày" in prep.reason_vi
    assert prep.primary_lesson_id == "gram-en-a1-prepositions-time-016"
    assert len(r1.strengths) == 1 and r1.strengths[0].document_id == "gram-en-a2-past-simple-006"


def test_weakness_mastery_threshold_is_exactly_half():
    """Mastery 0,45 (không có lỗi nào) vẫn là điểm cần luyện; 0,50 thì không — chốt đúng ngưỡng < 0,5."""
    prof = DummyProfile(current_level_code="A2", age_group="adult")
    just_below = build_weakness_report(prof, [MasteryRowInput("gram-en-a1-articles-003", 0.45, "Articles")], [], NOW)
    at_cut = build_weakness_report(prof, [MasteryRowInput("gram-en-a1-articles-003", 0.50, "Articles")], [], NOW)
    below = next(w for w in just_below.weaknesses if w.error_code == "article")
    assert below.count_14d == 0 and "45%" in below.reason_vi
    assert "article" not in [w.error_code for w in at_cut.weaknesses]


def test_trend_14d_requires_at_least_3_events_each_window():
    prof = DummyProfile()
    # Chỉ 2 sự kiện gần đây và 4 sự kiện kỳ trước -> chưa đủ dữ liệu
    ev_insufficient = [
        ErrorEventInput("article", NOW - timedelta(days=1)),
        ErrorEventInput("article", NOW - timedelta(days=2)),
        ErrorEventInput("article", NOW - timedelta(days=16)),
        ErrorEventInput("article", NOW - timedelta(days=17)),
        ErrorEventInput("article", NOW - timedelta(days=18)),
        ErrorEventInput("article", NOW - timedelta(days=19)),
    ]
    rep = build_weakness_report(prof, [], ev_insufficient, NOW)
    assert rep.trend_14d.status == "insufficient_data"
    assert rep.trend_14d.label_vi == "chưa đủ dữ liệu"

    # Đủ >= 3 mỗi kỳ: 3 gần đây < 5 kỳ trước -> tiến bộ
    ev_improving = ev_insufficient + [ErrorEventInput("article", NOW - timedelta(days=3))]
    rep_imp = build_weakness_report(prof, [], ev_improving, NOW)
    assert rep_imp.trend_14d.status == "improving"
    assert rep_imp.trend_14d.label_vi == "tiến bộ"


def test_radar_axes_null_never_becomes_zero():
    prof = DummyProfile()
    mastery = [MasteryRowInput("gram-en-a1-articles-003", 0.60, "Articles")]
    rep = build_weakness_report(prof, mastery, [], NOW)
    by_group = {a.group_id: a.score for a in rep.radar_axes}
    assert len(rep.radar_axes) == 5
    assert by_group["articles_nouns"] == 60.0
    # Các nhóm chưa học (và nhóm spelling không có bài ngữ pháp) PHẢI là None, không bao giờ là 0
    assert by_group["verbs"] is None
    assert by_group["sentence_structure"] is None
    assert by_group["preposition_lexical"] is None
    assert by_group["spelling"] is None


def test_new_learner_returns_valid_empty_report():
    rep = build_weakness_report(DummyProfile(), [], [], NOW)
    assert rep.is_empty is True
    assert rep.empty_message_vi == NEW_LEARNER_MESSAGE_VI
    assert rep.weaknesses == ()
    assert rep.strengths == ()
    assert all(a.score is None for a in rep.radar_axes)
    assert rep.trend_14d.label_vi == "chưa đủ dữ liệu"


def test_child_profile_caps_at_3_and_avoids_harsh_words():
    child = DummyProfile(age_group="child")
    events = []
    for code in ("article", "preposition", "word_order", "comparison", "modal_verb"):
        events.append(ErrorEventInput(code, NOW - timedelta(days=1)))
        events.append(ErrorEventInput(code, NOW - timedelta(days=2)))
    rep = build_weakness_report(child, [], events, NOW)
    assert len(rep.weaknesses) == 3
    for w in rep.weaknesses:
        assert w.status_vi == "Cần luyện thêm"
        assert "cần luyện thêm" in w.reason_vi.lower()
        assert not FORBIDDEN_CHILD_WORDS.search(w.reason_vi)
        assert not FORBIDDEN_CHILD_WORDS.search(w.status_vi)
        assert not FORBIDDEN_CHILD_WORDS.search(w.name_vi)


# ---------- 2. Hàm thuần C2: build_weekly_letter ----------


def test_weekly_letter_no_invented_numbers_and_word_limit():
    prof = DummyProfile(age_group="adult", buddy_kind="turtle", buddy_name="Pikachu")
    trend = TrendComparison("improving", "tiến bộ", 3, 6)
    rep = build_weakness_report(
        prof,
        [MasteryRowInput("gram-en-a1-articles-003", 0.25, "Articles")],
        [ErrorEventInput("article", NOW - timedelta(days=1)), ErrorEventInput("article", NOW - timedelta(days=2))],
        NOW,
    )
    letter = build_weekly_letter(
        user_id="user-fixed-123",
        profile=prof,
        active_days_7d=4,
        total_exercises_7d=11,
        trend_14d=trend,
        top_weakness=rep.weaknesses[0],
        now=NOW,
    )
    # Chỉ dùng đúng tên 3 nhân vật gốc (Rùa Bảo cho turtle), không lộ tên bản quyền "Pikachu"
    assert letter.buddy_name == "Rùa Bảo"
    assert "Pikachu" not in letter.body_vi
    assert letter.word_count <= MAX_WORDS_ADULT
    # Mọi con số xuất hiện trong thư phải thuộc đúng tập dữ liệu thật {4, 11}
    numbers_in_text = {int(n) for n in re.findall(r"\d+", letter.body_vi)}
    assert numbers_in_text == {4, 11}
    assert "tiến bộ" in letter.body_vi
    assert letter.next_path == "/practice?error=article&size=5"


def test_weekly_letter_inactive_week_gentle_and_no_missed_day_count():
    letter = build_weekly_letter(
        user_id="u-inactive",
        profile=DummyProfile(age_group="adult", buddy_kind="bunny"),
        active_days_7d=0,
        total_exercises_7d=0,
        trend_14d=TrendComparison("insufficient_data", "chưa đủ dữ liệu", 0, 0),
        now=NOW,
    )
    assert letter.buddy_name == "Thỏ Bông"
    assert letter.has_activity is False
    assert re.findall(r"\d+", letter.body_vi) == []
    assert "đã nghỉ" not in letter.body_vi.lower()
    assert letter.word_count <= MAX_WORDS_ADULT


def test_weekly_letter_child_positive_only_and_rotates_deterministically():
    child = DummyProfile(age_group="child", buddy_kind="dino")
    rep = build_weakness_report(
        child,
        [],
        [ErrorEventInput("article", NOW - timedelta(days=1)), ErrorEventInput("article", NOW - timedelta(days=2))],
        NOW,
    )
    l1 = build_weekly_letter(
        user_id="child-1",
        profile=child,
        active_days_7d=3,
        total_exercises_7d=7,
        trend_14d=TrendComparison("insufficient_data", "chưa đủ dữ liệu", 2, 0),
        top_weakness=rep.weaknesses[0],
        recommended_lesson_id="gram-en-a1-be-001",
        now=NOW,
    )
    l1_same = build_weekly_letter(
        user_id="child-1",
        profile=child,
        active_days_7d=3,
        total_exercises_7d=7,
        trend_14d=TrendComparison("insufficient_data", "chưa đủ dữ liệu", 2, 0),
        top_weakness=rep.weaknesses[0],
        recommended_lesson_id="gram-en-a1-be-001",
        now=NOW,
    )
    l_next_week = build_weekly_letter(
        user_id="child-1",
        profile=child,
        active_days_7d=3,
        total_exercises_7d=7,
        trend_14d=TrendComparison("insufficient_data", "chưa đủ dữ liệu", 2, 0),
        top_weakness=rep.weaknesses[0],
        recommended_lesson_id="gram-en-a1-be-001",
        now=NOW + timedelta(days=7),
    )
    assert l1 == l1_same
    assert l1.template_index != l_next_week.template_index
    assert select_template_index("child-1", 2026, 49) != select_template_index("child-1", 2026, 50)
    assert l1.word_count <= MAX_WORDS_CHILD
    assert not FORBIDDEN_CHILD_WORDS.search(l1.body_vi)
    assert "mạo từ" not in l1.body_vi.lower()  # không nhắc điểm yếu với trẻ em
    assert l1.next_path == "/learn?topic=gram-en-a1-be-001"
    assert {int(n) for n in re.findall(r"\d+", l1.body_vi)} == {3, 7}


# ---------- 3. Hàm thuần C3: build_error_minilesson ----------


def test_minilesson_valid_and_unknown_codes():
    for code in get_language_config("en").error_type_ids:
        if code == "other":
            assert build_error_minilesson(code) is None
            continue
        ml = build_error_minilesson(code, age_group="child")
        assert ml is not None
        assert ml["label_tag"] == "gợi ý"
        assert len(ml["examples"]) == 2
        assert ml["practice_path"] == f"/practice?error={code}&size=5"
        assert not FORBIDDEN_CHILD_WORDS.search(ml["rule_vi"])

    assert build_error_minilesson("unknown_made_up_code") is None
    assert build_error_minilesson("../etc/passwd") is None


# ---------- 4. API & bảo mật quyền, cờ cấu hình, đường eval ----------


@pytest.fixture
def reports_on(client, monkeypatch):
    def _apply(**overrides):
        settings = get_settings().model_copy(
            update={"weakness_report_enabled": True, "weekly_letter_enabled": True, **overrides}
        )
        client.app.state.limits = AppLimits(settings)
        monkeypatch.setattr("app.services.reports.get_settings", lambda: settings)
        monkeypatch.setattr("app.api.routes.system.get_settings", lambda: settings)
        return settings

    return _apply


def test_flags_default_on_off_closes_routes_and_eval_forces_off(client, register_and_login, monkeypatch):
    import eval_freeze
    from app.core.config import Settings

    # Bật mặc định từ 2026-12-13 (chủ dự án quyết định); khi tắt thì route đóng; đường eval luôn ép tắt.
    assert Settings.model_fields["weakness_report_enabled"].default is True
    assert Settings.model_fields["weekly_letter_enabled"].default is True
    default_s = get_settings().model_copy(update={"weakness_report_enabled": False, "weekly_letter_enabled": False})
    for mod in ("app.services.reports", "app.api.routes.system"):
        monkeypatch.setattr(f"{mod}.get_settings", lambda: default_s)

    h = register_and_login("rep-off@example.com")
    assert client.get("/api/v1/learn/weakness-report", headers=h).status_code == 404
    assert client.get("/api/v1/learn/weekly-letter", headers=h).status_code == 404
    assert client.get("/api/v1/learn/error-minilesson?error=article", headers=h).status_code == 404

    st = client.get("/api/v1/system/status").json()["features"]
    assert st["weakness_report"] is False and st["weekly_letter"] is False

    forced_on = default_s.model_copy(update={"weakness_report_enabled": True, "weekly_letter_enabled": True})
    monkeypatch.setattr("app.core.config.get_settings", lambda: forced_on)
    ev = eval_freeze.eval_settings()
    assert ev.weakness_report_enabled is False
    assert ev.weekly_letter_enabled is False


def test_endpoints_require_auth_isolate_user_data_and_404_unknown_error(client, db_session, register_and_login, reports_on):
    reports_on()
    assert client.get("/api/v1/learn/weakness-report").status_code == 401
    assert client.get("/api/v1/learn/weekly-letter").status_code == 401
    assert client.get("/api/v1/learn/error-minilesson?error=article").status_code == 401

    h_alice = register_and_login("alice-rep@example.com")
    h_bob = register_and_login("bob-rep@example.com")

    alice = db_session.scalar(select(User).where(User.email == "alice-rep@example.com"))
    bob = db_session.scalar(select(User).where(User.email == "bob-rep@example.com"))
    db_session.get(LearnerProfile, alice.user_id).age_group = "adult"
    db_session.get(LearnerProfile, bob.user_id).age_group = "adult"

    now = limits_module.utcnow()
    # Dữ liệu chỉ thuộc về Bob
    db_session.add(TopicMastery(user_id=bob.user_id, language_code="en", document_id="gram-en-a1-articles-003", mastery=0.20, attempts=4, correct=1, last_attempt_at=now))
    for i in range(4):
        db_session.add(ErrorEvent(user_id=bob.user_id, language_code="en", error_type="article", source="exercise", created_at=now - timedelta(hours=i + 1)))
    db_session.add(DictationAttempt(user_id=bob.user_id, language_code="en", pair_id="p1", user_text="hi", score=1.0, is_correct=True, created_at=now))
    db_session.flush()

    # Alice phải nhận báo cáo người mới rỗng và thư tuần không hoạt động (không lọt dữ liệu của Bob)
    rep_alice = client.get("/api/v1/learn/weakness-report", headers=h_alice).json()
    assert rep_alice["is_empty"] is True and rep_alice["weaknesses"] == []
    let_alice = client.get("/api/v1/learn/weekly-letter", headers=h_alice).json()
    assert let_alice["has_activity"] is False and let_alice["total_exercises_7d"] == 0

    # Bob thấy đúng lỗi article của mình và 1 bài làm trong tuần
    rep_bob = client.get("/api/v1/learn/weakness-report", headers=h_bob).json()
    assert rep_bob["is_empty"] is False
    assert rep_bob["weaknesses"][0]["error_code"] == "article"
    let_bob = client.get("/api/v1/learn/weekly-letter", headers=h_bob).json()
    assert let_bob["has_activity"] is True and let_bob["total_exercises_7d"] == 1

    # Minilesson hợp lệ vs mã lạ
    ok_ml = client.get("/api/v1/learn/error-minilesson?error=article", headers=h_bob)
    assert ok_ml.status_code == 200 and len(ok_ml.json()["examples"]) == 2
    bad_ml = client.get("/api/v1/learn/error-minilesson?error=secret_internal_code", headers=h_bob)
    assert bad_ml.status_code == 404
    assert "secret_internal_code" not in bad_ml.text
