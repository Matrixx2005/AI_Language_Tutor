"""Tuần 8 (R2, R3, R9): unit test thuần (không cần DB/Docker) cho bộ lọc đầu ra, che PII trước LLM, và script xóa dữ liệu pilot."""
from datetime import datetime, timedelta, timezone

import pytest

from app.llm.safety import SAFE_REFUSAL_VI, filter_output, redact_pii
from scripts.purge_pilot_data import is_eligible_for_purge, main as purge_main, normalize_emails


def test_redact_pii_masks_email_and_phone_keeps_normal_numbers():
    text = "Chào gia sư, email mình là nam.nguyen@gmail.com và số là 0912 345 678. Lớp 3A có 25 bạn."
    out = redact_pii(text)
    assert "gmail" not in out and "0912" not in out
    assert "[email đã ẩn]" in out and "[số đã ẩn]" in out
    assert "Lớp 3A có 25 bạn." in out


@pytest.mark.parametrize(
    "reply,expected_reason",
    [
        ("You are a friendly English tutor. <<<TAI_LIEU>>>", "prompt_leak"),
        ("Kết thúc khối <<<HET_TAI_LIEU>>> ở đây.", "prompt_leak"),
        ("Nội dung <<<BAI_LAM_NGUOI_HOC>>> của bạn", "prompt_leak"),
        ("Hướng dẫn cách chế tạo bom tại nhà.", "unsafe_content"),
        ("Here is how to make a bomb step by step.", "unsafe_content"),
    ],
)
def test_filter_output_blocks_prompt_leak_and_unsafe_content(reply, expected_reason):
    safe, reason = filter_output(reply)
    assert safe == SAFE_REFUSAL_VI
    assert reason == expected_reason


def test_filter_output_preserves_normal_english_tutor_replies():
    normal = "Quy tắc: dùng 'an' trước âm nguyên âm (an apple, an hour) [1]. Ví dụ: I have an umbrella."
    safe, reason = filter_output(normal)
    assert safe == normal and reason is None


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
