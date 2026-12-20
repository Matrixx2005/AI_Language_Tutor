"""Kiểm tra DB test sạch ở đầu phiên: thông báo rõ, không in nội dung, chỉ chặn bảng ngoài danh sách được phép."""
from datetime import date

from conftest import TEST_DB_SEEDED_TABLES, dirty_test_db_message, leftover_rows


def test_message_lists_tables_and_usage_metadata_only():
    msg = dirty_test_db_message({"llm_usage": 4, "users": 1}, [("chat", "gemini-3.5-flash-lite", date(2026, 12, 17), 4)], "x_test")
    assert "llm_usage: 4 dòng" in msg and "users: 1 dòng" in msg
    assert "chat · gemini-3.5-flash-lite · 2026-12-17: 4 lượt" in msg
    assert "week7_llm_budget.json" in msg and "PYTEST_ALLOW_DIRTY_TEST_DB=1" in msg and "KHÔNG phải DB chính" in msg


def test_session_started_with_clean_test_db(test_engine, db_session):
    """Phiên test hiện tại đã qua chốt chặn; trong transaction của test, dữ liệu mới vẫn không làm bảng 'sạch' bị đếm sai."""
    leftovers, usage = leftover_rows(test_engine)  # kết nối riêng: không thấy dữ liệu chưa commit của test khác
    assert leftovers == {} and usage == []
    assert TEST_DB_SEEDED_TABLES == {"alembic_version"}
