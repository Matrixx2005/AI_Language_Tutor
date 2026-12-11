"""Tuần 13 – Lượt 6 (D6): KIỂM TRA PHỤ bằng truy vấn do người viết độc lập (phiếu TRUY_VAN_DOC_LAP) — chạy ĐÚNG MỘT LẦN.

  python scripts/independent_query_check.py                          # từ chối (mặc định), chỉ in điều kiện
  python scripts/independent_query_check.py --i-know-this-runs-once  # chạy thật: BM25, Dense, Hybrid

KIỂM TRA PHỤ, SAU ĐĂNG KÝ, MỘT LẦN, KHÔNG THAY KẾT QUẢ TEST SPLIT. Không ghi vào experiments/. 0 LLM.
Chỉ dùng code truy hồi sẵn có (app.retrieval) và bootstrap của eval_common; không sửa gì trong đó.
"""
from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import import_review as ir
import review_common as rc

NOTICE = "KIỂM TRA PHỤ, SAU ĐĂNG KÝ, MỘT LẦN, KHÔNG THAY KẾT QUẢ TEST SPLIT"
MODES = ("bm25", "dense", "hybrid")
TOP_K = 10
MIN_QUERIES = 20
ROUNDS = 2000
PREFIX = "independent_check_"


class CheckRefused(RuntimeError):
    pass


def load_queries(results_path: Path) -> list[dict]:
    rows = rc.read_json(results_path)["packs"].get(ir.OWN, {}).get("rows", []) if results_path.exists() else []
    return [{"id": r["id"], "query": r["answers"]["truy_van"], "document_id": r["answers"]["bai_dap_an"].split(" | ")[0]} for r in rows]


def rank_of(expected: str, document_ids: list[str]) -> int | None:
    """Hạng (từ 1) của bài đúng; nhiều đoạn cùng bài chỉ tính lần đầu."""
    unique = list(dict.fromkeys(document_ids))
    return unique.index(expected) + 1 if expected in unique else None


def metrics(ranks: list[int | None]) -> dict:
    from eval_common import bootstrap_ci

    per_query = {"R@1": [float(r is not None and r <= 1) for r in ranks], "R@3": [float(r is not None and r <= 3) for r in ranks],
                 "MRR": [1.0 / r if r else 0.0 for r in ranks]}
    return {name: bootstrap_ci(values, rounds=ROUNDS, seed=rc.SEED) for name, values in per_query.items()}


def evaluate(queries: list[dict], search: Callable[[str, str], list[str]]) -> dict:
    """search(mode, query) → danh sách document_id theo hạng."""
    out = {}
    for mode in MODES:
        found = [(q, search(mode, q["query"])) for q in queries]
        ranks = [rank_of(q["document_id"], docs) for q, docs in found]
        out[mode] = {"metrics": metrics(ranks),
                     "per_query": [{"id": q["id"], "rank": r, "top3": docs[:3]} for (q, docs), r in zip(found, ranks)]}
    return out


def real_search() -> Callable[[str, str], list[str]]:
    from app.core.config import get_settings
    from app.retrieval.service import build_retriever

    settings = get_settings()
    retrievers = {m: build_retriever(m, settings) for m in MODES}
    return lambda mode, query: [d.document_id for d in retrievers[mode].search(query, "en", TOP_K)]


def check_allowed(confirmed: bool, out_dir: Path) -> None:
    if not confirmed:
        raise CheckRefused("Chưa xác nhận. Phép đo này chỉ chạy MỘT LẦN: thêm --i-know-this-runs-once khi đã chắc chắn.")
    if old := sorted(out_dir.glob(f"{PREFIX}*.json")):
        raise CheckRefused(f"ĐÃ CHẠY RỒI ({old[0].name}) — không chạy lần hai.")


def run(*, confirmed: bool, results_path: Path = ir.DEFAULT_OUT, out_dir: Path = rc.REVIEW_DIR,
        search: Callable[[str, str], list[str]] | None = None, now: datetime | None = None) -> Path:
    """Chạy và ghi đúng một file kết quả. `search` cho phép test truyền truy hồi giả."""
    check_allowed(confirmed, out_dir)
    rc.ensure_writable(out_dir / "x")
    queries = load_queries(results_path)
    if len(queries) < MIN_QUERIES:
        raise CheckRefused(f"Mới có {len(queries)} truy vấn độc lập (cần ≥ {MIN_QUERIES}): điền và nhập phiếu {ir.OWN} trước.")
    stamp = now or datetime.now(UTC)
    result = {"notice": NOTICE, "label": rc.LABEL, "ran_at": stamp.isoformat(timespec="seconds"), "n_queries": len(queries),
              "config": {"modes": list(MODES), "top_k": TOP_K, "bootstrap_rounds": ROUNDS, "seed": rc.SEED},
              "sources_sha256": {"corpus": rc.sha256_text(rc.CORPUS), "review_results": rc.sha256_text(results_path)},
              "results": evaluate(queries, search or real_search())}
    out = out_dir / f"{PREFIX}{stamp:%Y%m%dT%H%M%SZ}.json"
    rc.write_json(out, result)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--i-know-this-runs-once", dest="confirmed", action="store_true")
    args = parser.parse_args(argv)
    print(NOTICE)
    try:
        out = run(confirmed=args.confirmed)
    except CheckRefused as e:
        print(f"TỪ CHỐI: {e}", file=sys.stderr)
        return 2
    for mode, r in rc.read_json(out)["results"].items():
        print(f"{mode:8}" + "  ".join(f"{k}={v['mean']} {v['ci95']}" for k, v in r["metrics"].items()))
    print(f"Đã ghi {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
