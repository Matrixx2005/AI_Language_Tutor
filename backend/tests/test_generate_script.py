"""scripts/generate_exercises.py với FakeLLM trên DB test: trùng lặp trong lần chạy, bài hỏng được lưu kèm lý do,
dry-run không gọi API, BudgetStop khi hết --max-calls. Cache/ledger ghi vào thư mục tạm, DB test được dọn sau test."""
import json
import sys
from pathlib import Path

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import generate_exercises as gen  # noqa: E402
import llm_budget  # noqa: E402

from app.llm.fake import FakeLLM, Reply  # noqa: E402
from app.llm.service import LLMService  # noqa: E402
from app.models import Exercise  # noqa: E402

GOOD = {"exercise_type": "mcq", "error_type": "other", "question": "Zebra ___ test?", "options": ["one", "two", "three", "four"],
        "answer": "two", "explanation_vi": "Giải thích."}
BROKEN = {"exercise_type": "mcq", "error_type": "other", "question": "Yak ___ test?", "options": ["x", "x", "y", "z"],
          "answer": "x", "explanation_vi": "Hỏng."}


@pytest.fixture
def isolated(tmp_path, monkeypatch, test_engine):
    monkeypatch.setattr(llm_budget, "CACHE", tmp_path / "llm")
    monkeypatch.setattr(llm_budget, "LEDGER", tmp_path / "llm" / "ledger.jsonl")
    provider = FakeLLM(default=Reply(json.dumps({"items": [GOOD, GOOD, BROKEN]})))
    monkeypatch.setattr(gen, "make_llm", lambda p: LLMService(provider, model="fake-model", max_retries=0, sleep=lambda _: None))
    yield provider
    with Session(test_engine) as db:
        db.execute(delete(Exercise).where(Exercise.content_hash.in_(
            select(Exercise.content_hash).where(Exercise.generation_meta["model_id"].astext == "fake-model"))))
        db.commit()


def run(test_engine, **kw):
    args = dict(target="test", provider="fake", max_calls=5, check_max_calls=0, per_lesson=3, top_up=False, dry_run=False,
                independent=False, lessons_filter=["gram-en-a1-be-001"], engine=test_engine)
    return gen.run(**(args | kw))


def test_in_run_duplicates_are_counted_and_broken_items_saved_with_reasons(isolated, test_engine):
    report = run(test_engine)
    assert report["duplicates_in_run"] == 1 and report["skipped_existing"] == 0
    assert report["inserted_validated"] == 1 and report["inserted_rejected"] == 1
    assert dict(report["reject_reasons"]) == {"mcq_duplicate_options": 1, "mcq_not_exactly_one_correct": 1}
    with Session(test_engine) as db:
        rejected = db.scalars(select(Exercise).where(Exercise.validation_status == "rejected",
                                                    Exercise.generation_meta["model_id"].astext == "fake-model")).all()
        assert len(rejected) == 1 and "mcq_duplicate_options" in rejected[0].reject_reasons
    again = run(test_engine)  # chạy lại: lấy từ cache, bài đã có trong DB bị bỏ qua (không vi phạm UNIQUE)
    assert again["skipped_existing"] == 3 and again["inserted_validated"] == 0 and len(isolated.calls) == 1


def test_dry_run_and_max_calls_stop(isolated, test_engine):
    dry = run(test_engine, dry_run=True)
    assert "DRY-RUN: 1" in dry["calls"]["generate"] and len(isolated.calls) == 0
    stopped = run(test_engine, max_calls=0)
    assert stopped["stopped"] and "max-calls" in stopped["stopped"] and len(isolated.calls) == 0


def test_reorder_tokens_are_shuffled_by_system_from_accepted_sentence():
    from app.retrieval.corpus import load_lessons
    from app.services.exercise_generation import GeneratedItem, shuffle_tokens, to_draft

    lesson = load_lessons("en")[0]
    item = GeneratedItem(exercise_type="reorder", error_type="other", accepted=["She goes to school every day."], tokens=None, explanation_vi="x")
    d = to_draft(item, lesson)
    assert sorted(d.payload["tokens"]) == sorted("She goes to school every day.".split())
    assert d.payload["tokens"] != "She goes to school every day.".split()  # không lộ thứ tự đúng
    assert shuffle_tokens("She goes to school every day.") == d.payload["tokens"]  # tất định
    missing = to_draft(GeneratedItem(exercise_type="reorder", error_type="other", tokens=["a", "b", "c"], explanation_vi="x"), lesson)
    assert missing.answer_key["accepted"] == []  # thiếu câu đúng → bộ kiểm tra sẽ loại (missing_accepted_answers)
