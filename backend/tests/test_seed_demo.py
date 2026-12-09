"""C6: scripts/seed_demo.py trên DB TEST — dữ liệu giả lập gắn is_synthetic, trải nhiều ngày, dọn được; từ chối xóa tài khoản thật."""
import sys
from pathlib import Path

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import seed_demo  # noqa: E402

from app.core.languages import get_language_config  # noqa: E402
from app.exercises.validators import content_hash  # noqa: E402
from app.models import Exercise, ExerciseAttempt, TopicMastery, User  # noqa: E402
from app.services.learning import dashboard  # noqa: E402

CFG = get_language_config("en")
EMAIL = "seed-demo-test@example.com"


@pytest.fixture
def engine_with_bank(test_engine):
    with Session(test_engine) as db:
        for i, word in enumerate(("an", "a", "the")):
            payload = {"sentence": f"Seed {i} ___ test."}
            db.add(Exercise(language_code="en", level_code="A1", exercise_type="cloze", document_id="gram-en-a1-articles-003", topic="t",
                            error_type="article", prompt_payload=payload, answer_key={"accepted": [word]}, explanation="e",
                            content_hash=content_hash("en", "cloze", payload, CFG), validation_status="validated",
                            generation_meta={"model_id": "seed-test"}))
        db.commit()
    yield test_engine
    with Session(test_engine) as db:
        seed_demo.cleanup(db, EMAIL)
        db.execute(delete(Exercise).where(Exercise.generation_meta["model_id"].astext == "seed-test"))
        db.commit()


def test_seed_creates_synthetic_history_and_cleanup(engine_with_bank):
    with Session(engine_with_bank) as db:
        result = seed_demo.seed(db, EMAIL, "mat-khau-demo-1", days=14)
        user = db.scalar(select(User).where(User.email == EMAIL))
        assert user.is_synthetic is True and result["attempts"] > 10
        days = {a.created_at.date() for a in db.scalars(select(ExerciseAttempt).where(ExerciseAttempt.user_id == user.user_id))}
        assert len(days) >= 5  # trải trên nhiều ngày
        assert db.scalar(select(TopicMastery).where(TopicMastery.user_id == user.user_id)) is not None
        dash = dashboard(db, user)
        assert dash["total_attempts"] == result["attempts"] and sum(a["attempts"] for a in dash["activity_14d"]) > 0
        with pytest.raises(SystemExit):
            seed_demo.seed(db, EMAIL, "mat-khau-demo-1")  # đã tồn tại
        assert seed_demo.cleanup(db, EMAIL) == 1
        assert db.scalar(select(User).where(User.email == EMAIL)) is None


def test_cleanup_refuses_real_accounts(engine_with_bank):
    from app.schemas.auth import RegisterRequest
    from app.services.auth import register_user

    with Session(engine_with_bank) as db:
        register_user(db, RegisterRequest(email=EMAIL, password="mat-khau-that-1", age_group="adult"))
        with pytest.raises(SystemExit):
            seed_demo.cleanup(db, EMAIL)  # is_synthetic = false → không xóa
        user = db.scalar(select(User).where(User.email == EMAIL))
        user.is_synthetic = True  # cho fixture dọn
        db.commit()


def test_script_requires_env_credentials(monkeypatch, capsys):
    monkeypatch.delenv("SEED_DEMO_EMAIL", raising=False)
    monkeypatch.delenv("SEED_DEMO_PASSWORD", raising=False)
    monkeypatch.setattr(sys, "argv", ["seed_demo.py"])
    assert seed_demo.main() == 2 and "SEED_DEMO_EMAIL" in capsys.readouterr().err


def test_cleanup_keeps_llm_usage_rows_for_quota_accounting(engine_with_bank):
    """Hồi quy Tuần 7B: dọn tài khoản giả lập từng XÓA llm_usage → mất số liệu hạn mức/ngân sách. Nay chỉ bỏ liên kết user."""
    from app.llm.usage import record_usage
    from app.models import LlmUsage

    with Session(engine_with_bank) as db:
        seed_demo.seed(db, EMAIL, "mat-khau-demo-1", days=2)
        user = db.scalar(select(User).where(User.email == EMAIL))
        record_usage(db, purpose="chat", status="ok", model_id="m-seed-test", user_id=user.user_id, language_code="en")
        seed_demo.cleanup(db, EMAIL)
        row = db.scalar(select(LlmUsage).where(LlmUsage.model_id == "m-seed-test"))
        assert row is not None and row.user_id is None
        db.delete(row)
        db.commit()
