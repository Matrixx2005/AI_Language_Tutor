"""Gợi ý sửa lỗi chưa duyệt KHÔNG hiện cho người học (sau đăng ký).

Hiện khi: file YAML approved, HOẶC SHOW_UNREVIEWED_CONTENT=true, HOẶC mã đã ĐẠT trong data/review/error_hints_review_v1.json
mà YAML vẫn y hệt lúc duyệt. Không gọi LLM, không DB.
"""
import json
import re
from pathlib import Path

import pytest

from app.core.config import get_settings
from app.learning import error_hints as eh
from app.learning.weakness_report import build_error_minilesson
from app.llm.tutor_week12 import explain_not_understood
from app.services import teacher

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def visibility(monkeypatch):
    """visibility(flag=False, approved=()) — đặt cờ và danh sách mã đã duyệt, không đụng .env hay file thật."""

    def _set(flag: bool = False, approved=()):
        settings = get_settings().model_copy(update={"show_unreviewed_content": flag})
        monkeypatch.setattr(eh, "get_settings", lambda: settings)
        monkeypatch.setattr(eh, "approved_hint_codes", lambda: frozenset(approved))
        monkeypatch.setattr(eh, "_file_review_status", lambda: "unreviewed")

    return _set


def test_hidden_by_default(visibility):
    visibility()
    assert eh.get_visible_error_hint("article") is None
    assert eh.get_error_hint("article").hint_l1_vi  # bản thô vẫn có cho script làm phiếu duyệt


def test_flag_or_per_code_approval_shows(visibility):
    visibility(flag=True)
    assert eh.get_visible_error_hint("article") is not None
    visibility(approved={"article"})
    assert eh.get_visible_error_hint("article") is not None
    assert eh.get_visible_error_hint("preposition") is None


def test_retry_flow_hides_text_but_keeps_logic(visibility):
    visibility(flag=True)
    shown = [eh.evaluate_retry_step(i, False, "article") for i in (1, 2, 3)]
    visibility()
    hidden = [eh.evaluate_retry_step(i, False, "article") for i in (1, 2, 3)]
    assert all(d.hint_vi for d in shown) and shown[2].explain_vi
    assert all(d.hint_vi == "" and d.explain_vi == "" for d in hidden)
    strip = lambda d: (d.is_final, d.can_retry, d.reveal_solution, d.record_mastery, d.record_error_event, d.hint_level)  # noqa: E731
    assert [strip(d) for d in hidden] == [strip(d) for d in shown]


def test_minilesson_uses_reviewed_lesson_card_when_hidden(visibility):
    visibility()
    ml = build_error_minilesson("article")
    hint = eh.get_error_hint("article")
    assert ml["rule_vi"] and hint.explain_vi not in ml["rule_vi"] and hint.hint_l2_vi not in ml["rule_vi"]
    assert ml["tip_vi"] == ""
    visibility(approved={"article"})
    assert hint.explain_vi in build_error_minilesson("article")["rule_vi"]


def test_tutor_not_understood_skips_unreviewed_hint(visibility):
    hint = eh.get_error_hint("article")
    visibility()
    for tier in (1, 2):
        out = explain_not_understood(tier, error_type="article")
        assert hint.explain_vi not in out["message_vi"] and hint.hint_l2_vi not in out["message_vi"]
        assert all(hint.hint_l2_vi != e.get("en") for e in out["examples"])
    visibility(flag=True)
    assert hint.explain_vi in explain_not_understood(1, error_type="article")["message_vi"]


def test_teacher_fallback_explanation_empty_when_hidden(visibility):
    visibility()
    assert teacher._visible_hint_l2("article") == ""
    visibility(approved={"article"})
    assert teacher._visible_hint_l2("article") == eh.get_error_hint("article").hint_l2_vi


def review_file(tmp_path, yaml_text, items, sha=None):
    src = tmp_path / "hints.yaml"
    src.write_bytes(yaml_text.encode("utf-8"))
    review = tmp_path / "review.json"
    review.write_text(json.dumps({"source_sha256": sha or eh._sha256_text(src), "items": items}), encoding="utf-8")
    return src, review


def test_approved_codes_from_review_file(tmp_path):
    items = [{"id": "article", "result": "approved"}, {"id": "preposition", "result": "edit"}, {"id": "other", "result": "unreviewed"}]
    src, review = review_file(tmp_path, "error_hints: {}\n", items)
    assert eh.approved_hint_codes.__wrapped__(src, review) == {"article"}  # "edit" chưa hiện tới khi câu sửa vào YAML


def test_yaml_changed_after_review_hides_again(tmp_path):
    src, review = review_file(tmp_path, "error_hints: {}\n", [{"id": "article", "result": "approved"}], sha="0" * 64)
    assert eh.approved_hint_codes.__wrapped__(src, review) == frozenset()


def test_missing_or_broken_review_file_hides(tmp_path):
    src = tmp_path / "hints.yaml"
    src.write_text("x: 1\n", encoding="utf-8")
    assert eh.approved_hint_codes.__wrapped__(src, tmp_path / "khong_co.json") == frozenset()
    (tmp_path / "hong.json").write_text("{not json", encoding="utf-8")
    assert eh.approved_hint_codes.__wrapped__(src, tmp_path / "hong.json") == frozenset()


def test_sha_matches_review_script():
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    import review_common as rc

    assert eh._sha256_text(eh.ERROR_HINTS_PATH) == rc.sha256_text(eh.ERROR_HINTS_PATH)


def test_app_code_never_shows_raw_hints():
    """Chặn chỗ hiển thị mới gọi thẳng get_error_hint (bản chưa lọc)."""
    offenders = []
    for path in (ROOT / "backend" / "app").rglob("*.py"):
        if path.name == "error_hints.py":
            continue
        if re.search(r"\bget_error_hint\b|\bload_error_hints\b", path.read_text(encoding="utf-8")):
            offenders.append(str(path.relative_to(ROOT)))
    assert offenders == []
