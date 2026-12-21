"""Tuần 15 (A1 + B1): migration selection_events và cột thời gian làm bài chạy được upgrade → downgrade → upgrade trên DB TEST (không đụng DB chính)."""
from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

BACKEND_DIR = Path(__file__).resolve().parents[1]
REVISION = "e1b7c3f9a204"
PREVIOUS = "d5a2b8c4e617"


def _config() -> Config:
    # KHÔNG truyền alembic.ini: env.py sẽ gọi logging.fileConfig và tắt logger của app → các test đọc log sau đó hỏng.
    cfg = Config()
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.cmd_opts = type("Opts", (), {"x": ["db=test"]})()  # như `alembic -x db=test ...`
    return cfg


def test_selection_events_migration_round_trip(test_engine):
    assert test_engine.url.database.endswith("_test")
    cfg = _config()
    try:
        command.downgrade(cfg, PREVIOUS)
        insp = inspect(test_engine)
        assert not insp.has_table("selection_events")
        assert not {"elapsed_ms", "elapsed_capped"} & {c["name"] for c in insp.get_columns("exercise_attempts")}
        assert not {"pilot_arm", "jev_outcome"} & {c["name"] for c in insp.get_columns("chat_messages")}
        command.upgrade(cfg, "head")
        insp = inspect(test_engine)
        assert insp.has_table("selection_events")
        cols = {c["name"] for c in insp.get_columns("selection_events")}
        assert {"event_id", "user_id", "source", "reason_code", "exercise_id", "mastery_at_pick", "candidate_count", "seed",
                "attempt_id", "answered_at"} <= cols
        # Không có cột nào chứa câu trả lời hay văn bản người học
        assert not cols & {"answer", "text", "content", "message"}
        assert {i["name"] for i in insp.get_indexes("selection_events")} >= {
            "ix_selection_events_user_created", "ix_selection_events_user_exercise_answered"}
        assert {"elapsed_ms", "elapsed_capped"} <= {c["name"] for c in insp.get_columns("exercise_attempts")}  # Phần B
        assert {"pilot_arm", "jev_outcome"} <= {c["name"] for c in insp.get_columns("chat_messages")}  # Tuần 16
        assert {"superseded_at", "lesson_id", "payload_hash"} <= cols  # Tuần 17
    finally:
        command.upgrade(cfg, "head")  # luôn trả DB test về head cho các test khác


def test_week17_columns_round_trip(test_engine):
    """Tuần 17: chỉ lùi MỘT bước → 3 cột mới biến mất, bảng và dữ liệu Tuần 15 còn nguyên; lên lại thì có lại."""
    assert test_engine.url.database.endswith("_test")
    cfg = _config()
    new_cols = {"superseded_at", "lesson_id", "payload_hash"}
    try:
        command.downgrade(cfg, "a7e3c9d1f428")
        insp = inspect(test_engine)
        assert insp.has_table("selection_events")
        assert not new_cols & {c["name"] for c in insp.get_columns("selection_events")}
        assert "ix_selection_events_user_source_created" not in {i["name"] for i in insp.get_indexes("selection_events")}
        command.upgrade(cfg, "head")
        insp = inspect(test_engine)
        assert new_cols <= {c["name"] for c in insp.get_columns("selection_events")}
        assert "ix_selection_events_user_source_created" in {i["name"] for i in insp.get_indexes("selection_events")}
        assert "ck_selection_events_payload_hash_hex" in {c["name"] for c in insp.get_check_constraints("selection_events")}
    finally:
        command.upgrade(cfg, "head")
