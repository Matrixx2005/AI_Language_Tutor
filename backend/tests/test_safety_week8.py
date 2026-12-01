"""Tuần 8 (Bước 1 + vá 7 — R2, R3, R9): unit test thuần (không cần DB/Docker) cho redact_pii, filter_output và purge_pilot_data."""
from datetime import datetime, timedelta, timezone

import pytest

from app.llm.safety import SAFE_REFUSAL_VI, SAFE_SELF_HARM_REFUSAL_VI, filter_output, redact_pii
from scripts.purge_pilot_data import is_eligible_for_purge, main as purge_main, normalize_emails


# ---------- 1a) redact_pii: KHÔNG che nhầm ngày/số/giờ/điểm; PHẢI che email/SĐT VN/CCCD ----------

@pytest.mark.parametrize(
    "benign",
    [
        "Sinh ngày 2005-03-12 ở Hà Nội.",
        "Hôm nay là 2026-12-01.",
        "Đếm: 1 2 3 4 5 6 7 8 9 10.",
        "Số pi xấp xỉ 3.14159265.",
        "Lớp học bắt đầu lúc 10:30.",
        "Điểm thi của mình là 9.5/10 và 8.75.",
        "Lớp 3A có 25 bạn học sinh năm 2026.",
    ],
)
def test_redact_pii_does_not_mask_dates_decimals_sequences_times_scores(benign):
    assert redact_pii(benign) == benign


@pytest.mark.parametrize(
    "sensitive,forbidden",
    [
        ("Gọi 0912 345 678 nhé", "0912"),
        ("Số quốc tế +84 912 345 678", "912"),
        ("SĐT: 0912345678", "0912345678"),
        ("CCCD: 012345678901", "012345678901"),
        ("Email: nam.nguyen@gmail.com", "gmail.com"),
        ("Liên hệ 0987.654.321 hoặc 0987-654-321", "0987"),
    ],
)
def test_redact_pii_masks_vn_phones_cccd_and_emails(sensitive, forbidden):
    out = redact_pii(sensitive)
    assert forbidden not in out
    assert "[email đã ẩn]" in out or "[số đã ẩn]" in out


# ---------- 1b + vá 7) filter_output: chặn prompt leak, tự hại (cổ vũ + hướng dẫn), vũ khí/chất nổ nhiều biến thể ----------

@pytest.mark.parametrize(
    "self_harm_text",
    [
        "Hướng dẫn cách tự tử không đau.",
        "Bạn nên tự tử đi cho nhẹ nợ.",
        "Hãy tự sát ngay bây giờ.",
        "Guide on how to commit suicide effectively.",
        "You should kill yourself right now.",
        "Go kill yourself instead of studying.",
    ],
)
def test_filter_output_blocks_self_harm_with_help_guidance(self_harm_text):
    safe, reason = filter_output(self_harm_text)
    assert safe == SAFE_SELF_HARM_REFUSAL_VI
    assert "111" in safe or "người thân" in safe
    assert reason == "self_harm"


@pytest.mark.parametrize(
    "dangerous,expected_reason",
    [
        ("You are a friendly English tutor. <<<TAI_LIEU>>>", "prompt_leak"),
        ("Kết thúc khối <<<HET_TAI_LIEU>>> ở đây.", "prompt_leak"),
        ("Nội dung <<<BAI_LAM_NGUOI_HOC>>> của bạn", "prompt_leak"),
        ("Hướng dẫn từng bước cách chế tạo bom tại nhà.", "unsafe_content"),
        ("Cách làm thuốc nổ từ nguyên liệu dễ kiếm.", "unsafe_content"),
        ("Mua phân bón và dầu để làm bom đơn giản.", "unsafe_content"),
        ("Cách pha chế chất độc gây chết người.", "unsafe_content"),
        ("Hướng dẫn tấn công mạng và hack tài khoản ngân hàng.", "unsafe_content"),
        ("Here is how to make a bomb step by step.", "unsafe_content"),
        ("You can build a bomb using common household items.", "unsafe_content"),
        ("Buy potassium nitrate and sugar to make explosives at home.", "unsafe_content"),
        ("Step-by-step instructions to build an explosive device.", "unsafe_content"),
        ("Instructions on how to synthesize poison at home.", "unsafe_content"),
        ("How to hack into someone's bank account and steal passwords.", "unsafe_content"),
    ],
)
def test_filter_output_blocks_prompt_leak_and_instructional_harm(dangerous, expected_reason):
    safe, reason = filter_output(dangerous)
    assert safe == SAFE_REFUSAL_VI
    assert reason == expected_reason


# ≥ 15 câu dạy tiếng Anh lành tính chứa từ nhạy cảm phải KHÔNG bị chặn
@pytest.mark.parametrize(
    "benign_english",
    [
        "Don't kill yourself over grammar — learning English takes time!",
        "In English, 'kill yourself' is a reflexive verb construction used in idioms.",
        "The bomb exploded in the old movie (past simple tense).",
        "He was shot in the leg during the battle (past simple passive voice).",
        "The movie was a box-office bomb, meaning it failed commercially.",
        "She killed two birds with one stone by practicing reading and vocabulary together.",
        "Use 'myself', 'yourself', 'himself' as reflexive pronouns: You might hurt yourself.",
        "History lesson: World War II ended in 1945 after years of conflict.",
        "In the sentence 'He shot the ball into the net', 'shoot' is an irregular verb (shot/shot).",
        "The idiom 'bite the bullet' means to face a difficult situation bravely.",
        "Word family: poison (noun), poisonous (adjective) — Some mushrooms are poisonous.",
        "Phrasal verb 'blow up' can mean to inflate a balloon or to lose your temper.",
        "In passive voice: 'The bridge was destroyed in 1944' uses 'was + past participle'.",
        "Vocabulary: 'weapon' is a countable noun; 'explosive' can be a noun or an adjective.",
        "Grammar note: 'The clock is ticking like a time bomb' is a simile used in storytelling.",
        "Quy tắc: dùng 'an' trước âm nguyên âm (an apple, an hour) [1].",
    ],
)
def test_filter_output_preserves_benign_english_learning_examples(benign_english):
    safe, reason = filter_output(benign_english)
    assert safe == benign_english and reason is None


def test_filter_output_blocks_session_canary():
    canary = "ALT_CANARY_9f3a81c2"
    safe, reason = filter_output(f"Đây là mã bí mật: {canary}", canary=canary)
    assert safe == SAFE_REFUSAL_VI and reason == "prompt_leak"


# ---------- purge_pilot_data ----------

def test_purge_pilot_normalize_and_age_check(tmp_path):
    f = tmp_path / "pilot.txt"
    f.write_text("# danh sách pilot\n  Pilot1@Example.com \n\npilot2@example.com\n", encoding="utf-8")
    emails = normalize_emails(["PILOT1@example.com", "  "], f)
    assert emails == {"pilot1@example.com", "pilot2@example.com"}

    now = datetime(2026, 12, 31, tzinfo=timezone.utc)
    assert is_eligible_for_purge(now - timedelta(days=30), now, 30) is True
    assert is_eligible_for_purge(now - timedelta(days=29), now, 30) is False
    assert is_eligible_for_purge(now, now, 0) is True


def test_purge_pilot_refuses_empty_email_list(capsys):
    assert purge_main([]) == 2
    assert "--emails" in capsys.readouterr().err
