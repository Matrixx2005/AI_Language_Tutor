"""Tuần 13 – Lượt 8 (A): phân tích lỗi THEO KHÂU của pipeline hỏi đáp — CHỈ ĐỌC kết quả đã lưu.

  python scripts/analysis_stage_errors.py          # ghi data/analysis/stage_errors_v1.json + .csv

Sau đăng ký – sản phẩm, không thuộc thí nghiệm. KHÔNG chạy lại truy hồi, KHÔNG gọi LLM, KHÔNG ghi vào experiments/ hay
data/evaluation/. Chỉ đọc: kết quả truy hồi test/dev, câu trả lời test đã lưu, log viết lại truy vấn (dev), bộ truy vấn v2, corpus.

4 khâu: (1) hiểu câu hỏi, (2) truy hồi, (3) sinh câu trả lời, (4) kiểm tra. Khâu nào không có log thì ghi CHƯA KIỂM CHỨNG.
Phân nhóm hình thức truy vấn là QUY TẮC THÔ (regex), không dùng LLM.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
import sys
from collections import Counter
from pathlib import Path

import review_common as rc

ROOT = rc.ROOT
TEST_RUN = ROOT / "experiments" / "retrieval_test_20261201T003355Z.json"
DEV_RUN = ROOT / "experiments" / "retrieval_dev_20261128T144004Z.json"
ANSWERS_TEST = ROOT / "experiments" / "answers_test_20261201T004849Z.json"
REWRITE_DEV = ROOT / "experiments" / "b1_dev_20261128T154030Z.json"
QUERIES = rc.QUERIES_V2
OUT_DIR = ROOT / "data" / "analysis"
OUT_JSON, OUT_CSV = OUT_DIR / "stage_errors_v1.json", OUT_DIR / "stage_errors_v1.csv"
METHODS = ("dense", "bm25", "hybrid")
KS = (1, 3, 5)
MAIN_K = 3  # chỉ số đăng ký trước là Recall@3; RAG_TOP_K của gia sư cũng = 3
NOT_VERIFIED = "CHƯA KIỂM CHỨNG – không có dữ liệu"

# ---------- hàm thuần ----------

_LEVEL = re.compile(r"^gram-[a-z]+-(a1|a2|b1|b2|c1|c2)-")
_VI_DIACRITIC = re.compile(r"[ăâđêôơưáàảãạấầẩẫậắằẳẵặéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ]", re.IGNORECASE)
_ASCII_RUN = re.compile(r"(?:\b[A-Za-z][A-Za-z']*\b[ ,]+){2,}\b[A-Za-z][A-Za-z']*\b")
_QUOTED = re.compile(r"(?:^|[\s(:])[\"'“‘]([^\"'“”‘’]+?)[\"'”’](?=[\s?.!,:)]|$)")
_TITLE_STOP = {"the", "and", "for", "with", "from", "into", "its", "verb", "verbs", "use", "using", "how"}


def level_of(document_id: str | None) -> str | None:
    m = _LEVEL.match(document_id or "")
    return m.group(1).upper() if m else None


def hits(rank: int | None, ks: tuple[int, ...] = KS) -> dict[int, bool]:
    """rank là hạng (từ 1) của bài đúng; None = không có trong top-10 đã lưu."""
    return {k: rank is not None and rank <= k for k in ks}


def miss_type(rank: int | None, gold: str | None, top: list[str], valid: list[str] | None = None, k: int = MAIN_K) -> str | None:
    """Loại lỗi truy hồi ở ngưỡng k. None = trúng (hoặc truy vấn không có đáp án)."""
    if gold is None or (rank is not None and rank <= k):
        return None
    if valid and len(valid) > 1:
        return "truy vấn mơ hồ: nhiều bài hợp lệ"
    return f"đáp án ở hạng {rank} (> {k})" if rank is not None else "đáp án không có trong top-10"


def top1_relation(gold: str | None, top: list[str]) -> str | None:
    """Bài đứng đầu khi trượt top-1: cùng cấp hay khác cấp với bài đúng."""
    if gold is None or (top and top[0] == gold):
        return None
    if not top:
        return "không trả về bài nào"
    return "bài sai cùng cấp độ" if level_of(top[0]) == level_of(gold) else "bài sai khác cấp độ"


def _words(text: str) -> list[str]:
    return re.findall(r"[\w']+", (text or "").casefold())


def title_overlap(query: str, title: str) -> bool:
    keys = {w for w in _words(title) if len(w) >= 3 and w not in _TITLE_STOP}
    return bool(keys & set(_words(query)))


def has_english_example(query: str, language: str) -> bool:
    """Có câu ví dụ tiếng Anh: đoạn trong ngoặc ≥2 từ Latin, hoặc (truy vấn tiếng Việt) ≥3 từ Latin liền nhau."""
    for m in _QUOTED.finditer(query or ""):
        if len(re.findall(r"[A-Za-z']+", m.group(1))) >= 2 and not _VI_DIACRITIC.search(m.group(1)):
            return True
    if language == "vi":
        return any(not _VI_DIACRITIC.search(m.group(0)) for m in _ASCII_RUN.finditer(query or ""))
    return False


def no_diacritics(query: str, language: str) -> bool:
    return language == "vi" and not _VI_DIACRITIC.search(query or "")


def length_bucket(query: str) -> str:
    n = len(_words(query))
    return "ngắn (≤7 từ)" if n <= 7 else ("vừa (8–15 từ)" if n <= 15 else "dài (>15 từ)")


def form_groups(query: str, language: str, title: str | None) -> dict:
    return {"trung_tieu_de": bool(title) and title_overlap(query, title), "vi_du_tieng_anh": has_english_example(query, language),
            "khong_dau": no_diacritics(query, language), "do_dai": length_bucket(query)}


def group_labels(row: dict) -> list[str]:
    """Các nhóm (chồng lấn) mà một dòng thuộc về; dùng cho bảng phương pháp × nhóm."""
    return ["tất cả", f"ngôn ngữ: {row['language']}", f"kiểu: {row['query_type']}",
            "trùng từ tiêu đề: có" if row["trung_tieu_de"] else "trùng từ tiêu đề: không",
            "có ví dụ tiếng Anh: có" if row["vi_du_tieng_anh"] else "có ví dụ tiếng Anh: không",
            *(["tiếng Việt không dấu"] if row["khong_dau"] else []), f"độ dài: {row['do_dai']}"]


def retrieval_rows(run: dict, queries: dict[str, dict], titles: dict[str, str], split: str) -> list[dict]:
    """Một dòng cho mỗi (phương pháp, truy vấn) — chỉ cấu hình không thêm từ khóa (index_keywords_vi=False), như bản đóng băng."""
    rows = []
    for res in run["results"]:
        if res.get("index_keywords_vi") or res["method"] not in METHODS:
            continue
        for p in res["per_query"]:
            q = queries[p["query_id"]]
            gold, rank, top = p.get("gold"), p.get("gold_rank"), list(p.get("top3") or [])
            valid = q.get("document_ids") or ([q["document_id"]] if q.get("document_id") else [])
            row = {"split": split, "method": res["method"], "query_id": p["query_id"], "language": q["language"],
                   "query_type": q["query_type"], "expected": q.get("expected", "document"), "gold": gold, "gold_level": level_of(gold),
                   "rank": rank, **{f"hit@{k}": v for k, v in hits(rank).items()},
                   "miss_type": miss_type(rank, gold, top, valid), "top1_relation": top1_relation(gold, top), "top3": top,
                   **form_groups(q["query"], q["language"], titles.get(gold or "")), "query": q["query"]}
            if gold is None:
                row.update({f"hit@{k}": None for k in KS})
            rows.append(row)
    return rows


def by_group(rows: list[dict]) -> dict:
    """Bảng phương pháp × nhóm hình thức (chỉ truy vấn có đáp án)."""
    out: dict = {}
    for r in rows:
        if r["gold"] is None:
            continue
        for g in group_labels(r):
            cell = out.setdefault(r["split"], {}).setdefault(g, {}).setdefault(r["method"], {"n": 0, "hit@1": 0, "hit@3": 0, "miss@3": 0})
            cell["n"] += 1
            cell["hit@1"] += r["hit@1"]
            cell["hit@3"] += r["hit@3"]
            cell["miss@3"] += not r["hit@3"]
    return out


def disagreements(rows: list[dict], a: str = "dense", b: str = "hybrid", k: int = MAIN_K) -> dict:
    """Truy vấn mà a trúng top-k còn b trượt (và ngược lại), kèm top-3 cả hai và hạng của BM25 để đọc tay."""
    idx = {(r["split"], r["method"], r["query_id"]): r for r in rows}
    out: dict = {}
    for (split, method, qid), ra in idx.items():
        if method != a or ra["gold"] is None:
            continue
        rb, bm = idx.get((split, b, qid)), idx.get((split, "bm25", qid))
        if rb is None or ra[f"hit@{k}"] == rb[f"hit@{k}"]:
            continue
        key = f"{a}_trung_{b}_truot" if ra[f"hit@{k}"] else f"{b}_trung_{a}_truot"
        out.setdefault(split, {}).setdefault(key, []).append(
            {"query_id": qid, "query": ra["query"], "gold": ra["gold"], f"rank_{a}": ra["rank"], f"rank_{b}": rb["rank"],
             "rank_bm25": bm["rank"] if bm else None, f"top3_{a}": ra["top3"], f"top3_{b}": rb["top3"],
             "top3_bm25": bm["top3"] if bm else None})
    return out


def answer_stage(rec: dict, metrics: dict, k: int = MAIN_K) -> str:
    """Khâu đầu tiên trượt của một câu trả lời RAG đã lưu (test). Nội dung đúng/sai của câu trả lời KHÔNG được chấm ở đây."""
    if not metrics["ok"]:
        return "lỗi hệ thống (không có câu trả lời)"
    if rec.get("expected") == "none":
        return "đạt (từ chối đúng)" if metrics["refusal"] else "khâu 3: không từ chối khi bài học không có"
    if not metrics["gold_retrieved"]:
        return f"khâu 2: bài đúng không nằm trong {k} nguồn đưa cho LLM"
    if metrics["refusal"]:
        return "khâu 3: từ chối dù đã có bài đúng"
    if not metrics["gold_cited"]:
        return "khâu 3: có bài đúng nhưng không trích dẫn bài đó"
    if metrics["had_invalid_citation"]:
        return "khâu 4: có trích dẫn không hợp lệ bị loại"
    return "đạt (trích đúng bài)"


def rewrite_effect(b1: dict, method: str = "hybrid", k: int = MAIN_K) -> dict:
    """DEV: so hạng khi KHÔNG viết lại với khi viết lại truy vấn (log đã lưu). Truy vấn không có đáp án bị bỏ qua."""
    def ranks(rewrite: str) -> dict[str, int | None]:
        res = next(r for r in b1["results"] if r["method"] == method and r["rewrite"] == rewrite)
        return {p["query_id"]: p["gold_rank"] for p in res["per_query"] if p.get("gold")}
    base = ranks("none")
    out = {}
    for rewrite in sorted({r["rewrite"] for r in b1["results"] if r["method"] == method} - {"none"}):
        new = ranks(rewrite)
        fixed = sorted(q for q in base if not hits(base[q])[k] and hits(new.get(q))[k])
        broken = sorted(q for q in base if hits(base[q])[k] and not hits(new.get(q))[k])
        out[rewrite] = {"n": len(base), "truot_khi_khong_viet_lai": sum(not hits(r)[k] for r in base.values()),
                        "duoc_sua_khi_viet_lai": fixed, "bi_hong_khi_viet_lai": broken}
    return out


# ---------- đọc / ghi ----------


def _sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


CSV_FIELDS = ["split", "method", "query_id", "language", "query_type", "expected", "gold", "gold_level", "rank", "hit@1", "hit@3",
              "hit@5", "miss_type", "top1_relation", "top3", "trung_tieu_de", "vi_du_tieng_anh", "khong_dau", "do_dai", "query"]


def to_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CSV_FIELDS, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({**{k: r[k] for k in CSV_FIELDS}, "top3": " | ".join(r["top3"])})
    return buf.getvalue()


def build() -> dict:
    sys.path.insert(0, str(ROOT / "scripts"))
    import eval_answers  # chỉ dùng hàm thuần item_metrics — cùng định nghĩa với bộ đánh giá đã đóng băng

    queries = {q["query_id"]: q for q in rc.read_json(QUERIES)["queries"]}
    titles = {x["document_id"]: x["title"] for x in rc.load_corpus()}
    rows = retrieval_rows(rc.read_json(TEST_RUN), queries, titles, "test") + retrieval_rows(rc.read_json(DEV_RUN), queries, titles, "dev")
    answers = rc.read_json(ANSWERS_TEST)
    stage_rows = []
    for rec in answers["records"]:
        if rec["mode"] == "llm_only":
            continue
        m = eval_answers.item_metrics(rec)
        stage_rows.append({"query_id": rec["query_id"], "mode": rec["mode"], "expected": rec["expected"], "gold": rec.get("gold"),
                           "stage": answer_stage(rec, m), "sources": [s["document_id"] for s in rec.get("sources") or []],
                           "cited": [s["document_id"] for s in rec.get("sources") or [] if s.get("cited")]})
    stage_table: dict = {}
    for s in stage_rows:
        stage_table.setdefault(s["mode"], Counter())[s["stage"]] += 1
    return {
        "name": "stage_errors_v1", "label": rc.LABEL,
        "note": "Chỉ đọc kết quả đã lưu; không chạy lại truy hồi hay LLM. Phân nhóm hình thức là quy tắc thô. Bộ truy vấn v2 do AI soạn, "
                "CHƯA DUYỆT bởi người: kết luận chưa tổng quát hóa.",
        "inputs_sha256": {str(p.relative_to(ROOT)).replace("\\", "/"): _sha(p) for p in (TEST_RUN, DEV_RUN, ANSWERS_TEST, REWRITE_DEV, QUERIES, rc.CORPUS)},
        "config": {"methods": list(METHODS), "main_k": MAIN_K, "index_keywords_vi": False, "rag_query_rewrite_in_frozen_config": False},
        "stages": {
            "1_hieu_cau_hoi": {"test": "CHƯA KIỂM CHỨNG – cấu hình đóng băng không có khâu viết lại truy vấn (rag_query_rewrite=False)",
                               "dev_rewrite_ablation": rewrite_effect(rc.read_json(REWRITE_DEV))},
            "2_truy_hoi": {"test": "có theo từng truy vấn (hạng ≤10 + top-3)", "dev": "có theo từng truy vấn (hạng ≤10 + top-3)"},
            "3_sinh_cau_tra_loi": {"test": {m: dict(c) for m, c in stage_table.items()}, "dev": NOT_VERIFIED,
                                   "noi_dung_dung_sai": "CHƯA KIỂM CHỨNG – chưa có chấm của người cho nội dung câu trả lời"},
            "4_kiem_tra": {"test": "chỉ có trích dẫn hợp lệ/bị loại (đã gộp vào bảng khâu 3)", "dev": NOT_VERIFIED},
        },
        "by_group": by_group(rows),
        "dense_vs_hybrid": disagreements(rows),
        "answer_stages": stage_rows,
        "rows": rows,
    }


def main() -> int:
    result = build()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rc.write_json(rc.ensure_writable(OUT_JSON), result)
    rc.ensure_writable(OUT_CSV).write_bytes(to_csv(result["rows"]).encode("utf-8-sig"))
    for split in ("test", "dev"):
        print(f"[{split}]")
        for g, cells in result["by_group"].get(split, {}).items():
            print(f"  {g:34}" + "  ".join(f"{m} {c['hit@3']}/{c['n']}" for m, c in cells.items()))
        for key, items in result["dense_vs_hybrid"].get(split, {}).items():
            print(f"  {key}: {[i['query_id'] for i in items]}")
    print("Khâu 3–4 (test):", result["stages"]["3_sinh_cau_tra_loi"]["test"])
    print(f"Đã ghi {OUT_JSON} và {OUT_CSV}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
