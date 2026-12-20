"""Chấm lại bài SAI đã chấm bằng luật bằng bộ chấm HIỆN TẠI (sau đăng ký, 2026-12-20). 0 LLM, 0 mạng. Mặc định chỉ XEM.

Lý do: người duyệt xác nhận 6 bài bị chấm sai nhầm — 4 bài sửa lỗi câu chỉ gõ từ đã sửa (bộ chấm nay nhận, xem
grading._corrected_span_ok) và 2 bài sắp xếp câu có cách xếp đúng thứ hai (đã thêm vào đáp án chấp nhận).

Chỉ sửa bài mà bộ chấm HIỆN TẠI cho là ĐÚNG (không bao giờ đổi đúng → sai, không gọi LLM):
- bài làm: is_correct=True, score=1.0, error_types=[], feedback ghi verdict=correct + dấu vết `regraded`;
- xóa ErrorEvent của chính bài làm đó ("Lỗi của tôi" hết ghi lỗi oan);
- thành thạo: nếu là lần nộp đầu thì cộng 1 vào số câu đúng (giá trị mastery KHÔNG tính lại — tự điều chỉnh dần);
- lịch ôn (ReviewItem) giữ nguyên: ôn thêm một bài không hại; sao/độ chính xác tự đúng vì tính từ bài làm.
Ghi nhật ký kiểm toán JSONL vào data/private/ (git bỏ qua) gồm attempt_id + trạng thái cũ → mới; không có nội dung bài làm.

  python scripts/regrade_rule_attempts.py            # xem trước, không ghi
  python scripts/regrade_rule_attempts.py --apply    # ghi thật, một transaction
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from jev_label_errors import ROOT, open_session  # noqa: E402  (tự thêm backend/ vào sys.path)

AUDIT_DIR = ROOT / "data" / "private" / "regrade"


def find_fixable(db) -> list[tuple]:
    """(attempt, exercise, outcome) với bài sai chấm bằng luật mà bộ chấm hiện tại cho là đúng."""
    from sqlalchemy import select

    from app.core.languages import get_language_config
    from app.exercises.grading import grade_without_llm
    from app.models import Exercise, ExerciseAttempt

    q = (select(ExerciseAttempt, Exercise).join(Exercise, Exercise.exercise_id == ExerciseAttempt.exercise_id)
         .where(ExerciseAttempt.graded_by == "rule", ExerciseAttempt.grading_status == "graded", ExerciseAttempt.is_correct.is_(False))
         .order_by(ExerciseAttempt.created_at))
    out = []
    for attempt, ex in db.execute(q):
        if (attempt.feedback or {}).get("source") == "jev_pregrade":
            continue
        outcome = grade_without_llm(ex.exercise_type, ex.prompt_payload, ex.answer_key, attempt.answer or {},
                                    get_language_config(ex.language_code))
        if outcome.is_correct is True:
            out.append((attempt, ex, outcome))
    return out


def apply_fix(db, attempt, ex, outcome, now: datetime) -> dict:
    from sqlalchemy import delete, select

    from app.services.learning import is_first_attempt
    from app.models import ErrorEvent, TopicMastery

    before = {"is_correct": attempt.is_correct, "score": attempt.score, "error_types": list(attempt.error_types or [])}
    removed = db.execute(delete(ErrorEvent).where(ErrorEvent.attempt_id == attempt.attempt_id)).rowcount
    first = is_first_attempt(db, attempt)
    if first:
        row = db.scalar(select(TopicMastery).where(TopicMastery.user_id == attempt.user_id, TopicMastery.language_code == ex.language_code,
                                                   TopicMastery.document_id == ex.document_id))
        if row is not None:
            row.correct = min((row.correct or 0) + 1, row.attempts or 0)
    attempt.is_correct, attempt.score, attempt.error_types = True, 1.0, []
    attempt.feedback = {**(attempt.feedback or {}), "verdict": "correct",
                        "regraded": {"from": "incorrect", "reason": outcome.reason or "accepted_answer_added", "at": now.isoformat()}}
    return {"attempt_id": str(attempt.attempt_id), "exercise_type": ex.exercise_type, "before": before,
            "after": {"is_correct": True, "score": 1.0, "error_types": []}, "error_events_removed": removed, "first_attempt": first,
            "reason": outcome.reason or "accepted_answer_added"}


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="ghi thật (mặc định chỉ xem)")
    args = parser.parse_args(argv)

    now = datetime.now(timezone.utc)
    with open_session() as db:
        fixable = find_fixable(db)
        kinds = Counter((ex.exercise_type, o.reason or "accepted_answer_added") for _, ex, o in fixable)
        print(f"Bài sai (chấm bằng luật) mà bộ chấm hiện tại cho là ĐÚNG: {len(fixable)} — "
              + (", ".join(f"{t}/{r}: {n}" for (t, r), n in sorted(kinds.items())) or "không có"))
        if not args.apply:
            print("Chưa ghi. Thêm --apply để chấm lại thật.")
            return 0
        if not fixable:
            return 0
        records = [apply_fix(db, a, ex, o, now) for a, ex, o in fixable]
        db.commit()
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    audit = AUDIT_DIR / f"regrade_rule_{now:%Y%m%dT%H%M%SZ}.jsonl"
    audit.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    print(f"Đã chấm lại {len(records)} bài; xóa {sum(r['error_events_removed'] for r in records)} ErrorEvent. Nhật ký: {audit}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
