"""Ví dụ soạn sẵn cho thẻ học nhanh: đủ 33 bài, chỉ câu đã duyệt mới hiện, duyệt bằng Excel."""
from __future__ import annotations

import importlib.util
import json
from collections import Counter

from app.core.config import PROJECT_ROOT
from app.learning import lesson_cards
from app.retrieval.corpus import load_lessons


def _tool():
    spec = importlib.util.spec_from_file_location("lesson_examples_xlsx", PROJECT_ROOT / "scripts" / "lesson_examples_xlsx.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    return tool


def test_every_lesson_has_three_clean_examples() -> None:
    tool = _tool()
    data = tool.read()
    per_lesson = Counter(ex["lesson_id"] for ex in data["examples"])
    assert set(per_lesson) == {x.document_id for x in load_lessons("en")}
    assert set(per_lesson.values()) == {3}
    for ex in data["examples"]:
        assert ex["review_status"] in {"unreviewed", "approved", "rejected"}
        assert tool.check_example(ex["en"], ex["vi"]) == [], ex
    assert len({ex["en"] for ex in data["examples"]}) == len(data["examples"])  # không trùng câu


def _write(tmp_path, statuses: list[str]):
    path = tmp_path / "examples.json"
    items = [{"lesson_id": "L1", "en": f"Sentence {i}.", "vi": f"Câu {i}.", "review_status": s} for i, s in enumerate(statuses)]
    path.write_text(json.dumps({"examples": items}, ensure_ascii=False), encoding="utf-8")
    return path


def test_only_approved_examples_are_shown(tmp_path) -> None:
    path = _write(tmp_path, ["approved", "unreviewed", "rejected"])
    assert [e["en"] for e in lesson_cards._load_examples(path)["L1"]] == ["Sentence 0."]
    shown = lesson_cards._load_examples(path, include_unreviewed=True)["L1"]
    assert [e["en"] for e in shown] == ["Sentence 0.", "Sentence 1."]  # câu LOẠI không bao giờ hiện


def test_card_uses_reviewed_examples_only(monkeypatch, tmp_path) -> None:
    lesson_id = "gram-en-a1-articles-003"
    monkeypatch.setattr(lesson_cards.get_settings(), "show_unreviewed_content", False)

    monkeypatch.setattr(lesson_cards, "EXAMPLES_PATH", _write(tmp_path, ["unreviewed"]))
    card = lesson_cards.build_quick_lesson_card(lesson_id)
    assert card["examples"] == [] and "ví dụ trên" not in card["memory_tip_vi"]

    path = tmp_path / "ok.json"
    path.write_text(json.dumps({"examples": [{"lesson_id": lesson_id, "en": "I have a cat.", "vi": "Tôi có một con mèo.", "review_status": "approved"}]}, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(lesson_cards, "EXAMPLES_PATH", path)
    card = lesson_cards.build_quick_lesson_card(lesson_id)
    assert card["examples"] == [{"en": "I have a cat.", "vi": "Tôi có một con mèo."}]
    assert "ví dụ trên" in card["memory_tip_vi"]



def test_excel_review_round_trip(tmp_path) -> None:
    tool = _tool()
    file, data = tmp_path / "duyet.xlsx", tool.read()
    for ex in data["examples"]:
        ex["review_status"] = "unreviewed"
    pack = tool.build_pack(data)
    assert len(pack.rows) == 99
    pack.rows[0]["KET_QUA"], pack.rows[1]["KET_QUA"] = "ĐẠT", "LOẠI"
    pack.rows[2]["Dich_tieng_Viet"] = "Bản dịch đã sửa."
    tool.write_pack(pack, file)
    assert tool.apply(data, file) == []
    first, second, third = data["examples"][:3]
    assert (first["review_status"], second["review_status"], third["review_status"]) == ("approved", "rejected", "unreviewed")
    assert third["vi"] == "Bản dịch đã sửa."

    pack.rows[0]["Cau_tieng_Anh"] = "Câu tiếng Việt chen vào."
    tool.write_pack(pack, file)
    assert "Dòng 2" in tool.apply(tool.read(), file)[0]

    pack.rows[0]["Cau_tieng_Anh"], pack.rows[0]["STT"] = "I am a student.", "9"
    tool.write_pack(pack, file)
    assert "không có câu" in tool.apply(tool.read(), file)[0]
