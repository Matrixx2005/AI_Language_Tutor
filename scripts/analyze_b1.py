"""Tuần 7B — áp dụng QUY TẮC ĐÃ ĐĂNG KÝ (docs/tuan-07/EVAL_PREREGISTRATION.md mục 4) lên kết quả B1 test split.

Chỉ đọc experiments/retrieval_test_*.json (bất biến) → ghi experiments/b1_test_decision.json. Bootstrap 2000 lần, seed 20261201
(theo đăng ký; khác với bootstrap 1000/20261128 mà eval_retrieval.py tự ghi vào file kết quả — cả hai đều được báo cáo).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import eval_common as ec  # noqa: E402


def main() -> int:
    path = sorted((ROOT / "experiments").glob("retrieval_test_*.json"))[0]
    data = json.loads(path.read_text(encoding="utf-8"))
    res = {r["method"]: r for r in data["results"]}

    def per_query(method: str, k: int | None) -> list[float]:
        rows = [q for q in res[method]["per_query"] if q["gold"]]
        if k is None:
            return [1.0 / q["gold_rank"] if q["gold_rank"] else 0.0 for q in rows]
        return [1.0 if q["gold_rank"] and q["gold_rank"] <= k else 0.0 for q in rows]

    out = {"source": path.name, "rule": "docs/tuan-07/EVAL_PREREGISTRATION.md mục 4", "bootstrap": {"rounds": ec.BOOTSTRAP_ROUNDS, "seed": ec.BOOTSTRAP_SEED},
           "per_method": {m: {f"recall@{k}": ec.bootstrap_ci(per_query(m, k)) for k in (1, 3, 5)} | {"mrr@10": ec.bootstrap_ci(per_query(m, None))}
                          for m in res}}
    h3, d3 = per_query("hybrid", 3), per_query("dense", 3)
    pb = ec.paired_bootstrap(h3, d3)
    out["H1"] = {"delta_recall@3_hybrid_minus_dense": pb, "mcnemar": ec.mcnemar_exact([bool(x) for x in h3], [bool(x) for x in d3]),
                 "decision": ec.decide_h1(pb), "mrr@10_secondary": ec.paired_bootstrap(per_query("hybrid", None), per_query("dense", None))}
    (ROOT / "experiments" / "b1_test_decision.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out["H1"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
