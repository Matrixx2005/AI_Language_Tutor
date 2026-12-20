"""Phiếu duyệt bài dịch: đúng định dạng apply_reviewed_xlsx.py đọc được; cảnh báo tự động."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import apply_reviewed_xlsx as arx  # noqa: E402
import export_translate_review as etr  # noqa: E402
from review_xlsx import has_any_answer, write_pack  # noqa: E402

PAYLOAD = {"source_vi": "Tôi có một quả táo."}
KEY = {"reference": "I have an apple.", "rubric": ["Dùng 'an' trước nguyên âm"]}


def row(n=1, **extra):
    de, da = arx.render_display_fields("translate_vi_en", PAYLOAD, KEY)
    return {"STT": str(n), "exercise_id": "00000000-0000-0000-0000-00000000000%d" % n, "Cấp": "A1", "Bài học": "Articles",
            "Nguồn": "gemini", etr.DE: de, etr.DA: da, etr.GT: "Giải thích.", "Cảnh báo tự động": "", "Số lượt làm": "0", **extra}


def test_sheet_is_readable_by_apply_tool_and_round_trips(tmp_path):
    path = tmp_path / "p.xlsx"
    pack = etr.build_pack([row(1), row(2)])
    write_pack(pack, path)
    rows = arx.load_xlsx_rows(path)  # đọc sheet "Bài tập"
    assert [r["exercise_id"] for r in rows] == [row(1)["exercise_id"], row(2)["exercise_id"]]
    parsed = arx.parse_display_to_structured("translate_vi_en", rows[0][etr.DE], rows[0][etr.DA], rows[0][etr.GT] or "", PAYLOAD, KEY)
    assert parsed.answer_key == KEY and parsed.prompt_payload["source_vi"] == PAYLOAD["source_vi"]
    assert not has_any_answer(path, pack)


def test_filled_decision_blocks_overwrite(tmp_path):
    path = tmp_path / "p.xlsx"
    pack = etr.build_pack([row(1, quyet_dinh="Giữ")])
    write_pack(pack, path)
    assert has_any_answer(path, etr.build_pack([row(1)]))


def test_warnings():
    assert etr.warnings("Tôi có một quả táo.", "I have an apple.", ["x"], "y", 0) == []
    w = etr.warnings("", "i have an apple", [], "", 3)
    assert {"đề trống", "thiếu tiêu chí chấm", "thiếu giải thích"} <= set(w)
    assert any("chưa viết hoa" in x for x in w) and any("3 lượt làm" in x for x in w)
    assert "đề có vẻ không phải tiếng Việt" in etr.warnings("I have an apple.", "I have an apple.", ["x"], "y", 0)
