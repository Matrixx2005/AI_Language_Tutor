"""Tuần 13 – Lượt 6 (D5): nhập kết quả duyệt từ các phiếu .xlsx → data/review/review_results_v1.json. KHÔNG sửa nguồn nào.

  python scripts/import_review.py docs/tuan-13/review/BO_VANG_BAI_TAP.xlsx [file khác ...]
  python scripts/import_review.py --adjudicate data/review/adjudications_v1.json   # chốt bài hai người bất đồng
  python scripts/import_review.py --summary          # chỉ in bảng tóm tắt từ kết quả đã nhập

Sau đăng ký – sản phẩm, không thuộc thí nghiệm. 0 LLM, 0 DB. Phiếu có BẤT KỲ lỗi nào (ở bất kỳ file nào) → in hết lỗi,
dừng, KHÔNG nhập phần nào. Nhập lại đúng file cũ (cùng sha256) không tạo bản ghi trùng.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import export_review_packs as packs
import review_common as rc
from band_stats import wilson_ci_95
from build_gold_exercises import error_type_for, make_reorder, variants
from review_xlsx import DATA_SHEET, INFO_SHEET, Column, Pack, read_sheets

DEFAULT_OUT = rc.REVIEW_DIR / "review_results_v1.json"
GOLD1, GOLD2, OWN = "BO_VANG_BAI_TAP.xlsx", "NGUOI_DUYET_2.xlsx", "TRUY_VAN_DOC_LAP.xlsx"
CORPUS_PACK, PLACEMENT_PACK, QUERY_PACK = "CORPUS_15_BAI_CHUA_DUYET.xlsx", "PLACEMENT_30_CAU.xlsx", "TRUY_VAN_MAU_30.xlsx"
MAX_ERRORS_SHOWN = 40


class ReviewError(ValueError):
    def __init__(self, errors: list[str]):
        super().__init__(f"{len(errors)} lỗi")
        self.errors = errors


# ---------- kiểm phiếu ----------


def _text(value: object) -> str:
    return " ".join(str(value or "").replace("_x000D_", " ").split())


def parse_date(value: str) -> str | None:
    """2026-12-20, 20/12/2026 hoặc số ngày của Excel → ISO; không đọc được → None."""
    v = _text(value)
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(v.split(" ")[0], fmt).date().isoformat()
        except ValueError:
            pass
    if re.fullmatch(r"\d{5}(?:\.\d+)?", v):
        return (date(1899, 12, 30) + timedelta(days=int(float(v)))).isoformat()
    return None


def _choice_error(col: Column, value: str, options: list[str]) -> str | None:
    if col.choices_ref:
        ids = {o.split(" | ")[0] for o in options}
        return None if value.split(" | ")[0] in ids else f"{col.name}: giá trị ngoài danh sách {value!r}"
    if not col.choices or value in col.choices:
        return None
    if col.note_allowed and value.split(":")[0].strip() in col.choices:
        return None
    return f"{col.name}: giá trị ngoài danh sách {value!r} (chọn: {' / '.join(col.choices)})"


def _row_errors(pack: Pack, row: dict[str, str]) -> list[str]:
    errors = []
    if not any(row[c.name] for c in pack.fill_columns()):
        return ["chưa điền dòng này"]
    for col in pack.fill_columns():
        value = row[col.name]
        if not value:
            if col.required:
                errors.append(f"thiếu {col.name}")
            continue
        if problem := _choice_error(col, value, pack.lessons or []):
            errors.append(problem)
    if row.get("ngay_duyet") and parse_date(row["ngay_duyet"]) is None:
        errors.append(f"ngay_duyet không đọc được: {row['ngay_duyet']!r}")
    decision = row.get("quyet_dinh", "")
    if decision == "Sửa" and "ban_sua" in row and not row["ban_sua"]:
        errors.append("quyết định Sửa nhưng ban_sua trống")
    if pack.filename == CORPUS_PACK and decision in ("Sửa", "Bỏ") and not row["ghi_chu"]:
        errors.append(f"quyết định {decision} nhưng ghi_chu trống")
    if pack.filename in (GOLD1, GOLD2) and decision == "Giữ":
        answer = row["dap_an_dung_duy_nhat"].split(":")[0].strip()
        answer_ok = answer == "Có" or (answer == "Có đáp án khác" and row["id"].endswith("translate_vi_en"))
        if not answer_ok or row["phu_hop_tre_em"] != "Có" or row["tieng_viet_tu_nhien"] != "Có":
            errors.append("chọn Giữ nhưng còn cột chưa ổn (tiếng Việt / đáp án duy nhất / phù hợp trẻ em) → chọn Sửa hoặc Bỏ")
    return errors


def validate_file(path: Path, pack: Pack) -> list[dict[str, str]]:
    """Đọc + kiểm một phiếu. Trả các dòng đã chuẩn hóa; có lỗi → ReviewError (không trả một phần)."""
    sheets = read_sheets(path)
    raw = sheets.get(DATA_SHEET)
    if raw is None:
        raise ReviewError([f"{path.name}: không có sheet {DATA_SHEET}"])
    raw = [r for r in raw if any(_text(v) for v in r.values())]
    missing = [c.name for c in pack.columns if not raw or c.name not in raw[0]]
    if missing:
        raise ReviewError([f"{path.name}: thiếu cột {', '.join(missing)}"])
    errors: list[str] = []
    info = {r.get("Mục"): r.get("Giá trị") for r in sheets.get(INFO_SHEET, [])}
    for key, value in pack.info:
        if key.startswith("sha256 nguồn") and info.get(key) != value:
            errors.append(f"nguồn đã đổi sau khi xuất phiếu (hoặc sheet {INFO_SHEET} bị sửa): {key}")
    rows = [{c.name: _text(r.get(c.name)) for c in pack.columns} for r in raw]
    expected = {str(r["id"]): r for r in pack.rows}
    counts = Counter(r["id"] for r in rows)
    errors += [f"dòng bị xóa: {i}" for i in expected if i not in counts]
    errors += [f"id lạ: {i or '(trống)'}" for i in counts if i not in expected]
    errors += [f"id trùng: {i}" for i, n in counts.items() if n > 1]
    kept = []
    for r in rows:
        source = expected.get(r["id"])
        if source is None:
            continue
        if pack.filename == OWN and not any(r[c.name] for c in pack.fill_columns()):
            continue  # truy vấn độc lập: dòng chưa viết được để trống
        for c in pack.columns:
            if not c.fill and r[c.name] != _text(source.get(c.name)):
                errors.append(f"{r['id']}: cột nguồn bị sửa ({c.name})")
        errors += [f"{r['id']}: {e}" for e in _row_errors(pack, r)]
        kept.append(r)
    if not kept:
        errors.append("phiếu chưa điền dòng nào")
    if pack.filename == OWN:
        dup = Counter(rc.squash(r["truy_van"]) for r in kept)
        errors += [f"truy vấn trùng: {q}" for q, n in dup.items() if q and n > 1]
    if errors:
        raise ReviewError([f"{path.name}: {e}" for e in errors])
    return kept


def to_record(pack: Pack, row: dict[str, str]) -> dict:
    answers = {c.name: row[c.name] for c in pack.fill_columns() if row[c.name]}
    out = {"id": row["id"], "reviewer": row.get("nguoi_duyet") or row.get("nguoi_viet", ""), "date": parse_date(row.get("ngay_duyet", "")),
           "decision": row.get("quyet_dinh", ""), "edit": row.get("ban_sua", "") or row.get("ghi_chu", "")}
    return {**out, "answers": answers}


# ---------- kappa ----------


def agreement(pairs: list[tuple[str, str, str]]) -> dict:
    """pairs = (id, quyết định người 1, quyết định người 2). Kappa Cohen trên nhị phân Giữ / còn lại.
    pe = 1 (cả hai luôn cùng một nhãn) → kappa không xác định (None)."""
    n = len(pairs)
    if not n:
        return {"n": 0, "kappa": None, "raw_agreement": None, "matrix": {}, "disagreements": []}
    a = [d1 == "Giữ" for _, d1, _ in pairs]
    b = [d2 == "Giữ" for _, _, d2 in pairs]
    po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    kappa = None if pe >= 1 else round((po - pe) / (1 - pe), 4)
    return {"n": n, "kappa": kappa, "raw_agreement": round(po, 4),
            "matrix": dict(sorted(Counter(f"{d1}/{d2}" for _, d1, d2 in pairs).items())),
            "disagreements": [i for (i, _, _), x, y in zip(pairs, a, b) if x != y]}


# ---------- bài đạt vàng ----------


def apply_review(item: dict, record: dict) -> dict:
    """Áp cấp/bài/bản sửa của người duyệt lên bản nháp (bản sao). Không kiểm — gọi `draft_problems` sau đó."""
    from app.core.languages import get_language_config

    out = {**item, "prompt_payload": dict(item["prompt_payload"]), "answer_key": dict(item["answer_key"])}
    answers = record["answers"]
    level = answers.get("cap_do_dung", "Giữ")
    if level != "Giữ":
        out["level_code"] = level.removeprefix("Đổi sang ")
    doc = answers.get("bai_ngu_phap_dung", "Giữ").split(" | ")[0]
    if doc != "Giữ":
        out["document_id"] = doc
        out["error_type"] = error_type_for(doc, get_language_config("en"))
        if lesson := next((x for x in rc.load_corpus() if x["document_id"] == doc), None):
            out["topic"] = lesson["topic"]
            out["explanation"] = f"Câu mẫu: {item['source_en']} Bài ngữ pháp liên quan: {lesson['title']}."
    if record["decision"] == "Sửa":
        parts = [p.strip() for p in record["edit"].split("|") if p.strip()]
        if item["exercise_type"] == "cloze":
            out["answer_key"]["accepted"] = parts
        elif item["exercise_type"] == "translate_vi_en":
            out["answer_key"] |= {"reference": parts[0], "accepted": variants(parts)}
        else:
            made = make_reorder({"en": parts[0], "source_pair_id": item["source_pair_id"]}) if parts else None
            out["prompt_payload"] = made[0] if made else {"tokens": []}
            out["answer_key"]["accepted"] = parts
    return out


def draft_problems(item: dict, lesson_ids: set[str]) -> list[str]:
    from app.core.languages import get_language_config
    from app.exercises.validators import Draft, validate_draft

    return validate_draft(Draft(item["exercise_type"], item["level_code"], item["error_type"], item["document_id"], item["prompt_payload"],
                                item["answer_key"], item["explanation"]), get_language_config("en"), lesson_ids)


def source_problems(item: dict, record: dict) -> list[str]:
    """Câu Tatoeba là GỐC: bản sửa được thêm đáp án/thứ tự khác nhưng phải giữ đáp án gốc."""
    if record["decision"] != "Sửa":
        return []
    key = item["answer_key"]
    original = {rc.squash(x) for x in [*key.get("accepted", []), *([key["reference"]] if "reference" in key else [])]}
    edits = {rc.squash(p) for p in record["edit"].split("|")}
    return [] if original & edits else ["source_sentence_changed"]


def adjudicated_record(results: dict, key: str, r1: dict, r2: dict) -> dict | None:
    """Bài bất đồng đã chốt → nguyên phiếu của người được chọn. Phiếu đổi sau khi chốt (sha khác) → phán quyết hết hiệu lực."""
    adj = results.get("adjudications")
    if not adj or key not in adj["items"] or adj["xlsx_sha256"] != {n: results["packs"][n]["xlsx_sha256"] for n in (GOLD1, GOLD2)}:
        return None
    return {1: r1, 2: r2}[adj["items"][key]["follow"]]


def gold_status(results: dict, draft_items: list[dict], second_ids: set[str]) -> dict[str, dict]:
    """Trạng thái từng bài: gold | dropped | dispute | waiting_second | edit_rejected | unreviewed."""
    first = {r["id"]: r for r in results.get("packs", {}).get(GOLD1, {}).get("rows", [])}
    second = {r["id"]: r for r in results.get("packs", {}).get(GOLD2, {}).get("rows", [])}
    lesson_ids = {x["document_id"] for x in rc.load_corpus()}
    out: dict[str, dict] = {}
    for item in draft_items:
        key = item["exercise_key"]
        r1, r2 = first.get(key), second.get(key)
        if r1 is None:
            out[key] = {"status": "unreviewed"}
            continue
        if key in second_ids:
            if r2 is None:
                out[key] = {"status": "waiting_second"}
                continue
            same_edit = r1["decision"] != "Sửa" or r2["decision"] != "Sửa" or rc.squash(r1["edit"]) == rc.squash(r2["edit"])
            if (r1["decision"] == "Giữ") != (r2["decision"] == "Giữ") or not same_edit:
                r1 = adjudicated_record(results, key, r1, r2)
                if r1 is None:
                    out[key] = {"status": "dispute"}
                    continue
            elif "Bỏ" in (r1["decision"], r2["decision"]):
                out[key] = {"status": "dropped"}
                continue
        if r1["decision"] == "Bỏ":
            out[key] = {"status": "dropped"}
            continue
        final = apply_review(item, r1)
        problems = source_problems(item, r1) + draft_problems(final, lesson_ids)
        out[key] = {"status": "edit_rejected", "reasons": problems} if problems else {
            "status": "gold", "edited": r1["decision"] == "Sửa", "item": final, "reviewer": r1["reviewer"], "date": r1["date"]}
    return out


# ---------- tóm tắt ----------


def _rate(k: int, n: int) -> dict:
    return {"k": k, "n": n, "rate": round(k / n, 4) if n else None, "wilson95": list(wilson_ci_95(k, n))}


def summarize(results: dict, draft_items: list[dict], second_ids: set[str]) -> dict:
    by_pack = {name: p["rows"] for name, p in results["packs"].items()}
    out: dict = {"decisions": {n: dict(Counter(r["decision"] for r in rows)) for n, rows in by_pack.items() if n != OWN}}
    if GOLD1 in by_pack:
        status = gold_status(results, draft_items, second_ids)
        out["gold_status"] = dict(Counter(s["status"] for s in status.values()))
        gold = [s["item"] for s in status.values() if s["status"] == "gold"]
        out["gold_by_level"] = dict(sorted(Counter(g["level_code"] for g in gold).items()))
        out["gold_by_type"] = dict(sorted(Counter(g["exercise_type"] for g in gold).items()))
        if GOLD2 in by_pack:
            r1 = {r["id"]: r["decision"] for r in by_pack[GOLD1]}
            out["agreement"] = agreement([(r["id"], r1[r["id"]], r["decision"]) for r in by_pack[GOLD2] if r["id"] in r1])
    if CORPUS_PACK in by_pack:
        rows = by_pack[CORPUS_PACK]
        out["corpus_not_approved"] = _rate(sum(r["decision"] != "Duyệt" for r in rows), len(rows))
    if PLACEMENT_PACK in by_pack:
        rows = by_pack[PLACEMENT_PACK]
        out["placement_answer_wrong_or_not_unique"] = _rate(sum(r["answers"]["dap_an_dung_duy_nhat"] != "Có"
                                                                or r["answers"]["co_dap_an_khac_cung_dung"] != "Không" for r in rows), len(rows))
    if QUERY_PACK in by_pack:
        rows = by_pack[QUERY_PACK]
        out["query_label_wrong"] = _rate(sum(r["answers"]["bai_dap_an_dung"] == "Sai" for r in rows), len(rows))
        out["query_other_also_right"] = _rate(sum(r["answers"]["bai_dap_an_dung"].startswith("Có bài khác") for r in rows), len(rows))
    if OWN in by_pack:
        out["own_queries"] = len(by_pack[OWN])
    return out


# ---------- nhập ----------


def second_sample_ids(all_packs: dict[str, Pack]) -> set[str]:
    return {r["id"] for r in all_packs[GOLD2].rows}


def import_files(paths: list[Path], out: Path = DEFAULT_OUT, *, now: datetime | None = None) -> tuple[dict, list[str]]:
    """Nhập một hay nhiều phiếu: kiểm TẤT CẢ rồi mới ghi. Trả (kết quả, tên các phiếu thật sự mới)."""
    rc.ensure_writable(out)
    all_packs = packs.build_packs()
    draft_sha = rc.sha256_text(packs.EXERCISES)
    results = rc.read_json(out) if out.exists() else {"name": "review_results_v1", "label": rc.LABEL, "packs": {}}
    errors: list[str] = []
    fresh: list[tuple[Pack, Path, str, list[dict]]] = []
    for path in paths:
        pack = all_packs.get(path.name)
        if pack is None:
            errors.append(f"{path.name}: tên file không thuộc gói duyệt (cần một trong: {', '.join(all_packs)})")
            continue
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        if results["packs"].get(pack.filename, {}).get("xlsx_sha256") == sha:
            continue  # đúng file đã nhập → không làm gì
        try:
            fresh.append((pack, path, sha, [to_record(pack, r) for r in validate_file(path, pack)]))
        except ReviewError as e:
            errors += e.errors
    names = {n: {r["reviewer"].casefold() for r in results["packs"].get(n, {}).get("rows", [])} for n in (GOLD1, GOLD2)}
    names |= {pack.filename: {r["reviewer"].casefold() for r in rows} for pack, _, _, rows in fresh if pack.filename in (GOLD1, GOLD2)}
    if same := names[GOLD1] & names[GOLD2]:
        errors.append(f"{GOLD2}: người duyệt 2 phải KHÁC người duyệt 1 (trùng: {', '.join(sorted(same))})")
    if errors:
        raise ReviewError(errors)
    if not fresh:
        return results, []
    stamp = (now or datetime.now(UTC)).isoformat(timespec="seconds")
    for pack, _, sha, rows in fresh:
        old = results["packs"].get(pack.filename)
        results["packs"][pack.filename] = {
            "xlsx_sha256": sha, "imported_at": stamp, "draft_sha256": draft_sha, "rows": rows,
            "replaced_sha256": [*(old or {}).get("replaced_sha256", []), *([old["xlsx_sha256"]] if old else [])]}
    results["summary"] = summarize(results, rc.read_json(packs.EXERCISES)["items"], second_sample_ids(all_packs))
    tmp = out.with_suffix(".tmp")
    rc.write_json(tmp, results)
    os.replace(tmp, out)  # ghi nguyên vẹn hoặc không ghi
    return results, [p.filename for p, *_ in fresh]


def adjudicate(path: Path, out: Path = DEFAULT_OUT) -> dict:
    """Ghi phán quyết cho bài bất đồng vào kết quả duyệt. Không sửa phiếu; kappa vẫn tính trên phiếu gốc."""
    rc.ensure_writable(out)
    results, adj = rc.read_json(out), rc.read_json(path)
    draft, second = rc.read_json(packs.EXERCISES)["items"], second_sample_ids(packs.build_packs())
    if missing := [n for n in (GOLD1, GOLD2) if n not in results["packs"]]:
        raise ReviewError([f"chưa nhập {', '.join(missing)}"])
    errors = []
    if adj.get("xlsx_sha256") != {n: results["packs"][n]["xlsx_sha256"] for n in (GOLD1, GOLD2)}:
        errors.append("phán quyết không ứng với các phiếu đang nhập (sha256 khác)")
    if not adj.get("decided_by") or parse_date(adj.get("date", "")) is None:
        errors.append("thiếu người chốt (decided_by) hoặc ngày (date)")
    plain = gold_status({k: v for k, v in results.items() if k != "adjudications"}, draft, second)
    for key, x in adj.get("items", {}).items():
        if plain.get(key, {}).get("status") != "dispute":
            errors.append(f"{key}: không phải bài bất đồng")
        if x.get("follow") not in (1, 2) or not x.get("reason"):
            errors.append(f"{key}: follow phải là 1 hoặc 2 và phải có reason")
    if errors:
        raise ReviewError(errors)
    results["adjudications"] = adj
    results["summary"] = summarize(results, draft, second)
    tmp = out.with_suffix(".tmp")
    rc.write_json(tmp, results)
    os.replace(tmp, out)
    return results


def print_summary(results: dict) -> None:
    for name, p in results["packs"].items():
        print(f"{name:34}{len(p['rows']):>4} dòng  {dict(Counter(r['decision'] for r in p['rows'])) if name != OWN else ''}")
    for k, v in results.get("summary", {}).items():
        if k != "decisions":
            print(f"  {k}: {v}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="*", type=Path)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--summary", action="store_true")
    parser.add_argument("--adjudicate", type=Path)
    args = parser.parse_args(argv)
    if args.adjudicate:
        try:
            print_summary(adjudicate(args.adjudicate, args.out))
        except ReviewError as e:
            print("KHÔNG GHI GÌ: " + "; ".join(e.errors), file=sys.stderr)
            return 1
        return 0
    if args.summary or not args.files:
        if not args.out.exists():
            print("CHƯA CÓ kết quả duyệt nào được nhập.")
            return 0 if args.summary else 2
        print_summary(rc.read_json(args.out))
        return 0
    try:
        results, imported = import_files(args.files, args.out)
    except ReviewError as e:
        print(f"KHÔNG NHẬP GÌ: {len(e.errors)} lỗi.", file=sys.stderr)
        for line in e.errors[:MAX_ERRORS_SHOWN]:
            print(f"  - {line}", file=sys.stderr)
        if len(e.errors) > MAX_ERRORS_SHOWN:
            print(f"  … và {len(e.errors) - MAX_ERRORS_SHOWN} lỗi nữa", file=sys.stderr)
        return 1
    print("Đã nhập: " + ", ".join(imported) if imported else "Không có gì mới (đúng các file đã nhập trước đó).")
    print_summary(results)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
