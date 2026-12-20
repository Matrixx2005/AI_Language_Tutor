"""Tính lại điểm thành thạo (TopicMastery) bằng cách PHÁT LẠI lịch sử — sau đăng ký, 2026-12-20. 0 LLM, 0 mạng.

Vì sao: scripts/regrade_rule_attempts.py đổi 6 bài sai → đúng nhưng chỉ cộng số câu đúng, không tính lại `mastery`.
Script này dựng lại mastery/attempts/correct/last_attempt_at/last_correct_at theo ĐÚNG quy tắc ứng dụng:
- luồng thường (services/learning.after_grade): bài đã chấm là LẦN NỘP ĐẦU của bài đó (không có bài làm nào trước nó)
  → decayed rồi update(score), attempts+1, correct+đúng, last_attempt_at = thời điểm;
- luồng làm lại (services/week12, feedback có "hint_level"): chỉ lần CHỐT của mỗi lượt (attempt_index 1 mở lượt mới;
  đúng, hoặc sai ở lần 3) mới cập nhật — theo is_correct HIỆN TẠI, nên bài vừa chấm lại thành đúng trở thành lần chốt;
- lỗi lưu từ chat/giáo viên ảo (ErrorEvent source != exercise, có document_id): decayed rồi update_from_chat_analysis,
  KHÔNG đổi last_attempt_at/attempts (giống app);
- giá trị khởi đầu: initial_mastery theo kết quả đánh giá đầu vào hiện tại.
Thời điểm sự kiện = created_at (ứng dụng dùng giờ lúc chấm; bài chấm bằng luật trùng gần như tuyệt đối).

  python scripts/recompute_mastery.py --check     # so phát lại với MỌI dòng đang lưu (chỉ đọc) → chứng minh khớp app
                                                  #   (dòng của tài khoản demo do seed_demo_learner.py ghi điểm giả sẽ lệch — bình thường)
  python scripts/recompute_mastery.py             # xem trước các cặp có bài đã chấm lại (feedback.regraded)
  python scripts/recompute_mastery.py --apply     # ghi các cặp đó, một transaction, nhật ký ở data/private/regrade/
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from jev_label_errors import ROOT, open_session  # noqa: E402  (tự thêm backend/ vào sys.path)

AUDIT_DIR = ROOT / "data" / "private" / "regrade"
TOLERANCE = 1e-4
FIELDS = ("mastery", "attempts", "correct", "last_attempt_at", "last_correct_at")


def _events(db, user_id, language: str, document_id: str) -> list[tuple]:
    """(thời điểm, loại, điểm, đúng?) theo thứ tự thời gian. loại: 'exercise' | 'chat'."""
    from sqlalchemy import select

    from app.learning.error_hints import evaluate_retry_step
    from app.models import ErrorEvent, Exercise, ExerciseAttempt

    rows = db.execute(select(ExerciseAttempt, Exercise).join(Exercise, Exercise.exercise_id == ExerciseAttempt.exercise_id)
                      .where(ExerciseAttempt.user_id == user_id, ExerciseAttempt.language_code == language)
                      .order_by(ExerciseAttempt.created_at, ExerciseAttempt.attempt_id)).all()
    seen_exercise: set = set()  # bài đã có bài làm trước đó (bất kỳ luồng nào) → lần sau không phải lần nộp đầu
    open_sequence: dict = {}  # exercise_id → lượt làm lại còn mở
    out = []
    for attempt, ex in rows:
        first = ex.exercise_id not in seen_exercise
        seen_exercise.add(ex.exercise_id)
        if ex.document_id != document_id or attempt.grading_status != "graded":
            continue
        correct, score = bool(attempt.is_correct), float(attempt.score or 0.0)
        if "hint_level" in (attempt.feedback or {}):  # luồng làm lại
            if (attempt.attempt_index or 1) <= 1:
                open_sequence[ex.exercise_id] = True
            if open_sequence.get(ex.exercise_id) and evaluate_retry_step(attempt.attempt_index or 1, correct, ex.error_type).record_mastery:
                out.append((attempt.created_at, "exercise", score, correct, ex.exercise_type))
                open_sequence[ex.exercise_id] = False
        elif first:
            out.append((attempt.created_at, "exercise", score, correct, ex.exercise_type))
    for (created_at,) in db.execute(select(ErrorEvent.created_at).where(
            ErrorEvent.user_id == user_id, ErrorEvent.language_code == language, ErrorEvent.document_id == document_id,
            ErrorEvent.source != "exercise")):
        out.append((created_at, "chat", 0.0, False, ""))
    return sorted(out, key=lambda e: e[0])


def replay(db, user_id, language: str, document_id: str) -> dict | None:
    """Giá trị TopicMastery dựng lại; None nếu không có sự kiện nào."""
    from app.core.config import get_settings
    from app.core.languages import get_language_config
    from app.learning import mastery as mastery_fn
    from app.models import User
    from app.services.learning import placement_missed_docs

    cfg = get_language_config(language).learning
    events = _events(db, user_id, language, document_id)
    if cfg is None or not events:
        return None
    user = db.get(User, user_id)
    state = {"mastery": mastery_fn.initial_mastery(document_id, placement_missed_docs(db, user, language), cfg),
             "attempts": 0, "correct": 0, "last_attempt_at": None, "last_correct_at": None}
    weight = get_settings().chat_analysis_error_weight
    for at, kind, score, correct, exercise_type in events:
        current = mastery_fn.decayed(state["mastery"], state["last_attempt_at"], at, cfg)
        if kind == "chat":
            state["mastery"] = mastery_fn.update_from_chat_analysis(current, weight, cfg)
            continue
        state["mastery"] = mastery_fn.update(current, score, exercise_type, cfg)
        state["attempts"] += 1
        state["correct"] += int(correct)
        state["last_attempt_at"] = at
        if correct:
            state["last_correct_at"] = at
    return state


def _stored(row) -> dict:
    return {f: getattr(row, f) for f in FIELDS}


def _same(a: dict, b: dict) -> bool:
    if abs(float(a["mastery"]) - float(b["mastery"])) > TOLERANCE or a["attempts"] != b["attempts"] or a["correct"] != b["correct"]:
        return False
    for f in ("last_attempt_at", "last_correct_at"):  # thời điểm app ghi = giờ chấm, phát lại = created_at: lệch vài giây
        x, y = a[f], b[f]
        if (x is None) != (y is None) or (x is not None and abs((x - y).total_seconds()) > 120):
            return False
    return True


def regraded_pairs(db) -> set[tuple]:
    from sqlalchemy import select

    from app.models import Exercise, ExerciseAttempt

    q = (select(ExerciseAttempt.user_id, ExerciseAttempt.language_code, Exercise.document_id)
         .join(Exercise, Exercise.exercise_id == ExerciseAttempt.exercise_id)
         .where(ExerciseAttempt.feedback.has_key("regraded")))
    return set(db.execute(q).all())


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="so phát lại với mọi dòng đang lưu (chỉ đọc)")
    parser.add_argument("--apply", action="store_true", help="ghi các cặp có bài đã chấm lại")
    args = parser.parse_args(argv)

    from sqlalchemy import select

    from app.models import TopicMastery

    with open_session() as db:
        pairs = regraded_pairs(db)
        if args.check:
            rows = db.scalars(select(TopicMastery)).all()
            others = [r for r in rows if (r.user_id, r.language_code, r.document_id) not in pairs]
            bad = [r for r in others if (rebuilt := replay(db, r.user_id, r.language_code, r.document_id)) is None
                   or not _same(rebuilt, _stored(r))]
            print(f"Phát lại so với dữ liệu đang lưu (bỏ {len(rows) - len(others)} cặp đã chấm lại): "
                  f"khớp {len(others) - len(bad)}/{len(others)}")
            for r in bad[:10]:
                rebuilt = replay(db, r.user_id, r.language_code, r.document_id) or {}
                print(f"  lệch: mastery lưu {float(r.mastery):.4f} / phát lại {float(rebuilt.get('mastery', -1)):.4f}; "
                      f"attempts {r.attempts}/{rebuilt.get('attempts')}; correct {r.correct}/{rebuilt.get('correct')}")
            return 0 if not bad else 2

        changes = []
        for user_id, language, document_id in sorted(pairs, key=str):
            row = db.scalar(select(TopicMastery).where(TopicMastery.user_id == user_id, TopicMastery.language_code == language,
                                                       TopicMastery.document_id == document_id))
            rebuilt = replay(db, user_id, language, document_id)
            if rebuilt is None or (row is not None and _same(rebuilt, _stored(row))):
                continue
            changes.append((row, user_id, language, document_id, rebuilt))
        print(f"Cặp (người học, bài học) có bài đã chấm lại: {len(pairs)}; cần sửa: {len(changes)}")
        for row, _, _, doc, rebuilt in changes:
            before = f"{float(row.mastery):.3f} ({row.correct}/{row.attempts})" if row is not None else "chưa có"
            print(f"  {doc}: {before} → {rebuilt['mastery']:.3f} ({rebuilt['correct']}/{rebuilt['attempts']})")
        if not args.apply:
            print("Chưa ghi. Thêm --apply để ghi.")
            return 0
        records = []
        for row, user_id, language, document_id, rebuilt in changes:
            if row is None:
                row = TopicMastery(user_id=user_id, language_code=language, document_id=document_id)
                db.add(row)
            before = {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in _stored(row).items()} if row.mastery is not None else None
            for f in FIELDS:
                setattr(row, f, rebuilt[f])
            records.append({"user_id": str(user_id), "document_id": document_id, "before": before,
                            "after": {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in rebuilt.items()}})
        db.commit()
    if records:
        AUDIT_DIR.mkdir(parents=True, exist_ok=True)
        audit = AUDIT_DIR / f"recompute_mastery_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.jsonl"
        audit.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
        print(f"Đã ghi {len(records)} cặp. Nhật ký: {audit}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
