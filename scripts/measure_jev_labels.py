"""Đo chất lượng nhãn Jev bước 7 (sau đăng ký) từ bảng ai_labels. CHỈ ĐỌC DB, KHÔNG BAO GIỜ gọi Jev.

Nhãn phải được tạo trước bằng scripts/jev_tag_exercises.py và scripts/jev_label_errors.py (cờ --i-know-real-jev,
khi chủ dự án cho phép). Theo docs/JEV_BUOC_7_KE_HOACH.md:

Hướng 1 — bài tập `approved` (người đã duyệt bài học/cấp độ): tỉ lệ Jev khớp bài học, khớp cấp độ, ma trận nhầm lẫn.
  Bài `rejected_by_human`: Jev có báo "không đồng ý" (lệch BÀI HỌC, như cờ trên trang duyệt) NHIỀU HƠN bài approved
  không? Không hơn → hướng 1 không có giá trị.
Hướng 2 — bài sai của người lớn: Jev so với loại lỗi Gemini đã gán (độ khớp, macro-F1). Nhãn Gemini có nhiễu: chuẩn
  thật là ~100 bài do NGƯỜI gán (--human-labels CSV attempt_id,error_type); có file đó thì đo cả Gemini so với người.

  python scripts/measure_jev_labels.py              # mặc định: chỉ ĐẾM số bài/nhãn có thể đo
  python scripts/measure_jev_labels.py --report     # tính số đo, ghi experiments/jev_labels_*.json
  python scripts/measure_jev_labels.py --report --human-labels nhan_loi.csv

Không in và không ghi nội dung bài làm, email hay user_id. File kết quả chỉ có số tổng hợp và mã băm attempt_id.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from jev_tag_exercises import ROOT, open_session  # noqa: E402  (tự thêm backend/ vào sys.path)
from measure_jev_pregrade import short_hash, wilson_lower  # noqa: E402

HUMAN_GOLD_TARGET = 100
MIN_REJECTED = 10  # ít hơn thì chưa kết luận được về giá trị hướng 1


# ---------- Hàm thuần (test được, không cần DB) ----------

def rate(hits: int, n: int) -> dict:
    return {"hits": hits, "n": n, "rate": hits / n if n else None, "wilson_lower95": wilson_lower(hits, n)}


def confusion_matrix(pairs: list[tuple[str, str]]) -> dict[str, dict[str, int]]:
    """pairs = (thật, Jev) → {thật: {Jev: số lần}}."""
    out: dict[str, dict[str, int]] = defaultdict(dict)
    for truth, pred in pairs:
        out[truth][pred] = out[truth].get(pred, 0) + 1
    return {k: dict(sorted(v.items())) for k, v in sorted(out.items())}


def per_class_f1(pairs: list[tuple[str, str]]) -> dict:
    """Precision/recall/F1 từng lớp + macro-F1 trên các lớp có mặt ở nhãn chuẩn (lớp Jev bịa ra vẫn làm giảm precision)."""
    classes = sorted({t for t, _ in pairs})
    stats = {}
    for c in classes:
        tp = sum(t == c and p == c for t, p in pairs)
        fp = sum(t != c and p == c for t, p in pairs)
        fn = sum(t == c and p != c for t, p in pairs)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        stats[c] = {"support": tp + fn, "precision": precision, "recall": recall, "f1": f1}
    return {"classes": stats, "macro_f1": sum(s["f1"] for s in stats.values()) / len(stats) if stats else None,
            "agreement": rate(sum(t == p for t, p in pairs), len(pairs))}


def exercise_report(items: list[dict]) -> dict:
    """items: {review_status, document_id, level_code, jev_lesson, jev_level} — bài đã có đủ 2 nhãn Jev."""
    approved = [x for x in items if x["review_status"] == "approved"]
    rejected = [x for x in items if x["review_status"] == "rejected_by_human"]
    disagree = lambda x: x["jev_lesson"] != x["document_id"]  # noqa: E731  (giống cờ trên trang duyệt: chỉ lệch bài học)
    lesson_errors = Counter((x["document_id"], x["jev_lesson"]) for x in approved if x["jev_lesson"] != x["document_id"])
    report = {
        "approved": {
            "lesson_match": rate(sum(x["jev_lesson"] == x["document_id"] for x in approved), len(approved)),
            "level_match": rate(sum(x["jev_level"] == x["level_code"] for x in approved), len(approved)),
            "level_confusion": confusion_matrix([(x["level_code"], x["jev_level"]) for x in approved]),
            "top_lesson_confusions": [{"truth": t, "jev": p, "count": c} for (t, p), c in lesson_errors.most_common(15)],
        },
        "disagree_approved": rate(sum(map(disagree, approved)), len(approved)),
        "disagree_rejected": rate(sum(map(disagree, rejected)), len(rejected)),
    }
    report["value_verdict"] = value_verdict(report["disagree_approved"], report["disagree_rejected"])
    return report


def value_verdict(approved: dict, rejected: dict) -> str:
    """Kết luận về giá trị hướng 1 theo kế hoạch: Jev phải báo "không đồng ý" NHIỀU HƠN ở bài bị loại."""
    if not approved["n"] or not rejected["n"]:
        return "CHƯA ĐO ĐƯỢC: cần nhãn Jev trên cả bài approved và bài rejected_by_human."
    if rejected["rate"] <= approved["rate"]:
        return ("KHÔNG CÓ GIÁ TRỊ: Jev không báo 'không đồng ý' nhiều hơn ở bài người duyệt đã loại "
                f"({rejected['rate']:.0%} so với {approved['rate']:.0%} ở bài approved). Nên dừng hướng 1.")
    if rejected["n"] < MIN_REJECTED:
        return (f"CHƯA KẾT LUẬN: bài bị loại có tỉ lệ 'không đồng ý' cao hơn ({rejected['rate']:.0%} so với "
                f"{approved['rate']:.0%}) nhưng mới có {rejected['n']} bài bị loại (cần ít nhất {MIN_REJECTED}).")
    if rejected["wilson_lower95"] <= approved["rate"]:
        return (f"CHƯA CHẮC: tỉ lệ 'không đồng ý' ở bài bị loại cao hơn ({rejected['rate']:.0%} so với {approved['rate']:.0%}) "
                "nhưng cận dưới 95% chưa vượt tỉ lệ ở bài approved. Cần thêm bài bị loại.")
    return (f"CÓ TÍN HIỆU: Jev báo 'không đồng ý' ở bài bị loại nhiều hơn rõ rệt ({rejected['rate']:.0%} so với "
            f"{approved['rate']:.0%}). Vẫn chỉ là gợi ý cho người duyệt.")


def error_report(items: list[dict], human: dict[str, str]) -> dict:
    """items: {attempt_id, graded_by, gemini (list loại lỗi Gemini trả, có thể rỗng), default (ex.error_type), jev}."""
    gemini = [x for x in items if x["graded_by"] == "llm" and x["gemini"]]
    report = {
        "n_labelled": len(items),
        # Nhãn chính của Gemini = lỗi đầu tiên; "trong tập" = Jev trùng bất kỳ lỗi nào Gemini nêu.
        "vs_gemini_main": per_class_f1([(x["gemini"][0], x["jev"]) for x in gemini]),
        "vs_gemini_any": rate(sum(x["jev"] in x["gemini"] for x in gemini), len(gemini)),
        "gemini_other": {
            "n": sum(x["gemini"] == ["other"] for x in gemini),
            "jev_specific": sum(x["gemini"] == ["other"] and x["jev"] != "other" for x in gemini),
            "note": "Jev đưa về loại cụ thể — ĐÚNG hay không chỉ biết khi có nhãn người.",
        },
        "rule_graded": {
            "jev_equals_default": rate(sum(x["jev"] == x["default"] for x in items if x["graded_by"] == "rule"),
                                       sum(x["graded_by"] == "rule" for x in items)),
            "note": "Bài chấm bằng luật nhận luôn error_type của bài; khác nhau chưa chắc Jev đúng — cần nhãn người.",
        },
        "jev_distribution": dict(Counter(x["jev"] for x in items).most_common()),
    }
    gold = [x for x in items if x["attempt_id"] in human]
    report["human_gold"] = {"n": len(gold), "target": HUMAN_GOLD_TARGET}
    if gold:
        report["human_gold"]["jev_vs_human"] = per_class_f1([(human[x["attempt_id"]], x["jev"]) for x in gold])
        with_gemini = [x for x in gold if x["graded_by"] == "llm" and x["gemini"]]
        report["human_gold"]["gemini_vs_human"] = per_class_f1([(human[x["attempt_id"]], x["gemini"][0]) for x in with_gemini])
    return report


def load_human_labels(path: Path, taxonomy: set[str]) -> dict[str, str]:
    """CSV attempt_id,error_type do người gán. Loại ngoài danh mục bị bỏ (báo số dòng bỏ)."""
    out, skipped = {}, 0
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            value = (row.get("error_type") or "").strip()
            if value in taxonomy:
                out[(row.get("attempt_id") or "").strip()] = value
            else:
                skipped += 1
    if skipped:
        print(f"Bỏ {skipped} dòng nhãn người có error_type ngoài danh mục hoặc trống.")
    return out


# ---------- Đọc DB ----------

def load_exercise_items(db, model: str) -> list[dict]:
    from sqlalchemy import select

    from app.models import AiLabel, Exercise

    rows = db.execute(select(Exercise.review_status, Exercise.document_id, Exercise.level_code, AiLabel.target_id, AiLabel.kind,
                             AiLabel.value)
                      .join(AiLabel, (AiLabel.target_id == Exercise.exercise_id) & (AiLabel.target_kind == "exercise"))
                      .where(AiLabel.model == model, AiLabel.kind.in_(("lesson", "level"))))
    by_ex: dict = {}
    for status, doc, level, tid, kind, value in rows:
        item = by_ex.setdefault(tid, {"review_status": status, "document_id": doc, "level_code": level})
        item["jev_" + kind] = value
    return [x for x in by_ex.values() if "jev_lesson" in x and "jev_level" in x]


def load_error_items(db, model: str) -> list[dict]:
    """Chỉ bài của người lớn (nhãn của tài khoản đã đổi nhóm tuổi/đã xóa không được tính)."""
    from sqlalchemy import select

    from app.models import AiLabel, Exercise, ExerciseAttempt, LearnerProfile

    q = (select(ExerciseAttempt.attempt_id, ExerciseAttempt.graded_by, ExerciseAttempt.feedback, Exercise.error_type, AiLabel.value)
         .join(AiLabel, (AiLabel.target_id == ExerciseAttempt.attempt_id) & (AiLabel.target_kind == "attempt"))
         .join(Exercise, Exercise.exercise_id == ExerciseAttempt.exercise_id)
         .join(LearnerProfile, LearnerProfile.user_id == ExerciseAttempt.user_id)
         .where(AiLabel.model == model, AiLabel.kind == "error_type", LearnerProfile.age_group == "adult"))
    items = []
    for aid, graded_by, feedback, default, jev in db.execute(q):
        errors = (feedback or {}).get("errors") or []
        gemini = [e["error_type"] for e in errors if isinstance(e, dict) and e.get("error_type")]
        items.append({"attempt_id": str(aid), "graded_by": graded_by, "gemini": gemini, "default": default, "jev": jev})
    return items


def count_targets(db) -> dict:
    from sqlalchemy import func, select

    from app.models import Exercise

    statuses = dict(db.execute(select(Exercise.review_status, func.count()).where(Exercise.validation_status == "validated")
                               .group_by(Exercise.review_status)).all())
    return {"validated_by_review_status": statuses}


def fmt(v) -> str:
    return "—" if v is None else f"{v:.0%}"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--report", action="store_true", help="tính số đo và ghi experiments/jev_labels_*.json")
    parser.add_argument("--human-labels", type=Path, help=f"CSV attempt_id,error_type do người gán (cần ~{HUMAN_GOLD_TARGET} bài)")
    parser.add_argument("--language", default="en")
    args = parser.parse_args()

    from app.core.languages import get_language_config
    from app.retrieval.jev import JevSettings
    from app.services.week10 import _table_ready

    model = JevSettings().jev_model
    taxonomy = {t.id for t in get_language_config(args.language).error_taxonomy}
    human = load_human_labels(args.human_labels, taxonomy) if args.human_labels else {}
    with open_session() as db:
        counts = count_targets(db)
        ready = _table_ready(db, "ai_labels")
        ex_items = load_exercise_items(db, model) if ready else []
        err_items = load_error_items(db, model) if ready else []
    by_status = counts["validated_by_review_status"]
    print(f"Bài validated theo trạng thái duyệt: {by_status or 'không có'}")
    if not ready:
        print("DB chưa có bảng ai_labels: chạy `cd backend && alembic upgrade head`.")
    print(f"Bài có đủ nhãn Jev ({model}): {len(ex_items)} — "
          f"approved {sum(x['review_status'] == 'approved' for x in ex_items)}, "
          f"rejected_by_human {sum(x['review_status'] == 'rejected_by_human' for x in ex_items)}")
    print(f"Bài sai (người lớn) có nhãn Jev: {len(err_items)} — có loại lỗi Gemini {sum(x['graded_by'] == 'llm' and bool(x['gemini']) for x in err_items)}, "
          f"chấm bằng luật {sum(x['graded_by'] == 'rule' for x in err_items)}; có nhãn người {sum(x['attempt_id'] in human for x in err_items)}"
          f"/{HUMAN_GOLD_TARGET} cần có")
    print(f"Nhắc: nhãn Gemini có nhiễu — cần khoảng {HUMAN_GOLD_TARGET} bài sai do NGƯỜI gán loại lỗi (--human-labels) làm chuẩn.")
    if not args.report:
        print("Chưa tính số đo. Thêm --report để tính (không gọi Jev; chỉ đọc nhãn đã có).")
        return 0

    d1, d2 = exercise_report(ex_items), error_report(err_items, human)
    a = d1["approved"]
    print("\n== Hướng 1: bài học/cấp độ (trên bài approved) ==")
    print(f"Khớp bài học: {fmt(a['lesson_match']['rate'])} (n={a['lesson_match']['n']}, cận dưới 95% {fmt(a['lesson_match']['wilson_lower95'])})")
    print(f"Khớp cấp độ: {fmt(a['level_match']['rate'])} (n={a['level_match']['n']}, cận dưới 95% {fmt(a['level_match']['wilson_lower95'])})")
    print(f"Ma trận cấp độ (thật → Jev): {a['level_confusion']}")
    print(f"'Không đồng ý' (lệch bài học): approved {fmt(d1['disagree_approved']['rate'])} (n={d1['disagree_approved']['n']}), "
          f"rejected_by_human {fmt(d1['disagree_rejected']['rate'])} (n={d1['disagree_rejected']['n']})")
    print("Kết luận:", d1["value_verdict"])
    g = d2["vs_gemini_main"]
    print("\n== Hướng 2: loại lỗi (so với Gemini — chuẩn có nhiễu) ==")
    print(f"Khớp lỗi chính: {fmt(g['agreement']['rate'])} (n={g['agreement']['n']}); macro-F1 {fmt(g['macro_f1'])}; "
          f"Jev trùng một lỗi bất kỳ Gemini nêu: {fmt(d2['vs_gemini_any']['rate'])}")
    print(f"Gemini ghi 'other': {d2['gemini_other']['n']} bài, Jev đưa về loại cụ thể {d2['gemini_other']['jev_specific']} (chưa biết đúng/sai)")
    hg = d2["human_gold"]
    if hg["n"]:
        print(f"Nhãn người ({hg['n']} bài): Jev macro-F1 {fmt(hg['jev_vs_human']['macro_f1'])}, Gemini macro-F1 {fmt(hg['gemini_vs_human']['macro_f1'])}")
    if hg["n"] < HUMAN_GOLD_TARGET:
        print(f"CHƯA ĐỦ CHUẨN: mới có {hg['n']}/{HUMAN_GOLD_TARGET} bài do người gán — chưa được dùng số đo hướng 2 để quyết định pha 2.")
    out = ROOT / "experiments" / f"jev_labels_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json"
    rows = [{"id": short_hash(x["attempt_id"]), "graded_by": x["graded_by"], "gemini": x["gemini"], "jev": x["jev"],
             "human": human.get(x["attempt_id"])} for x in err_items]
    out.write_text(json.dumps({"label": "sau đăng ký", "model": model, "counts": counts, "direction1": d1, "direction2": d2,
                               "direction2_rows": rows}, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print("\nđã ghi", out.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
