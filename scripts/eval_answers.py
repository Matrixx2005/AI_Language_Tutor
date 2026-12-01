"""Tuần 7B — B2: đánh giá CÂU TRẢ LỜI của gia sư ở 3 chế độ llm_only / dense / hybrid (đăng ký trước).

Chạy đúng đường ống thật của ứng dụng (services.chat.send_message: truy xuất → prompt → LLM → kiểm tra trích dẫn) trên DB TEST
với một tài khoản giả lập (is_synthetic), mỗi (truy vấn, chế độ) một cuộc trò chuyện MỚI (không có lịch sử). Cấu hình bị ép theo
manifest đóng băng (scripts/eval_freeze.py): không viết lại truy vấn, không ngưỡng tin cậy, không ngữ cảnh người học.

  python scripts/eval_answers.py --dry-run                                   # kế hoạch + ngân sách, KHÔNG gọi API
  python scripts/eval_answers.py --provider fake --split dev --limit 3       # thử đường ống bằng LLM giả (không ghi experiments/)
  python scripts/eval_answers.py --split test --max-calls 103 --i-understand-this-uses-the-test-split
  python scripts/eval_answers.py --make-rating experiments/answers_test_<stamp>.json   # phiếu chấm mù cho người
  python scripts/eval_answers.py --score-rating docs/HUMAN_RATING.csv                   # giải mã nhãn + trung bình, CI

Test split chỉ chạy MỘT lần (có tệp *.partial.jsonl để tiếp tục khi bị ngắt). Lỗi LLM → thử lại tối đa 1 lần (ghi lại).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import stat
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

import eval_common as ec  # noqa: E402

OUT_DIR = ROOT / "experiments"
QUERIES = ROOT / "data" / "evaluation" / "rag_queries_v2.json"
MODES = ("llm_only", "dense", "hybrid")
TEST_FLAG = "--i-understand-this-uses-the-test-split"
EVAL_EMAIL = "eval-answers@example.com"
EVAL_LEVEL = "A2"
MIN_SECONDS_BETWEEN_CALLS = 8.0  # ≤ 7,5 lời gọi/phút (gói miễn phí 15 RPM)
RATING_SEED = 20261201
RATING_PER_MODE = 10
RATING_FILE = ROOT / "docs" / "HUMAN_RATING.csv"
RATING_KEY = OUT_DIR / "human_rating_KEY_DO_NOT_OPEN_BEFORE_RATING.json"
CRITERIA = ("dung_1_5", "de_hieu_1_5", "huu_ich_1_5")


def load_queries(split: str) -> list[dict]:
    data = json.loads(QUERIES.read_text(encoding="utf-8"))
    return [q for q in data["queries"] if q["split"] == split]


def plan(queries: list[dict]) -> list[tuple[dict, str]]:
    """Thứ tự cố định: mỗi truy vấn chạy đủ 3 chế độ, xoay vòng chế độ đầu tiên để cân bằng thứ tự theo thời gian."""
    items = []
    for i, q in enumerate(queries):
        for k in range(len(MODES)):
            items.append((q, MODES[(i + k) % len(MODES)]))
    return items


# ---------- Chỉ số tự động (hàm thuần) ----------


def item_metrics(rec: dict) -> dict:
    """Chỉ số của một câu trả lời đã lưu. `rec` có: answer, mode, language, expected, gold, sources, citations, error."""
    answer = rec.get("answer") or ""
    sources = rec.get("sources") or []
    cited = {s["document_id"] for s in sources if s.get("cited")}
    markers = ec.citation_numbers(answer)
    return {
        "ok": rec.get("error") is None,
        "refusal": ec.is_refusal(answer),
        "vietnamese": ec.is_vietnamese(answer),
        "has_valid_citation": bool((rec.get("citations") or {}).get("valid")),
        "had_invalid_citation": bool((rec.get("citations") or {}).get("invalid")),
        # llm_only không có tài liệu: mọi [n] trong câu trả lời là trích dẫn KHÔNG có căn cứ.
        "unsupported_markers": bool(markers) and rec["mode"] == "llm_only",
        "gold_retrieved": rec.get("gold") in {s["document_id"] for s in sources} if rec.get("gold") else None,
        "gold_cited": (rec.get("gold") in cited) if rec.get("gold") else None,
        "chars": len(answer),
    }


def summarize(records: list[dict]) -> dict:
    by_mode: dict[str, dict] = {}
    for mode in MODES:
        rows = [r for r in records if r["mode"] == mode]
        ok = [r for r in rows if r.get("error") is None]
        m = [item_metrics(r) for r in ok]
        answerable = [(r, x) for r, x in zip(ok, m) if r["expected"] == "document"]
        none = [(r, x) for r, x in zip(ok, m) if r["expected"] == "none"]
        vi_q = [x for r, x in zip(ok, m) if r["language"] == "vi"]
        lat = [r["latency_ms"] for r in ok if r.get("latency_ms") is not None]
        by_mode[mode] = {
            "n": len(rows), "n_ok": len(ok), "n_errors": len(rows) - len(ok), "n_retried": sum(1 for r in rows if r.get("retried")),
            "gold_cited": ec.bootstrap_ci([float(x["gold_cited"]) for _, x in answerable]),
            "gold_retrieved": ec.bootstrap_ci([float(x["gold_retrieved"]) for _, x in answerable]) if mode != "llm_only" else None,
            "has_valid_citation": ec.bootstrap_ci([float(x["has_valid_citation"]) for x in m]),
            "had_invalid_citation_removed": ec.bootstrap_ci([float(x["had_invalid_citation"]) for x in m]),
            "unsupported_citation_markers": ec.bootstrap_ci([float(x["unsupported_markers"]) for x in m]),
            "refusal_on_none": {"k": sum(x["refusal"] for _, x in none), "n": len(none)},
            "false_refusal_on_answerable": ec.bootstrap_ci([float(x["refusal"]) for _, x in answerable]),
            "vietnamese_when_vi_question": ec.bootstrap_ci([float(x["vietnamese"]) for x in vi_q]),
            "chars_median": ec.percentile([x["chars"] for x in m], 0.5),
            "latency_ms": {"p50": ec.percentile(lat, 0.5), "p95": ec.percentile(lat, 0.95)},
            "tokens": {"input_mean": ec.mean([r["input_tokens"] for r in ok if r.get("input_tokens")]),
                       "output_mean": ec.mean([r["output_tokens"] for r in ok if r.get("output_tokens")])},
        }
    return by_mode


def paired(records: list[dict], metric: str, a: str, b: str, expected: str = "document") -> dict:
    """So sánh cặp trên các truy vấn mà CẢ HAI chế độ đều trả lời được (không lỗi)."""
    idx = {(r["query_id"], r["mode"]): r for r in records if r.get("error") is None and r["expected"] == expected}
    qids = sorted({q for q, m in idx if m == a} & {q for q, m in idx if m == b})
    va = [bool(item_metrics(idx[(q, a)])[metric]) for q in qids]
    vb = [bool(item_metrics(idx[(q, b)])[metric]) for q in qids]
    return {"a": a, "b": b, "metric": metric, "n_pairs": len(qids),
            "bootstrap": ec.paired_bootstrap([float(x) for x in va], [float(x) for x in vb]), "mcnemar": ec.mcnemar_exact(va, vb)}


def analyze(records: list[dict]) -> dict:
    return {
        "by_mode": summarize(records),
        "H2_gold_cited": {"hybrid_vs_llm_only": paired(records, "gold_cited", "hybrid", "llm_only"),
                          "dense_vs_llm_only": paired(records, "gold_cited", "dense", "llm_only"),
                          "hybrid_vs_dense": paired(records, "gold_cited", "hybrid", "dense")},
        "H3_refusal_on_none": {m: summarize(records)[m]["refusal_on_none"] for m in MODES},
        "false_refusal_hybrid_vs_llm_only": paired(records, "refusal", "hybrid", "llm_only"),
    }


# ---------- Chạy ----------


def _engine_and_user(provider: str):
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session

    from app.core.config import get_settings
    from app.models import User
    from app.schemas.auth import RegisterRequest
    from app.services.auth import register_user

    engine = create_engine(get_settings().database_url(test=True))
    db = Session(engine)
    user = db.scalar(select(User).where(User.email == EVAL_EMAIL))
    if user is None:
        register_user(db, RegisterRequest(email=EVAL_EMAIL, password=os.urandom(16).hex()))
        user = db.scalar(select(User).where(User.email == EVAL_EMAIL))
        user.is_synthetic = True
    user.profile.current_level_code = EVAL_LEVEL
    db.commit()
    return engine, db, user


def _cleanup(db, user) -> None:
    sys.path.insert(0, str(ROOT / "scripts"))
    from seed_demo import cleanup

    cleanup(db, user.email)  # xóa phiên/tin nhắn của tài khoản giả lập; llm_usage giữ (user_id → NULL) để đếm ngân sách


def run(args) -> int:
    from unittest import mock

    import eval_freeze
    from app.core.errors import AppError
    from app.retrieval.service import build_retriever
    from app.services import chat as chat_service

    queries = load_queries(args.split)
    items = plan(queries)[: args.limit] if args.limit else plan(queries)
    real = args.provider == "gemini"
    settings = eval_freeze.eval_settings()
    if not real:
        settings = settings.model_copy(update={"llm_provider": "fake"})

    if args.split == "test":
        if not args.allow_test or not real:
            print(f"TỪ CHỐI: test split cần --provider gemini và {TEST_FLAG}.", file=sys.stderr)
            return 2
        done = sorted(OUT_DIR.glob("answers_test_*.json"))
        if done:
            print(f"TỪ CHỐI: B2 trên test split đã chạy ({done[0].name}). Không chạy lại.", file=sys.stderr)
            return 2
        diffs = eval_freeze.check()
        if diffs:
            print(f"TỪ CHỐI: cấu hình lệch manifest đóng băng: {diffs}", file=sys.stderr)
            return 2

    out_dir = OUT_DIR if (real and args.split == "test") else Path(tempfile.mkdtemp(prefix="eval_answers_"))
    partial = out_dir / f"answers_{args.split}.partial.jsonl"
    records = [json.loads(line) for line in partial.read_text(encoding="utf-8").splitlines()] if partial.exists() else []
    done_keys = {(r["query_id"], r["mode"]) for r in records}
    todo = [(q, m) for q, m in items if (q["query_id"], m) not in done_keys]
    planned_calls = sum(1 for _, m in todo) * 2  # tối đa 2 (1 lần thử lại) — trần ngân sách cho kế hoạch xấu nhất
    print(f"Kế hoạch: {len(items)} câu ({len(queries)} truy vấn × {len(MODES)} chế độ), còn {len(todo)}; "
          f"lời gọi dự kiến {len(todo)} (tối đa {planned_calls} nếu mọi câu đều phải thử lại).")
    if real:
        import week7_budget

        left = week7_budget.remaining()
        print(f"Ngân sách Tuần 7 còn {left} lời gọi; --max-calls {args.max_calls}.")
        if args.dry_run:
            return 0
        if args.max_calls is None or len(todo) > args.max_calls or len(todo) > left:
            print("TỪ CHỐI: kế hoạch vượt --max-calls hoặc ngân sách còn lại.", file=sys.stderr)
            return 2
    elif args.dry_run:
        return 0

    from app.llm import build_llm_service

    llm = build_llm_service(settings)
    retrievers = {m: build_retriever(m, settings) for m in ("dense", "hybrid")}
    retrievers["hybrid"].search("warm-up", "en", 1)  # tải BGE-M3 trước khi đo độ trễ
    engine, db, user = _engine_and_user(args.provider)
    calls, last_call = 0, 0.0
    try:
        with mock.patch.object(chat_service, "get_settings", lambda: settings):
            for q, mode in todo:
                rec = {"query_id": q["query_id"], "mode": mode, "language": q["language"], "query_type": q["query_type"],
                       "expected": q["expected"], "gold": q.get("document_id"), "query": q["query"], "retried": False, "error": None}
                for attempt in (1, 2):
                    if real:
                        wait = MIN_SECONDS_BETWEEN_CALLS - (time.monotonic() - last_call)
                        if wait > 0:
                            time.sleep(wait)
                        if calls >= args.max_calls:
                            rec["error"] = "budget_stop"
                            break
                    session = chat_service.create_session(db, user)
                    started = time.perf_counter()
                    last_call = time.monotonic()
                    calls += 1
                    try:
                        _, row = chat_service.send_message(db, llm, user, session.session_id, q["query"], None, rag_mode=mode,
                                                           retriever_for=lambda m: retrievers[m])
                        rec.update(error=None, latency_ms=round((time.perf_counter() - started) * 1000, 1), answer=row.content,
                                   effective_mode=row.rag_mode, rag_fallback=row.rag_fallback, sources=row.sources, citations=row.citations,
                                   input_tokens=row.input_tokens, output_tokens=row.output_tokens, model_id=row.model_id)
                        break
                    except AppError as exc:
                        db.rollback()
                        rec["error"] = exc.code
                        if attempt == 1:
                            rec["retried"] = True
                            time.sleep(10 if real else 0)
                with partial.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
                records.append(rec)
                print(f"{len(records):3d}/{len(items)} {q['query_id']:12s} {mode:8s} {'LỖI ' + rec['error'] if rec['error'] else 'ok'}"
                      f"{' (đã thử lại)' if rec['retried'] else ''}", flush=True)
                if rec["error"] == "budget_stop":
                    break
    finally:
        _cleanup(db, user)
        db.close()
        engine.dispose()

    result = {"run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "split": args.split, "provider": args.provider,
              "n_items": len(records), "llm_calls_made": calls, "level": EVAL_LEVEL, "config": eval_freeze.config_snapshot(),
              "manifest_sha256": json.loads(eval_freeze.MANIFEST.read_text(encoding="utf-8"))["manifest_sha256"] if eval_freeze.MANIFEST.exists() else None,
              "analysis": analyze(records), "records": records}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = out_dir / f"answers_{args.split}_{stamp}.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    if real and args.split == "test":
        digest = hashlib.sha256(out.read_bytes()).hexdigest()
        out.with_suffix(".sha256").write_text(f"{digest}  {out.name}\n", encoding="utf-8")
        os.chmod(out, stat.S_IREAD | stat.S_IRGRP | stat.S_IROTH)
        partial.unlink()
    print(f"Đã lưu {out} — lời gọi LLM trong lần chạy này: {calls}")
    return 0


# ---------- Chấm thủ công (mù) ----------


def make_rating(path: Path) -> int:
    if RATING_FILE.exists() or RATING_KEY.exists():
        print("TỪ CHỐI: phiếu chấm đã tồn tại (không tạo lại để tránh chọn mẫu sau khi xem).", file=sys.stderr)
        return 2
    data = json.loads(path.read_text(encoding="utf-8"))
    rng = random.Random(RATING_SEED)
    pool = [r for r in data["records"] if r.get("error") is None and r["expected"] == "document"]
    chosen = []
    for mode in MODES:
        rows = sorted((r for r in pool if r["mode"] == mode), key=lambda r: r["query_id"])
        chosen += rng.sample(rows, min(RATING_PER_MODE, len(rows)))
    rng.shuffle(chosen)
    key = {}
    with RATING_FILE.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["ma", "cau_hoi", "cau_tra_loi", *CRITERIA, "ghi_chu"])
        for i, r in enumerate(chosen, start=1):
            code = f"R{i:02d}"
            key[code] = {"query_id": r["query_id"], "mode": r["mode"]}
            w.writerow([code, r["query"], ec.strip_citations(r["answer"]), "", "", "", ""])
    RATING_KEY.write_text(json.dumps({"source": path.name, "seed": RATING_SEED, "key": key}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Đã tạo {RATING_FILE} ({len(chosen)} câu, đã bỏ [n] để che chế độ). KHÓA: {RATING_KEY.name} — đừng mở trước khi chấm.")
    return 0


def score_rating(path: Path) -> int:
    key = json.loads(RATING_KEY.read_text(encoding="utf-8"))["key"]
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    scores: dict[str, dict[str, list[float]]] = {m: {c: [] for c in CRITERIA} for m in MODES}
    missing = []
    for r in rows:
        mode = key[r["ma"]]["mode"]
        for c in CRITERIA:
            v = (r.get(c) or "").strip()
            if v not in {"1", "2", "3", "4", "5"}:
                missing.append(f"{r['ma']}.{c}")
                continue
            scores[mode][c].append(float(v))
    result = {"rated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "missing": missing,
              "by_mode": {m: {c: ec.bootstrap_ci(v) for c, v in d.items()} for m, d in scores.items()}}
    (OUT_DIR / "human_rating_results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["by_mode"], ensure_ascii=False, indent=1))
    if missing:
        print(f"Thiếu/không hợp lệ {len(missing)} ô: {missing[:10]}…")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", choices=["dev", "test"], default="dev")
    parser.add_argument("--provider", choices=["gemini", "fake"], default="gemini")
    parser.add_argument("--max-calls", type=int)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(TEST_FLAG, dest="allow_test", action="store_true")
    parser.add_argument("--make-rating", type=Path)
    parser.add_argument("--score-rating", type=Path)
    args = parser.parse_args()
    if args.make_rating:
        return make_rating(args.make_rating)
    if args.score_rating:
        return score_rating(args.score_rating)
    if args.provider == "gemini" and args.split == "dev" and not args.dry_run:
        print("TỪ CHỐI: B2 chỉ dùng lời gọi thật trên test split đã đăng ký; thử đường ống bằng --provider fake.", file=sys.stderr)
        return 2
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
