"""Tuần 7B — ĐÓNG BĂNG cấu hình đánh giá bằng hash (đăng ký trước, docs/tuan-07/EVAL_PREREGISTRATION.md).

  python scripts/eval_freeze.py --write     # ghi experiments/eval_freeze_manifest.json (làm MỘT lần, trước khi chạy test split)
  python scripts/eval_freeze.py --check     # so khớp trạng thái hiện tại với manifest; lệch → exit 1

Manifest gồm sha256 của: file cấu hình ngôn ngữ, corpus, bộ đánh giá (v2), prompt gia sư, các script đánh giá, ảnh chụp
cấu hình RAG/LLM dùng cho đánh giá (KHÔNG có key/secret nào), và "hash index" = sha256 của bảng hash từng chunk mà Qdrant
lưu trong `index_meta` (cùng model + revision). Không ghi gì vào Qdrant/DB.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

MANIFEST = ROOT / "experiments" / "eval_freeze_manifest.json"
FILES = [
    "languages/en.yaml",
    "data/processed/grammar_lessons_v1.json",
    "data/evaluation/rag_queries_v2.json",
    "prompts/en/tutor.md",
    "prompts/en/tutor_rag.md",
    "prompts/en/tutor_low_confidence.md",
    "backend/app/retrieval/citations.py",
    "backend/app/retrieval/hybrid.py",
    "backend/app/retrieval/bm25.py",
    "backend/app/retrieval/rrf.py",
    "scripts/eval_retrieval.py",
    "scripts/eval_answers.py",
    "scripts/eval_adversarial.py",
    "scripts/eval_common.py",
]
# Cấu hình đánh giá đóng băng (B2/B3 ép đúng các giá trị này, không phụ thuộc .env).
EVAL_OVERRIDES = {
    "llm_provider": "gemini", "llm_max_retries": 0, "llm_fallback_model_ids": "",
    "rag_query_rewrite": False, "rag_min_confidence": None, "rag_filter_level": False, "rag_index_keywords_vi": False,
    "learner_context_in_tutor": False, "chat_history_turns": 0,
}
# Cờ sản phẩm sau đăng ký: KHÔNG nằm trong manifest; eval_settings() luôn ép về giá trị dưới đây.
POST_REGISTRATION_OFF = {
    "tutor_prompt_version": "v1",
    "personalized_context": False,
    "teacher_enabled": False,
    "teacher_free_topic": False,
    "weakness_report_enabled": False,
    "weekly_letter_enabled": False,
    "adaptive_placement": False,
    "tutor_pilot_jev": "off",  # Tuần 16: pilot Gia sư không bao giờ chạy trong đường đánh giá
}
SNAPSHOT_KEYS = ["llm_model_id", "llm_max_output_tokens", "llm_timeout_seconds", "rag_top_k", "rag_rrf_k", "rag_candidates",
                 "embedding_model", "embedding_model_revision", *EVAL_OVERRIDES]


def sha256_file(path: Path) -> str:
    # Chuẩn hóa xuống dòng (CRLF/LF do Git trên Windows) để hash ổn định giữa các lần checkout.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def eval_settings():
    from app.core.config import get_settings

    # Luôn ép tutor_prompt_version="v1" (prompt gốc đóng băng) dù .env bật product_v2;
    # không thêm vào EVAL_OVERRIDES/SNAPSHOT_KEYS để giữ nguyên manifest_sha256 đã đóng băng.
    # Tuần 13: ép tắt luôn các cờ sản phẩm sau đăng ký (thẻ ngữ cảnh, giáo viên ảo) — cùng cách, không đổi manifest.
    return get_settings().model_copy(update={**EVAL_OVERRIDES, **POST_REGISTRATION_OFF})


def config_snapshot() -> dict:
    s = eval_settings()
    return {k: getattr(s, k) for k in SNAPSHOT_KEYS}


def index_fingerprint() -> dict:
    from app.retrieval.dense import META_COLLECTION, collection_name, point_id
    from app.retrieval.service import collection_prefix, qdrant_client

    s = eval_settings()
    client = qdrant_client(s.qdrant_url, s.qdrant_timeout_seconds)
    collection = collection_name("en", collection_prefix(s.rag_index_keywords_vi))
    found = client.retrieve(META_COLLECTION, ids=[point_id(collection)], with_payload=True)
    if not found:
        raise SystemExit(f"Chưa có index_meta cho {collection} — chạy scripts/index_corpus.py trước.")
    meta = dict(found[0].payload)
    hashes = meta.get("chunk_hashes", {})
    digest = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    return {"collection": collection, "model": meta.get("model"), "revision": meta.get("revision"), "dim": meta.get("dim"),
            "n_chunks": len(hashes), "chunk_hashes_sha256": digest, "points_count": client.count(collection).count}


def build() -> dict:
    files = {f: sha256_file(ROOT / f) for f in FILES if (ROOT / f).exists()}
    missing = [f for f in FILES if not (ROOT / f).exists()]
    body = {"files": files, "missing": missing, "config": config_snapshot(), "index": index_fingerprint()}
    body["manifest_sha256"] = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return body


def check() -> list[str]:
    """Danh sách khác biệt so với manifest đã đóng băng (rỗng = khớp)."""
    if not MANIFEST.exists():
        return ["chưa có experiments/eval_freeze_manifest.json"]
    frozen = json.loads(MANIFEST.read_text(encoding="utf-8"))
    now = build()
    diffs = [f"file {f}" for f in sorted(set(frozen["files"]) | set(now["files"])) if frozen["files"].get(f) != now["files"].get(f)]
    diffs += [f"config {k}" for k in frozen["config"] if frozen["config"][k] != now["config"].get(k)]
    diffs += [f"index {k}" for k in ("model", "revision", "n_chunks", "chunk_hashes_sha256") if frozen["index"].get(k) != now["index"].get(k)]
    return diffs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        if MANIFEST.exists():
            print("TỪ CHỐI: manifest đã tồn tại (đã đóng băng). Không ghi đè.", file=sys.stderr)
            return 2
        body = build()
        if body["missing"]:
            print(f"TỪ CHỐI: thiếu file {body['missing']}", file=sys.stderr)
            return 2
        MANIFEST.write_text(json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Đã đóng băng: manifest_sha256={body['manifest_sha256']}")
        return 0
    diffs = check()
    print("KHỚP manifest" if not diffs else "LỆCH: " + ", ".join(diffs))
    return 0 if not diffs else 1


if __name__ == "__main__":
    raise SystemExit(main())
