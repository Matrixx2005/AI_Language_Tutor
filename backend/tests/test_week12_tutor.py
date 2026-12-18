"""Tuần 12 (Mục 4): Test gia sư nhóm tuổi child, quick replies (0 LLM) và 3 tầng 'Chưa hiểu'."""
from __future__ import annotations

from app.llm.tutor_week12 import (
    build_quick_replies,
    check_child_tutor_response,
    explain_not_understood,
    load_child_tutor_prompt,
    select_tutor_tone_prefix,
)


def test_child_prompt_and_response_validator() -> None:
    prompt = load_child_tutor_prompt()
    assert "tối đa 3 câu" in prompt.lower()
    assert select_tutor_tone_prefix("child") == prompt
    assert select_tutor_tone_prefix("teen") is None
    assert select_tutor_tone_prefix("adult") is None

    good = (
        "Em chọn chủ ngữ 'She' rất đúng rồi! "
        "Với 'She', mình thêm 's' vào sau động từ nhé. "
        "Ví dụ: 'She plays football.' (Cô ấy chơi bóng đá.) "
        "Em thử ghép lại câu với từ 'read' xem sao?"
    )
    assert check_child_tutor_response(good) == []

    # Từ nặng nề / lộ prompt / thiếu ví dụ / quá dài -> bị chặn
    assert check_child_tutor_response("Em làm sai rồi, phải sửa đi.")
    assert check_child_tutor_response("Theo tutor_child.md và quy tắc bắt buộc: ví dụ 'a'.")
    assert check_child_tutor_response("Câu này dùng hình thái cú pháp đặc biệt. Ví dụ: 'a'.")
    assert check_child_tutor_response("Em làm tốt lắm. Cố gắng lên nhé.")


def test_quick_replies_deterministic_and_not_understood_3_tiers() -> None:
    for mode in ("explain_attempt", "free_chat", "grammar_qa", "unknown_mode"):
        replies = build_quick_replies(mode)
        assert 2 <= len(replies) <= 3
        for r in replies:
            assert set(r.keys()) == {"id", "label_vi", "action"}

    # Hết quota LLM (llm_available=False) -> cả 3 tầng đều rơi về thẻ học nhanh tất định
    lesson_id = "gram-en-a1-articles-003"
    t1 = explain_not_understood(1, lesson_id=lesson_id, llm_available=False)
    assert t1["tier"] == 1 and t1["fallback_used"] is True and t1["source"] == "deterministic_card"
    assert t1["message_vi"]

    t2 = explain_not_understood(2, lesson_id=lesson_id, llm_available=False)
    assert t2["tier"] == 2 and t2["fallback_used"] is True and t2["source"] == "deterministic_card"
    # Bài chưa có ví dụ soạn sẵn: không đưa ví dụ cố định lạc đề (trước đây là "She plays football").
    assert all(e["en"] for e in t2["examples"]) and "She plays" not in t2["message_vi"]

    t3 = explain_not_understood(3, lesson_id=lesson_id, llm_available=False)
    assert t3["tier"] == 3 and t3["fallback_used"] is True and t3["lesson_card"] is not None
    assert t3["lesson_card"]["lesson_id"] == lesson_id


def test_week12_tutor_endpoints_and_profile_age_group(client, register_and_login) -> None:
    headers = register_and_login("w12_tutor@example.com")

    # 1) Quick replies API (0 LLM)
    r_qr = client.get("/api/v1/chat/quick-replies?tutor_mode=explain_attempt", headers=headers)
    assert r_qr.status_code == 200
    assert len(r_qr.json()["quick_replies"]) == 3

    # 2) Not understood API (tiers 1..3 + extra=forbid)
    r_extra = client.post(
        "/api/v1/chat/not-understood",
        headers=headers,
        json={"tier": 1, "extra_field": "nope"},
    )
    assert r_extra.status_code == 422

    r_t3 = client.post(
        "/api/v1/chat/not-understood",
        headers=headers,
        json={"tier": 3, "lesson_id": "gram-en-a1-articles-003"},
    )
    assert r_t3.status_code == 200
    body = r_t3.json()
    assert body["fallback_used"] is True
    assert body["lesson_card"]["lesson_id"] == "gram-en-a1-articles-003"

    # 3) Profile age_group persistence (child|teen|adult, no DOB)
    r_prof = client.patch("/api/v1/profile/me", headers=headers, json={"age_group": "child"})
    assert r_prof.status_code == 200
    assert r_prof.json()["age_group"] == "child"

    r_bad_age = client.patch("/api/v1/profile/me", headers=headers, json={"age_group": "senior"})
    assert r_bad_age.status_code == 422


def test_not_understood_without_lesson_gives_no_unrelated_example() -> None:
    t2 = explain_not_understood(2, llm_available=False)
    assert t2["examples"] == [] and "She plays" not in t2["message_vi"]
    t3 = explain_not_understood(3, llm_available=False)
    assert t3["lesson_card"] is None and "chưa gắn với bài học" in t3["message_vi"]
