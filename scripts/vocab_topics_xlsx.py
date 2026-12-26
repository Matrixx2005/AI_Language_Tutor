"""Duyệt từ vựng theo chủ đề bằng Excel (0 LLM, 0 mạng, 0 DB).

  python scripts/vocab_topics_xlsx.py export     # ghi docs/tu-vung/TU_VUNG_CHU_DE.xlsx
  python scripts/vocab_topics_xlsx.py import     # đọc lại file đã duyệt, cập nhật data/extended/vocab_topics_v1.json
  python scripts/vocab_topics_xlsx.py import --add --file <file>   # nhập cả từ mới: thêm vào danh mục và vào bộ ghi ở cột Bo_tu

Một từ có ở cả bộ thiếu nhi và bộ người lớn mà nội dung khác nhau thì dòng của bộ thiếu nhi được lưu thành bản riêng cho bé.
Cột KET_QUA: ĐẠT = duyệt, LOẠI = không dùng, để trống = chưa duyệt. Có thể sửa thẳng nghĩa và câu ví dụ trong file.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import review_common as rc  # noqa: E402  (tự thêm backend/ vào sys.path)
from review_xlsx import DATA_SHEET, Column, Pack, has_any_answer, read_sheets, write_pack  # noqa: E402

from app.learning.vocab_quiz import BLANK, blank_sentence, same_meaning  # noqa: E402

DATA = rc.ROOT / "data" / "extended" / "vocab_topics_v1.json"
XLSX = rc.ROOT / "docs" / "tu-vung" / "TU_VUNG_CHU_DE.xlsx"
POS = ("noun", "verb", "adj", "adv")
TO_STATUS = {"": "unreviewed", "ĐẠT": "approved", "LOẠI": "rejected"}
FIELDS = {"Tu_loai": "pos", "Cap_do": "level", "Nghia_tieng_Viet": "meaning_vi", "Cau_vi_du": "example_en", "Dich_cau_vi_du": "example_vi"}
COLUMNS = [
    Column("Bo_tu", 24), Column("Tu", 16), Column("Tu_loai", 10, choices=POS), Column("Cap_do", 9, choices=rc.LEVELS),
    Column("Nghia_tieng_Viet", 26), Column("Cau_vi_du", 48), Column("Dich_cau_vi_du", 48),
    Column("KET_QUA", 12, fill=True, choices=("ĐẠT", "LOẠI")), Column("GHI_CHU", 30, fill=True),
]


def read() -> dict:
    return rc.read_json(DATA)


def build_pack(data: dict) -> Pack:
    titles: dict[str, list[str]] = {}
    for s in data["sets"]:
        for w in s["words"]:
            titles.setdefault(w, []).append(s["title_vi"])
    result = {v: k for k, v in TO_STATUS.items()}
    rows = [{"Bo_tu": ", ".join(titles.get(w["word"], [])), "Tu": w["word"], **{c: w[f] for c, f in FIELDS.items()},
             "KET_QUA": result[w["review_status"]], "GHI_CHU": w.get("note", "")} for w in data["words"]]
    guide = [
        ("KET_QUA", "ĐẠT: dùng được. LOẠI: bỏ hẳn từ này. Để trống: chưa duyệt."),
        ("Nghĩa, câu ví dụ", "Sửa thẳng vào ô nếu chưa ổn rồi chọn ĐẠT. Câu ví dụ phải có từ cần học, chỉ một lần."),
        ("Bo_tu, Tu", "Không sửa hai cột này. Muốn chuyển từ sang bộ khác thì ghi ở GHI_CHU."),
    ]
    return Pack(XLSX.name, "Từ vựng theo chủ đề", COLUMNS, rows, guide, [("Số từ", str(len(rows))), ("Nguồn", data["note"])])


def example_ok(sentence: str, word: str) -> bool:
    """Đúng một lần từ cần học (làm được câu điền từ), hoặc chỉ có dạng biến đổi như "bones" (khi đó hỏi Việt → Anh)."""
    blanked = blank_sentence(sentence, word)
    if blanked:
        return blanked.count(BLANK) == 1
    return re.search(rf"\b{re.escape(word)}(s|es|d|ed|ing)\b", sentence, re.IGNORECASE) is not None


def moved_sets(data: dict, path: Path) -> list[str]:
    """Từ có cột Bo_tu khác dữ liệu: chỉ báo, phải chuyển tay trong file JSON."""
    now = {r["Tu"]: r["Bo_tu"] for r in build_pack(data).rows}
    rows = read_sheets(path).get(DATA_SHEET, [])
    return [f"{r['Tu']}: {now[r['Tu']]} → {r['Bo_tu']}" for r in rows if r.get("Tu") in now and r.get("Bo_tu", "") != now[r["Tu"]]]


def _kids_variant(kids: dict, base: dict) -> dict:
    """Bản riêng cho bé; `split` khi khác hẳn nghĩa hoặc từ loại với bản người lớn."""
    out = {f: kids[f] for f in FIELDS.values()}
    reordered = sorted(kids["meaning_vi"].split()) == sorted(base["meaning_vi"].split())  # "sợi mì" / "mì sợi"
    if kids["pos"] != base["pos"] or not (reordered or same_meaning(kids["meaning_vi"], base["meaning_vi"])):
        out["split"] = True
    return out


def apply(data: dict, path: Path, *, add: bool = False) -> list[str]:
    """Cập nhật `data` theo file Excel; trả danh sách lỗi (có lỗi thì không ghi gì). `add`: nhận cả từ mới và bộ mới của từ cũ."""
    words, errors = {w["word"]: w for w in data["words"]}, []
    sets = {s["title_vi"]: s for s in data["sets"]}
    for n, raw in enumerate(read_sheets(path).get(DATA_SHEET, []), start=2):
        row = {k: " ".join(str(v).split()) for k, v in raw.items()}
        if not any(row.values()):
            continue
        word = row.get("Tu", "")
        entry = words.get(word)
        named = [t.strip() for t in row.get("Bo_tu", "").split(",") if t.strip()]
        kinds = {sets[t]["kind"] for t in named if t in sets}
        before = {s["kind"] for s in data["sets"] if word in s["words"]}
        if add:
            if not named or any(t not in sets for t in named) or word != " ".join(word.lower().split()) or not word:
                errors.append(f"Dòng {n} ({word}): từ phải viết thường và cột Bo_tu phải là tên bộ có sẵn.")
                continue
            if entry is None:
                entry = words[word] = {"word": word}
                data["words"].append(entry)
            for t in named:
                if word not in sets[t]["words"]:
                    sets[t]["words"].append(word)
        if entry is None:
            errors.append(f"Dòng {n}: không có từ {row.get('Tu', '')!r} trong danh mục.")
            continue
        where = f"Dòng {n} ({entry['word']})"
        fields = {f: row.get(c, "") for c, f in FIELDS.items()}
        if kinds == {"kids"} and "topic" in before:  # từ của người lớn: chỉ đổi bản dành cho bé
            if row.get("KET_QUA", "").upper() != "ĐẠT" or not all(fields.values()) or not example_ok(fields["example_en"], word):
                errors.append(f"{where}: bản riêng cho bé phải đủ nội dung, câu ví dụ có từ cần học một lần, và là ĐẠT.")
                continue
            entry.pop("kids", None)
            if any(entry[f] != v for f, v in fields.items()):
                entry["kids"] = _kids_variant(fields, entry)
            continue
        if "topic" in kinds and before == {"kids"} and any(entry[f] != v for f, v in fields.items()):
            entry["kids"] = _kids_variant(entry, fields)  # giữ nội dung bé đang học trước khi ghi bản người lớn
        entry.update(fields)
        status = TO_STATUS.get(row.get("KET_QUA", "").upper())
        if status is None:
            errors.append(f"{where}: cột KET_QUA chỉ nhận ĐẠT, LOẠI hoặc để trống.")
            continue
        entry["review_status"] = status
        entry.pop("note", None)
        if row.get("GHI_CHU"):
            entry["note"] = row["GHI_CHU"]
        if not all(entry[f] for f in FIELDS.values()) or entry["pos"] not in POS or entry["level"] not in rc.LEVELS:
            errors.append(f"{where}: thiếu nội dung, hoặc từ loại/cấp độ không hợp lệ.")
        elif not example_ok(entry["example_en"], entry["word"]):
            errors.append(f"{where}: câu ví dụ phải có từ '{entry['word']}', chỉ một lần.")
    return errors


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["export", "import"])
    ap.add_argument("--file", type=Path, default=XLSX)
    ap.add_argument("--add", action="store_true", help="nhận cả từ mới (vào bộ ghi ở cột Bo_tu)")
    args = ap.parse_args()
    data = read()
    if args.action == "export":
        pack = build_pack(data)
        if args.file.exists() and has_any_answer(args.file, pack):
            print(f"{args.file} đã có phần duyệt. Chạy import trước, hoặc đổi tên file cũ rồi xuất lại.")
            return 1
        write_pack(pack, args.file)
        print(f"Đã ghi {len(pack.rows)} từ vào {args.file}")
        return 0
    errors = apply(data, args.file, add=args.add)
    if errors:
        print("Chưa cập nhật vì có lỗi:", *errors, sep="\n- ")
        return 1
    if not any(w["review_status"] == "unreviewed" for w in data["words"]):
        data["review_status"], data["note"] = "approved", "Từ vựng theo chủ đề do AI soạn, đã được người duyệt kiểm tra."
    DATA.write_bytes((json.dumps(data, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    counts = {s: sum(w["review_status"] == s for w in data["words"]) for s in TO_STATUS.values()}
    print(f"Đã cập nhật: duyệt {counts['approved']}, loại {counts['rejected']}, chưa duyệt {counts['unreviewed']}. Khởi động lại máy chủ để dùng.")
    if not args.add and (moved := moved_sets(data, args.file)):
        print("Cột Bo_tu khác dữ liệu, chưa chuyển:", *moved, sep="\n- ")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
