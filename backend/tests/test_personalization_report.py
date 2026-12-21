"""Tuần 17 (Phần C): báo cáo cá nhân hóa — chỉ đọc, ẩn danh, che nhóm nhỏ, có nhãn. DB test, 0 LLM."""
from __future__ import annotations

from scripts import personalization_report as pr
from tests.test_selection_log import API, PASSWORD, _ex, _only_approved, _uid


def _r(u, **kw) -> pr.EventRow:
    base = dict(user_key=u, source="exercises_next", reason_code="practice", superseded=False, answered=False,
                first_try_correct=None, elapsed_ms=None, used_hint=None)
    return pr.EventRow(**{**base, **kw})


def test_small_groups_are_masked_and_numbers_hidden():
    rows = [_r(f"u{i}", answered=True, first_try_correct=True, elapsed_ms=1000) for i in range(4)]
    g = pr.summarize_groups(rows)[("exercises_next", "practice")]
    assert g == {"users": 4, "masked": True}
    text = pr.render(pr.summarize_groups(rows), pr.mastery_change([]), pr.confidence_buckets([], 3.0))
    assert pr.TOO_FEW in text and "100.0%" not in text and "1000" not in text


def test_group_numbers_exclude_superseded_from_denominator():
    rows = [_r(f"u{i}", answered=True, first_try_correct=i % 2 == 0, elapsed_ms=1000 * (i + 1), used_hint=i == 0) for i in range(5)]
    rows += [_r("u0", superseded=True) for _ in range(10)]  # tải lại trang 10 lần
    rows += [_r("u1")]  # một lần chọn thật mà không làm
    g = pr.summarize_groups(rows)[("exercises_next", "practice")]
    assert g["users"] == 5 and g["rows"] == 16 and g["superseded"] == 10
    assert g["done_rate"] == round(5 / 6, 4)  # không phải 5/16
    assert g["done_rate_all"] == round(5 / 16, 4)  # mẫu số đủ, kể cả dòng bị thay thế
    assert g["first_try_correct_rate"] == 0.6 and g["elapsed_median_ms"] == 3000 and g["hint_rate"] == 0.2


def test_mastery_and_confidence_are_masked_below_five_users():
    pairs = [pr.MasteryPair(f"u{i}", 0.2, 0.5 + i / 100) for i in range(4)]
    assert pr.mastery_change(pairs)["masked"] is True
    pairs.append(pr.MasteryPair("u4", 0.4, 0.3))
    m = pr.mastery_change(pairs)
    assert m["masked"] is False and m["before_mean"] == 0.24 and m["change_median"] == 0.31
    conf = pr.confidence_buckets([(f"u{i}", n) for i, n in enumerate([0, 1, 3, 9, 30])], 3.0)
    assert conf["buckets"] == {"< 0,50": 2, "0,50–0,75": 1, "≥ 0,75": 2}
    assert pr.confidence_buckets([("u0", 5)], 3.0)["masked"] is True


def test_collect_and_render_are_anonymous(client, register_and_login, db_session, monkeypatch):
    _only_approved(monkeypatch)
    db_session.add_all([_ex(f"pr{i}") for i in range(2)])
    db_session.flush()
    secrets_seen = []
    for i in range(5):
        email = f"pr-user-{i}@example.com"
        headers = register_and_login(email, PASSWORD)
        secrets_seen += [email, str(_uid(db_session, email))]
        for _ in range(2):  # tải lại → 1 dòng bị thay thế mỗi người
            ex_id = client.get(f"{API}/exercises/next", headers=headers).json()["exercise_id"]
        assert client.post(f"{API}/exercises/{ex_id}/attempts", headers=headers, json={"answer": {"text": "is"}}).status_code == 201
    rows, pairs, conf = pr.collect(db_session, b"muoi-chay-nay")
    mine = [r for r in rows if r.source == "exercises_next"]
    groups = pr.summarize_groups(mine)
    (g,) = [v for (src, _), v in groups.items() if src == "exercises_next"]
    assert g["users"] == 5 and g["masked"] is False and g["superseded"] == 5 and g["done_rate"] == 1.0
    text = pr.render(groups, pr.mastery_change(pairs), pr.confidence_buckets(conf, 3.0))
    assert text.startswith("NHÃN: ") and text.rstrip().endswith(pr.LABEL)
    for s in secrets_seen:
        assert s not in text
    assert all(len(r.user_key) == 16 for r in rows)
    assert pr.user_key(secrets_seen[1], b"a") != pr.user_key(secrets_seen[1], b"b")  # muối mỗi lần chạy khác → không nối được


def test_main_reads_test_db_in_read_only_mode(capsys):
    assert pr.main(["--db", "test"]) == 0
    out = capsys.readouterr().out
    assert "_test (chỉ đọc)" in out and pr.LABEL in out


def test_shown_sources_report_full_denominator_so_ignored_replaced_items_count():
    """Gợi ý bị phớt lờ rồi bị thay thế phải vẫn là "chưa làm" ở done_rate_all (không bị loại khỏi mẫu số)."""
    rows = [_r(f"u{i}", source="recommendation", reason_code="fix_weak", answered=(i < 2)) for i in range(5)]
    rows += [_r(f"u{i}", source="recommendation", reason_code="fix_weak", superseded=True) for i in range(5)]  # bị phớt lờ + thay thế
    g = pr.summarize_groups(rows)[("recommendation", "fix_weak")]
    assert g["done_rate_all"] == 0.2  # 2/10
    assert g["done_rate"] == round(2 / 5, 4)  # loại dòng thay thế → thổi phồng lên 0,4
    text = pr.render(pr.summarize_groups(rows), pr.mastery_change([]), pr.confidence_buckets([], 3.0))
    header = next(ln for ln in text.splitlines() if ln.lstrip().startswith("nguồn"))
    assert "làm(tất cả)" in header and "20.0%" in text  # cột nằm ở dòng tiêu đề, không chỉ ở lời lưu ý
