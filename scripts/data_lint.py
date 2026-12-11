"""Tuần 13 – Lượt 6 (D1): lint tự động cho placement, truy vấn RAG, bộ chấm, Tatoeba. CHỈ ĐỌC nguồn.

  python scripts/data_lint.py                      # in bảng tóm tắt, ghi docs/tuan-13/data_lint_report.json
  python scripts/data_lint.py --no-write           # chỉ in

Sau đăng ký – sản phẩm, không thuộc thí nghiệm. 0 LLM. Lint KHÔNG sửa nguồn: lỗi ở file đóng băng chỉ được báo.
Mức: `error` = chắc chắn vi phạm; `review` = máy không kết luận được, cần người xem.
"""
from __future__ import annotations

import argparse
import hashlib
from collections import Counter, defaultdict
from pathlib import Path

import review_common as rc

DEFAULT_OUT = rc.ROOT / "docs" / "tuan-13" / "data_lint_report.json"
SOURCES = {"placement": rc.PLACEMENT, "queries_v1": rc.QUERIES_V1, "queries_v2": rc.QUERIES_V2, "split_v1": rc.SPLIT_V1,
           "split_v2": rc.SPLIT_V2, "grading": rc.GRADING, "tatoeba": rc.TATOEBA, "corpus": rc.CORPUS}
PLACEMENT_CATEGORIES = {"grammar", "vocabulary"}
# 30 câu, 4 vị trí: kỳ vọng 7,5 mỗi vị trí; ngoài khoảng 10%–40% coi là lệch bất thường.
POSITION_SHARE = (0.10, 0.40)


class Report:
    def __init__(self, name: str, n: int):
        self.name, self.n, self.stats = name, n, {}
        self.findings: dict[str, dict] = {}

    def add(self, rule: str, item_id: str, detail: str = "", *, level: str = "error") -> None:
        f = self.findings.setdefault(rule, {"level": level, "count": 0, "items": []})
        f["count"] += 1
        f["items"].append({"id": item_id, "detail": detail})

    def count(self, level: str) -> int:
        return sum(f["count"] for f in self.findings.values() if f["level"] == level)

    def to_dict(self) -> dict:
        return {"n": self.n, "errors": self.count("error"), "need_review": self.count("review"), "stats": self.stats,
                "findings": dict(sorted(self.findings.items()))}


def _duplicates(pairs) -> dict[str, list[str]]:
    groups: dict[str, list[str]] = defaultdict(list)
    for item_id, text in pairs:
        groups[rc.squash(text)].append(item_id)
    return {k: v for k, v in groups.items() if len(v) > 1}


def lint_placement(items: list[dict]) -> Report:
    rep = Report("placement_v1", len(items))
    positions: Counter = Counter()
    for q in items:
        qid, options = q["question_id"], q.get("options") or []
        keys = [str(o).strip().casefold() for o in options]
        answer = str(q.get("correct_answer", "")).strip().casefold()
        if keys.count(answer) != 1:
            rep.add("answer_not_exactly_one_option", qid, f"{keys.count(answer)} lựa chọn trùng đáp án {q.get('correct_answer')!r}")
        else:
            positions["ABCDEFGH"[keys.index(answer)]] += 1
        if len(set(keys)) != len(keys):
            rep.add("duplicate_options", qid, str(options))
        if len(options) != 4:
            rep.add("not_four_options", qid, str(len(options)))
        if q.get("level_code") not in rc.LEVELS or f"-{str(q.get('level_code')).lower()}-" not in qid:
            rep.add("invalid_level", qid, str(q.get("level_code")))
        if q.get("category") not in PLACEMENT_CATEGORIES or not str(q.get("topic", "")).strip():
            rep.add("invalid_topic", qid, f"{q.get('category')} / {q.get('topic')!r}")
        if not str(q.get("explanation", "")).strip():
            rep.add("empty_explanation", qid)
    for ids in _duplicates((q["question_id"], q["question_text"]) for q in items).values():
        rep.add("duplicate_question", ids[0], ", ".join(ids))
    total = sum(positions.values())
    for pos in "ABCD":
        share = positions[pos] / total if total else 0
        if total and not POSITION_SHARE[0] <= share <= POSITION_SHARE[1]:
            rep.add("answer_position_skewed", pos, f"{positions[pos]}/{total}")
    rep.stats = {"answer_positions": {p: positions[p] for p in "ABCD"},
                 "by_level": dict(sorted(Counter(q.get("level_code") for q in items).items()))}
    return rep


def expected_split_v2(queries: list[dict], split_v1: dict, seed: str, fraction: float) -> dict[str, str]:
    """Tính lại split theo quy tắc ghi trong split_manifest_v2 (để kiểm, không ghi)."""
    v1 = {**{q: "dev" for q in split_v1["dev_query_ids"]}, **{q: "test" for q in split_v1["test_query_ids"]}}
    groups: dict[str, list[str]] = defaultdict(list)
    for q in queries:
        if q["query_id"] not in v1:
            groups[q.get("document_id") or "none"].append(q["query_id"])
    out = dict(v1)
    for ids in groups.values():
        ordered = sorted(ids, key=lambda i: hashlib.sha256(f"{seed}:{i}".encode()).hexdigest())
        k = round(fraction * len(ordered))
        out.update({i: ("test" if n < k else "dev") for n, i in enumerate(ordered)})
    return out


def lint_queries(name: str, queries: list[dict], lessons: list[dict], expected_split: dict[str, str]) -> Report:
    rep = Report(name, len(queries))
    docs = {x["document_id"]: x for x in lessons}
    titles = {rc.squash(x["title"]): x["document_id"] for x in lessons}
    per_doc: Counter = Counter()
    for q in queries:
        qid, doc = q["query_id"], q.get("document_id")
        if q.get("expected", "document") == "none":
            if doc:
                rep.add("none_query_has_document", qid, doc)
        elif doc not in docs:
            rep.add("unknown_document", qid, str(doc))
        else:
            per_doc[doc] += 1
        if expected_split.get(qid) != q.get("split"):
            rep.add("split_mismatch", qid, f"file={q.get('split')} manifest={expected_split.get(qid)}")
        if rc.squash(q["query"]) in titles:
            rep.add("query_equals_title", qid, titles[rc.squash(q["query"])])
    for missing in sorted(set(expected_split) - {q["query_id"] for q in queries}):
        rep.add("split_id_missing", missing)
    for ids in _duplicates((q["query_id"], q["query"]) for q in queries).values():
        rep.add("duplicate_query", ids[0], ", ".join(ids))
    for doc in docs:
        if name.endswith("v2") and not per_doc[doc]:
            rep.add("lesson_without_query", doc, level="review")
    rep.stats = {
        "by_document": {d: per_doc[d] for d in docs},
        "by_level": dict(sorted(Counter(docs[q["document_id"]]["level"] for q in queries if q.get("document_id") in docs).items())),
        "by_query_type": dict(sorted(Counter(q["query_type"] for q in queries).items())),
        "by_split": dict(sorted(Counter(q["split"] for q in queries).items())),
        "none_queries": sum(1 for q in queries if q.get("expected") == "none"),
    }
    return rep


def lint_grading(items: list[dict], config) -> Report:
    from app.exercises.grading import grade_rule
    from app.exercises.normalize import normalize_answer

    rep = Report("grading_v1", len(items))
    norm = config.exercises.normalization
    checked = 0
    for it in items:
        iid, key, learner = it["item_id"], it["answer_key"], it["learner_answer"]
        out = grade_rule(it["exercise_type"], it["prompt"], key, {"text": learner}, config)
        actual = "needs_llm" if out.needs_llm else ("correct" if out.is_correct else "incorrect")
        if actual != it["rule_expected"]:
            rep.add("rule_expected_mismatch", iid, f"ghi {it['rule_expected']}, bộ chấm cho {actual}")
        if it["expected_is_correct"] != (it["expected_verdict"] == "correct"):
            rep.add("verdict_flag_inconsistent", iid, f"{it['expected_verdict']} / {it['expected_is_correct']}")
        accepted = {normalize_answer(a, norm) for a in [*key.get("accepted", []), *([key["reference"]] if key.get("reference") else [])]}
        given = normalize_answer(learner, norm)
        if it["case"] in ("correct", "correct_case_punct") and given not in accepted:
            rep.add("correct_case_not_accepted", iid, learner)
        if given in accepted and it["expected_verdict"] != "correct":
            rep.add("accepted_answer_marked_wrong", iid, learner)
        if it["case"] == "unchanged" and given != normalize_answer(it["prompt"].get("sentence", ""), norm):
            rep.add("unchanged_case_differs", iid, learner)
        if actual == "needs_llm" and given not in accepted:
            rep.add("needs_human", iid, f"{it['case']} → {it['expected_verdict']}: {learner}", level="review")
        else:
            checked += 1
            if actual != "needs_llm" and (actual == "correct") != (it["expected_verdict"] == "correct"):
                rep.add("verdict_contradicts_rule", iid, f"{it['expected_verdict']} / {actual}")
    seen: dict[tuple, list[str]] = defaultdict(list)  # so NGUYÊN VĂN: ca correct_case_punct cố ý chỉ khác hoa/thường, dấu câu
    for it in items:
        seen[(str(it["prompt"]), it["learner_answer"])].append(it["item_id"])
    for ids in (v for v in seen.values() if len(v) > 1):
        rep.add("duplicate_item", ids[0], ", ".join(ids))
    rep.stats = {"checked_automatically": checked}
    return rep


def lint_tatoeba(items: list[dict]) -> Report:
    rep = Report("tatoeba_en_vi", len(items))
    for ids in _duplicates((t["id"], t["en"]) for t in items).values():
        rep.add("duplicate_en", ids[0], ", ".join(ids))
    for ids in _duplicates((t["id"], t["vi"]) for t in items).values():
        rep.add("duplicate_vi", ids[0], ", ".join(ids), level="review")
    for ids, n in Counter(t["id"] for t in items).items():
        if n > 1:
            rep.add("duplicate_id", ids, str(n))
    for t in items:
        if not rc.has_vi_diacritics(t["vi"]):
            rep.add("vi_without_diacritics", t["id"], t["vi"])
        if rc.has_digit(t["en"]) or rc.has_digit(t["vi"]):
            rep.add("has_digit", t["id"], f"{t['en']} | {t['vi']}", level="review")
        names = rc.proper_names(t["en"])
        if names:
            rep.add("proper_name", t["id"], f"{', '.join(names)}: {t['en']}", level="review")
        blocked = rc.kids_blocked(t["en"], t["vi"])
        if blocked:
            rep.add("not_for_kids", t["id"], f"{', '.join(blocked)}: {t['en']}", level="review")
    rep.stats = {"by_level": dict(sorted(Counter(t["level"] for t in items).items())),
                 "not_for_kids_words": dict(Counter(w for t in items for w in rc.kids_blocked(t["en"], t["vi"])).most_common()),
                 "not_for_kids_list_status": "CHƯA DUYỆT"}
    return rep


def run(sources: dict[str, Path] = SOURCES) -> dict:
    from app.core.languages import get_language_config

    data = {k: rc.read_json(p) for k, p in sources.items()}
    lessons, v2 = data["corpus"], data["queries_v2"]["queries"]
    s1 = data["split_v1"]
    split1 = {**{q: "dev" for q in s1["dev_query_ids"]}, **{q: "test" for q in s1["test_query_ids"]}}
    split2 = expected_split_v2(v2, s1, data["split_v2"]["seed"], data["split_v2"]["test_fraction"])
    reports = [lint_placement(data["placement"]), lint_queries("rag_queries_v1", data["queries_v1"], lessons, split1),
               lint_queries("rag_queries_v2", v2, lessons, split2),
               lint_grading(data["grading"]["items"], get_language_config("en")), lint_tatoeba(data["tatoeba"]["items"])]
    return {"label": rc.LABEL, "note": "Chỉ đọc; lint không sửa nguồn. error = vi phạm chắc chắn; review = cần người xem.",
            "sources": {k: rc.sha256_text(p) for k, p in sources.items()}, "reports": {r.name: r.to_dict() for r in reports}}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--no-write", action="store_true")
    args = parser.parse_args(argv)
    result = run(SOURCES)
    print(f"{'Bộ':18}{'n':>6}{'lỗi':>6}{'cần xem':>9}")
    for name, r in result["reports"].items():
        print(f"{name:18}{r['n']:>6}{r['errors']:>6}{r['need_review']:>9}")
        for rule, f in r["findings"].items():
            print(f"    {f['level']:7}{rule:32}{f['count']:>5}")
        for k, v in r["stats"].items():
            if k != "by_document":
                print(f"    {k}: {v}")
    if not args.no_write:
        rc.write_json(args.out, result)
        print(f"Đã ghi {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
