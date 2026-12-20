"""Bước 7, hướng 2, pha 1 — CHẠY BÓNG (sau đăng ký): Jev gợi ý loại lỗi cho bài làm SAI của NGƯỜI LỚN → nhãn unreviewed.

Chỉ ghi bảng ai_labels (target_kind=attempt, kind=error_type). Trang "Lỗi của tôi", bảng error_events, bài làm
và lịch sử của người học GIỮ NGUYÊN (test khẳng định). Không có pha 2 ở đây: chưa nhãn nào thay `other`.

Gửi tới Jev: đề (nội dung bài tập), câu trả lời của người học (đã che PII lúc nộp, che THÊM một lần ở đây), đáp án tham
chiếu, danh mục lỗi. KHÔNG gửi user_id, email, age_group, attempt_id. Trẻ em/thiếu niên không bao giờ được gửi.
Không in, không ghi log nội dung bài làm.

  python scripts/jev_label_errors.py                           # mặc định: chỉ ĐẾM, KHÔNG gọi Jev
  python scripts/jev_label_errors.py --i-know-real-jev --limit 100   # gọi Jev thật, khi chủ dự án đã cho phép

DB chính phải đã `alembic upgrade head` (có bảng ai_labels).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

SUMMARY_CHARS = 220


class WrongAttempt(NamedTuple):
    attempt_id: uuid.UUID  # chỉ để ghi nhãn trong DB — KHÔNG gửi Jev
    user_id: uuid.UUID  # chỉ để kiểm tra lọc người lớn — KHÔNG gửi Jev
    exercise_type: str
    graded_by: str
    question: str
    answer: str
    reference: str


@contextmanager
def open_session():
    """Phiên DB chính (test thay bằng DB test)."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.core.config import get_settings

    engine = create_engine(get_settings().database_url(), connect_args={"connect_timeout": 5})
    try:
        with Session(engine) as db:
            yield db
    finally:
        engine.dispose()


def _text(value) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list) and value and all(isinstance(v, str) for v in value):
        return " | ".join(value)
    return json.dumps(value, ensure_ascii=False, sort_keys=True) if value not in (None, "", [], {}) else ""


def exercise_texts(exercise_type: str, prompt: dict, key: dict) -> tuple[str, str]:
    """(đề, đáp án tham chiếu) theo dạng bài; dạng lạ → JSON."""
    prompt, key = prompt or {}, key or {}
    if exercise_type == "mcq":
        question = f"{prompt.get('question', '')} Options: {_text(prompt.get('options', []))}"
    elif exercise_type == "reorder":
        question = f"Reorder: {_text(prompt.get('tokens', []))}"
    else:
        question = _text(prompt.get("question") or prompt.get("sentence") or prompt.get("source_vi") or prompt)
    accepted = key.get("accepted")
    reference = key.get("reference") or key.get("answer") or (accepted[0] if isinstance(accepted, list) and accepted else key)
    return question, _text(reference)


def answer_text(answer) -> str:
    if isinstance(answer, dict):
        return _text(answer.get("text", answer))
    return _text(answer)


def taxonomy_criteria(language: str) -> dict[str, str]:
    from app.core.languages import get_language_config

    return {t.id: f"{t.name_vi}. {t.description_vi} ({t.example_wrong} → {t.example_right})"[:SUMMARY_CHARS]
            for t in get_language_config(language).error_taxonomy}


def load_wrong_attempts(db, *, limit: int, language: str = "en", model: str | None = None, redo: bool = True) -> list[WrongAttempt]:
    """Bài SAI đã chấm của tài khoản NGƯỜI LỚN, mới nhất trước. model + redo=False: bỏ bài đã có nhãn của model đó."""
    from sqlalchemy import select

    from app.models import AiLabel, Exercise, ExerciseAttempt, LearnerProfile

    q = (select(ExerciseAttempt, Exercise)
         .join(Exercise, Exercise.exercise_id == ExerciseAttempt.exercise_id)
         .join(LearnerProfile, LearnerProfile.user_id == ExerciseAttempt.user_id)
         .where(LearnerProfile.age_group == "adult", ExerciseAttempt.grading_status == "graded",
                ExerciseAttempt.is_correct.is_(False), ExerciseAttempt.language_code == language))
    if model and not redo:
        done = select(AiLabel.target_id).where(AiLabel.target_kind == "attempt", AiLabel.kind == "error_type", AiLabel.model == model)
        q = q.where(ExerciseAttempt.attempt_id.not_in(done))
    out = []
    for attempt, ex in db.execute(q.order_by(ExerciseAttempt.created_at.desc()).limit(limit)):
        question, reference = exercise_texts(ex.exercise_type, ex.prompt_payload, ex.answer_key)
        out.append(WrongAttempt(attempt.attempt_id, attempt.user_id, ex.exercise_type, attempt.graded_by, question,
                                answer_text(attempt.answer), reference))
    return out


def classify_one(labeler, row: WrongAttempt, taxonomy: dict[str, str], retries: int = 2, pause: float = 1.0):
    from app.llm.safety import redact_pii_checked

    answer = redact_pii_checked(row.answer)[0]  # che THÊM một lần (đã che lúc nộp)
    for attempt in range(retries + 1):
        tag = labeler.classify_error(row.question, answer, row.reference, taxonomy)
        if tag is not None or attempt == retries:
            return tag
        labeler.resume()
        time.sleep(pause)
    return None


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--language", default="en")
    parser.add_argument("--limit", type=int, default=200, help="số bài sai tối đa (mới nhất trước), mặc định 200")
    parser.add_argument("--redo", action="store_true", help="gắn lại cả bài đã có nhãn (nhãn đã duyệt vẫn giữ nguyên)")
    parser.add_argument("--sleep", type=float, default=0.2, help="nghỉ giữa hai lần gọi Jev (giây)")
    parser.add_argument("--i-know-real-jev", action="store_true", help="cho phép gửi bài làm sai của người lớn tới Jev thật")
    args = parser.parse_args()

    from app.retrieval.jev import JevSettings
    from app.services.week10 import _table_ready

    model = JevSettings().jev_model
    with open_session() as db:
        ready = _table_ready(db, "ai_labels")
        rows = load_wrong_attempts(db, limit=max(1, args.limit), language=args.language, model=model if ready else None, redo=args.redo)
        by_grader = Counter(r.graded_by for r in rows)
        print(f"Bài sai của người lớn cần gắn nhãn ({model}): {len(rows)} — "
              + (", ".join(f"chấm bằng {k} {v}" for k, v in sorted(by_grader.items())) or "không có"))
        if not ready:
            print("DB chưa có bảng ai_labels: chạy `cd backend && alembic upgrade head` trước khi ghi nhãn.")
        if not args.i_know_real_jev:
            print("Chưa gọi Jev. Thêm --i-know-real-jev khi đã được cho phép gửi bài làm sai (người lớn, đã che PII) tới TypeSafe.")
            return 0
        if not ready:
            return 1
        if not rows:
            return 0
        from app.exercises.jev_labels import make_labeler
        from app.services import ai_labels

        labeler = make_labeler()
        if labeler is None:
            print("Chưa có TYPESAFE_API_KEY.")
            return 1
        taxonomy = taxonomy_criteria(args.language)
        labelled = failed = 0
        for i, row in enumerate(rows, start=1):
            tag = classify_one(labeler, row, taxonomy)
            if tag is None:
                failed += 1
            else:
                ai_labels.record(db, target_kind="attempt", target_id=row.attempt_id, kind="error_type", value=tag.error_type,
                                 probability=tag.probability, model=model)
                db.commit()
                labelled += 1
            if i % 20 == 0:
                print(f"  đã xử lý {i}/{len(rows)}")
            time.sleep(args.sleep)
        print(f"Đã ghi nhãn error_type (unreviewed): {labelled}; Jev lỗi/không trả id trong danh mục: {failed}.")
        print('Chạy bóng: "Lỗi của tôi" và error_events không đổi. Đo: scripts/measure_jev_labels.py')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
