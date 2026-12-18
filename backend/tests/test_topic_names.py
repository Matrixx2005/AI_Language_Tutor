"""Chế độ tiếng Việt không lẫn tên bài/chủ đề tiếng Anh (vd. "Luyện lỗi: present simple")."""
import json

from app.core.config import PROJECT_ROOT
from app.learning.display_names import lesson_name, lesson_names, localize_explanation, names_vi, topic_name
from app.learning.lesson_cards import build_quick_lesson_card
from app.retrieval.corpus import load_lessons


def test_every_lesson_has_its_own_vietnamese_name():
    names = names_vi("en")[0]
    assert set(names) == {x.document_id for x in load_lessons("en")}
    assert len(set(names.values())) == len(names)
    for x in load_lessons("en"):
        assert topic_name("en", x.topic) == lesson_name("en", x.document_id) == names[x.document_id] != x.title


def test_every_placement_topic_has_a_vietnamese_name():
    raw = json.loads((PROJECT_ROOT / "data/evaluation/placement_v1.json").read_text(encoding="utf-8"))
    topics = {q["topic"] for q in (raw if isinstance(raw, list) else raw["questions"])}
    assert topics and not [t for t in topics if topic_name("en", t) == t]


def test_unknown_names_are_kept_and_never_raise():
    assert topic_name("en", "Từ vựng: Màu sắc") == "Từ vựng: Màu sắc"
    assert topic_name("xx", "verb be") == "verb be"
    assert lesson_name("en", "gram-en-a1-none-999") == "gram-en-a1-none-999"
    assert lesson_names("xx") == {}


def test_related_lesson_in_explanation_is_translated():
    assert localize_explanation("en", "Câu mẫu: You are a good cook. Bài ngữ pháp liên quan: A, an, and the.") == (
        "Câu mẫu: You are a good cook. Bài ngữ pháp liên quan: Mạo từ a, an, the.")
    assert localize_explanation("en", "Dùng 'is' với 'she'.") == "Dùng 'is' với 'she'."


def test_quick_card_title_and_language_api_use_vietnamese(client):
    assert build_quick_lesson_card("gram-en-a1-present-simple-002")["title"] == "Thì hiện tại đơn"
    lessons = {x["document_id"]: x["title"] for x in client.get("/api/v1/languages/en").json()["lessons"]}
    assert lessons == lesson_names("en") and lessons["gram-en-a1-be-001"].startswith("Động từ to be")
