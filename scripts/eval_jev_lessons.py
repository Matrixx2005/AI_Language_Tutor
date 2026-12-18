"""So sánh chọn bài học: dense (hiện tại) và Jev, trên tập DEV (không đụng test). Gọi API TypeSafe thật, cần TYPESAFE_API_KEY.

  python scripts/eval_jev_lessons.py          # in bảng số đo và ghi experiments/jev_lessons_dev_<thời điểm>.json
"""
from __future__ import annotations

import json
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.retrieval.jev import JevError, JevSettings, get_lesson_picker  # noqa: E402
from app.retrieval.service import build_retriever  # noqa: E402


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    picker = get_lesson_picker()
    if picker is None:
        print("Chưa có TYPESAFE_API_KEY trong .env")
        return 1
    raw = json.loads((ROOT / "data/evaluation/rag_queries_v2.json").read_text(encoding="utf-8"))
    queries = raw if isinstance(raw, list) else next(v for v in raw.values() if isinstance(v, list))
    dense, rows, errors = build_retriever("dense"), [], 0
    for q in (q for q in queries if q["split"] == "dev"):
        docs = dense.search(q["query"], "en", 3, None)
        pick = None
        for _ in range(3):  # đếm mọi lần lỗi nhưng thử lại để vẫn đo đủ câu; trong ứng dụng thì lỗi là dùng cách cũ ngay
            try:
                started = time.perf_counter()
                pick = picker.pick(q["query"], "en")
                break
            except JevError as exc:
                errors += 1
                picker.resume()
                print("lỗi Jev:", exc)
        if pick is None:
            continue
        gold = q["document_id"] if q["expected"] == "document" else None
        rows.append({"query_id": q["query_id"], "language": q["language"], "gold": gold, "dense": [d.document_id for d in docs], "dense_score": docs[0].score,
                     "jev": pick.document_id, "jev_probability": pick.probability, "covered": pick.covered, "ms": round((time.perf_counter() - started) * 1000)})
    ans, none = [r for r in rows if r["gold"]], [r for r in rows if not r["gold"]]
    print(f"{len(ans)} câu có bài, {len(none)} câu ngoài kho, {errors} lỗi")
    for name, pool in (("tất cả", ans), ("tiếng Việt", [r for r in ans if r["language"] == "vi"]), ("tiếng Anh", [r for r in ans if r["language"] == "en"])):
        if pool:
            print(f"{name:11} n={len(pool):3}  đúng bài hạng 1: dense {sum(r['dense'][0] == r['gold'] for r in pool)}, Jev {sum(r['jev'] == r['gold'] for r in pool)}"
                  f"  | trong top-3 dense: {sum(r['gold'] in r['dense'] for r in pool)}")
    for t in (0.1, 0.2, 0.3, 0.5, 0.7):
        print(f"covered < {t}: bỏ nhầm {sum(r['covered'] < t for r in ans)}/{len(ans)}, loại đúng {sum(r['covered'] < t for r in none)}/{len(none)}")
    print("thời gian Jev (ms): giữa", statistics.median(r["ms"] for r in rows), "lâu nhất", max(r["ms"] for r in rows))
    out = ROOT / "experiments" / f"jev_lessons_dev_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json"
    out.write_text(json.dumps({"model": JevSettings().jev_model, "split": "dev", "errors": errors, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("đã ghi", out.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
