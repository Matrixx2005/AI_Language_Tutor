"""Đo ngưỡng Jev chấm sơ bộ câu dịch trên BÀI LÀM THẬT (sau đăng ký). CHỈ ĐỌC DB, không sửa bài làm nào.

Nhãn "đúng" lấy từ Gemini (graded_by='llm', verdict=correct; partially/incorrect = chưa đúng, vì bỏ qua Gemini với bài
partially là cho điểm tối đa sai). Có file nhãn người duyệt thì nhãn người duyệt được ưu tiên (CSV: attempt_id,is_correct).
Bỏ qua bài do chính Jev chấm (feedback.source=jev_pregrade) để không tự chấm chính mình.
Chỉ lấy tài khoản NGƯỜI LỚN (docs/PRIVACY_NOTES.md): trẻ em/thiếu niên không bao giờ gửi tới Jev.

  python scripts/measure_jev_pregrade.py                       # mặc định: chỉ ĐẾM số bài đủ điều kiện, KHÔNG gọi Jev
  python scripts/measure_jev_pregrade.py --human-labels nhan.csv
  python scripts/measure_jev_pregrade.py --i-know-real-jev --limit 200   # gọi Jev thật (cần TYPESAFE_API_KEY), đã được cho phép

Không in và không ghi nội dung bài làm, đề, email hay user_id. File kết quả chỉ có mã băm attempt_id, nhãn, nguồn nhãn,
xác suất Jev. Câu trả lời được che PII thêm một lần trước khi gửi (đã che lúc nộp bài).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

THRESHOLDS = (0.8, 0.9, 0.95)


def wilson_lower(successes: int, n: int, z: float = 1.96) -> float | None:
    """Cận dưới khoảng tin cậy 95% (Wilson) cho tỉ lệ; None khi n = 0."""
    if n == 0:
        return None
    p = successes / n
    centre = p + z * z / (2 * n)
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centre - margin) / (1 + z * z / n)


def confusion(rows: list[dict], threshold: float) -> dict:
    """Dương = Jev bỏ qua Gemini (p >= ngưỡng). FP là lỗi nguy hiểm: bài chưa đúng mà được chấm đúng."""
    scored = [r for r in rows if r["p"] is not None]
    tp = sum(r["p"] >= threshold and r["label"] for r in scored)
    fp = sum(r["p"] >= threshold and not r["label"] for r in scored)
    fn = sum(r["p"] < threshold and r["label"] for r in scored)
    tn = sum(r["p"] < threshold and not r["label"] for r in scored)
    skipped = tp + fp
    return {
        "threshold": threshold, "n": len(scored), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": tp / skipped if skipped else None,  # trong số bài bỏ qua Gemini, tỉ lệ thật sự đúng
        "precision_wilson_lower95": wilson_lower(tp, skipped),
        "coverage": skipped / len(scored) if scored else None,  # tỉ lệ lượt Gemini tiết kiệm được
        "accuracy": (tp + tn) / len(scored) if scored else None,
    }


def short_hash(attempt_id: str) -> str:
    return hashlib.sha256(attempt_id.encode()).hexdigest()[:12]


def load_human_labels(path: Path) -> dict[str, bool]:
    labels: dict[str, bool] = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            value = (row.get("is_correct") or "").strip().lower()
            if value in ("true", "1", "yes", "dung", "đúng"):
                labels[row["attempt_id"].strip()] = True
            elif value in ("false", "0", "no", "sai"):
                labels[row["attempt_id"].strip()] = False
    return labels


def load_attempts(human: dict[str, bool], limit: int) -> list[dict]:
    """Bài translate_vi_en đã chấm của người lớn, kèm nhãn. Chỉ đọc."""
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session

    from app.core.config import get_settings
    from app.models import Exercise, ExerciseAttempt, LearnerProfile

    engine = create_engine(get_settings().database_url(), connect_args={"connect_timeout": 5})
    q = (select(ExerciseAttempt, Exercise)
         .join(Exercise, Exercise.exercise_id == ExerciseAttempt.exercise_id)
         .join(LearnerProfile, LearnerProfile.user_id == ExerciseAttempt.user_id)
         .where(Exercise.exercise_type == "translate_vi_en", ExerciseAttempt.grading_status == "graded",
                LearnerProfile.age_group == "adult")
         .order_by(ExerciseAttempt.created_at.desc()))
    out: list[dict] = []
    with Session(engine) as db:
        for attempt, ex in db.execute(q):
            aid = str(attempt.attempt_id)
            feedback = attempt.feedback or {}
            if feedback.get("source") == "jev_pregrade":
                continue
            if aid in human:
                label, source = human[aid], "human"
            elif attempt.graded_by == "llm" and feedback.get("verdict") in ("correct", "partially", "incorrect"):
                label, source = feedback["verdict"] == "correct", "gemini"
            else:
                continue  # bài chấm bằng luật (trùng đáp án) không phải trường hợp Jev sẽ gặp
            answer = (attempt.answer or {}).get("text", "") if isinstance(attempt.answer, dict) else ""
            out.append({"id": aid, "label": label, "source": source,
                        "source_vi": (ex.prompt_payload or {}).get("source_vi", ""), "answer": answer})
            if len(out) >= limit:
                break
    engine.dispose()
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--human-labels", type=Path, help="CSV attempt_id,is_correct do người duyệt chấm (ưu tiên hơn Gemini)")
    parser.add_argument("--limit", type=int, default=200, help="số bài tối đa (mới nhất trước), mặc định 200")
    parser.add_argument("--sleep", type=float, default=0.2, help="nghỉ giữa hai lần gọi Jev (giây)")
    parser.add_argument("--i-know-real-jev", action="store_true", help="cho phép gọi API Jev thật với bài làm thật")
    args = parser.parse_args()

    human = load_human_labels(args.human_labels) if args.human_labels else {}
    rows = load_attempts(human, max(1, args.limit))
    by_source = {s: sum(r["source"] == s for r in rows) for s in ("gemini", "human")}
    print(f"Bài đủ điều kiện: {len(rows)} (nhãn Gemini {by_source['gemini']}, người duyệt {by_source['human']}); "
          f"đúng {sum(r['label'] for r in rows)}, chưa đúng {sum(not r['label'] for r in rows)}")
    if not args.i_know_real_jev:
        print("Chưa gọi Jev. Thêm --i-know-real-jev khi đã được cho phép gửi các bài này tới TypeSafe.")
        return 0
    if not rows:
        return 0

    from app.exercises.jev_pregrade import JevPregrader, JevPregradeSettings
    from app.llm.safety import redact_pii_checked

    settings = JevPregradeSettings()
    key = settings.typesafe_api_key.get_secret_value().strip() if settings.typesafe_api_key else ""
    if not key:
        print("Chưa có TYPESAFE_API_KEY.")
        return 1
    jev = JevPregrader(key, settings.jev_model, settings.jev_timeout_seconds)
    errors = 0
    results = []
    for i, r in enumerate(rows, start=1):
        p = None
        for _ in range(3):  # thử lại để đo đủ; trong ứng dụng lỗi là về Gemini ngay
            p = jev.probability(redact_pii_checked(r["source_vi"])[0], redact_pii_checked(r["answer"])[0])
            if p is not None:
                break
            errors += 1
            jev.resume()
            time.sleep(1)
        results.append({"id": short_hash(r["id"]), "label": r["label"], "source": r["source"], "p": p})
        if i % 20 == 0:
            print(f"  đã đo {i}/{len(rows)}")
        time.sleep(args.sleep)

    print(f"Lỗi Jev (đã thử lại): {errors}; không đo được: {sum(x['p'] is None for x in results)}")
    print("ngưỡng   n    TP   FP   FN   TN   precision  cận dưới 95%  tiết kiệm  accuracy")
    table = [confusion(results, t) for t in THRESHOLDS]
    fmt = lambda v: "   —   " if v is None else f"{v:7.3f}"  # noqa: E731
    for c in table:
        print(f"{c['threshold']:<6} {c['n']:4} {c['tp']:4} {c['fp']:4} {c['fn']:4} {c['tn']:4}   {fmt(c['precision'])}   "
              f"{fmt(c['precision_wilson_lower95'])}      {fmt(c['coverage'])}   {fmt(c['accuracy'])}")
    print("FP = bài CHƯA đúng nhưng Jev cho qua (người học nhận điểm đúng sai). Bật cờ chỉ khi cận dưới 95% của precision đủ cao.")
    out = ROOT / "experiments" / f"jev_pregrade_real_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json"
    out.write_text(json.dumps({"label": "sau đăng ký", "model": settings.jev_model, "errors": errors, "thresholds": table,
                               "rows": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("đã ghi", out.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
