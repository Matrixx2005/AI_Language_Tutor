"""Phiếu duyệt bài tập: đúng định dạng apply_reviewed_xlsx.py đọc được, cảnh báo tự động, báo trước dòng sẽ bị từ chối."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import apply_reviewed_xlsx as arx  # noqa: E402
import export_exercise_review as eer  # noqa: E402
from review_xlsx import has_any_answer, write_pack  # noqa: E402

SAMPLES = {
    "translate_vi_en": ({"source_vi": "Tôi có một quả táo."}, {"reference": "I have an apple.", "rubric": ["Dùng 'an'"]}),
    "mcq": ({"question": "I have ___ apple.", "options": ["a", "an", "the", "some"]}, {"answer": "an"}),
    "cloze": ({"sentence": "She is ___ engineer."}, {"accepted": ["an"]}),
    "fix_the_sentence": ({"tokens": ["She", "are", "happy"], "choices": ["is", "are"], "wrong_index": 1}, {"accepted_replacements": ["is"]}),
}


def row(t, n=1, **extra):
    payload, key = SAMPLES[t]
    de, da = arx.render_display_fields(t, payload, key)
    return {"STT": str(n), "exercise_id": f"00000000-0000-0000-0000-00000000000{n}", "Dạng bài": eer.TYPES[t][0], "Đối tượng": "Người lớn",
            "Cấp": "A1", "Bài học": "Articles", "Nguồn": "gemini", eer.DE: de, eer.DA: da, eer.GT: "Giải thích.",
            "Cảnh báo tự động": "", "Số lượt làm": "0", **extra}


def test_every_supported_type_has_a_display_format():
    assert set(eer.TYPES) == {"mcq", "cloze", "reorder", "error_correction", "translate_vi_en", "true_false",
                              "listen_choose", "word_order_kids", "fix_the_sentence"}


def test_sheet_is_readable_by_apply_tool_and_round_trips(tmp_path):
    path = tmp_path / "p.xlsx"
    pack = eer.build_pack([row("translate_vi_en", 1), row("mcq", 2)], ["translate_vi_en", "mcq"], "t")
    write_pack(pack, path)
    rows = arx.load_xlsx_rows(path)  # sheet "Bài tập"
    assert [r["exercise_id"] for r in rows] == [row("mcq", 1)["exercise_id"], row("mcq", 2)["exercise_id"]]
    payload, key = SAMPLES["translate_vi_en"]
    parsed = arx.parse_display_to_structured("translate_vi_en", rows[0][eer.DE], rows[0][eer.DA], rows[0][eer.GT] or "", payload, key)
    assert parsed.answer_key == key
    assert not has_any_answer(path, pack)
    assert any(name.startswith("Khuôn: Trắc nghiệm") for name, _ in pack.guide)


def test_filled_decision_blocks_overwrite(tmp_path):
    path = tmp_path / "p.xlsx"
    write_pack(eer.build_pack([row("mcq", quyet_dinh="Giữ")], ["mcq"], "t"), path)
    assert has_any_answer(path, eer.build_pack([row("mcq")], ["mcq"], "t"))


@pytest.mark.parametrize("attempts, expected", [(0, False), (2, True)])
def test_warns_when_keep_would_be_refused(attempts, expected):
    payload, key = SAMPLES["fix_the_sentence"]  # công cụ áp dụng chuyển wrong_index sang đáp án
    de, da = arx.render_display_fields("fix_the_sentence", payload, key)
    assert bool(eer.apply_would_refuse("fix_the_sentence", payload, key, de, da, "Giải thích.", attempts)) is expected
    assert eer.apply_would_refuse("fix_the_sentence", payload, key, de, da, "", 0)  # thiếu giải thích cũng bị từ chối


def test_unchanged_rule_types_are_not_flagged():
    for t in ("mcq", "cloze", "translate_vi_en"):
        payload, key = SAMPLES[t]
        de, da = arx.render_display_fields(t, payload, key)
        assert eer.apply_would_refuse(t, payload, key, de, da, "Giải thích.", 5) == ""


def test_warnings():
    payload, key = SAMPLES["translate_vi_en"]
    assert eer.warnings("translate_vi_en", payload, key, "de", "da", "y", 0) == []
    w = eer.warnings("translate_vi_en", {"source_vi": ""}, {"reference": "i have an apple", "rubric": []}, "de", "da", "", 3)
    assert {"đề trống", "thiếu tiêu chí chấm", "thiếu giải thích"} <= set(w)
    assert any("chưa viết hoa" in x for x in w) and any("3 lượt làm" in x for x in w)
    assert "câu không có chỗ trống '___'" in eer.warnings("cloze", {"sentence": "She is engineer."}, {"accepted": ["an"]}, "d", "a", "y", 0)
    assert "có lựa chọn trùng nhau" in eer.warnings("mcq", {"options": ["a", "A", "b", "c"]}, {}, "d", "a", "y", 0)


@pytest.mark.parametrize("tokens,accepted,attempts,expect", [
    (["new", "are", "These", "shoes"], ["These shoes are new"], 0, "thêm vào 'Đáp án đúng'"),
    (["new", "are", "These", "shoes"], ["These shoes are new"], 3, "ghi vào 'Ghi chú của bạn'"),
    (["am", "I", "here"], ["I am here"], 0, None),  # < 4 từ: ít khả năng có cách xếp khác
    (["new", "are", "These", "shoes"], ["These shoes are new", "These are new shoes"], 0, None),  # đã có 2 cách: cảnh báo cũ
])
def test_single_answer_reorder_asks_reviewer_for_other_orders(tokens, accepted, attempts, expect):
    """2026-12-20: bài xếp câu chỉ có 1 đáp án từng chấm sai câu đúng → phiếu nhắc người duyệt tìm cách xếp khác."""
    w = [x for x in eer.warnings("reorder", {"tokens": tokens}, {"accepted": accepted}, "d", "a", "y", attempts)
         if x.startswith("chỉ 1 cách xếp")]
    assert (w and expect in w[0]) if expect else w == []
