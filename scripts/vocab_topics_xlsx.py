"""Duyệt từ vựng theo chủ đề bằng Excel (0 LLM, 0 mạng, 0 DB).

  python scripts/vocab_topics_xlsx.py export     # ghi docs/tu-vung/TU_VUNG_CHU_DE.xlsx
  python scripts/vocab_topics_xlsx.py import     # đọc lại file đã duyệt, cập nhật data/extended/vocab_topics_v1.json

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

from app.learning.vocab_quiz import BLANK, blank_sentence  # noqa: E402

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


def apply(data: dict, path: Path) -> list[str]:
    """Cập nhật `data` theo file Excel; trả danh sách lỗi (có lỗi thì không ghi gì)."""
    words, errors = {w["word"]: w for w in data["words"]}, []
    for n, raw in enumerate(read_sheets(path).get(DATA_SHEET, []), start=2):
        row = {k: " ".join(str(v).split()) for k, v in raw.items()}
        if not any(row.values()):
            continue
        entry = words.get(row.get("Tu", ""))
        if entry is None:
            errors.append(f"Dòng {n}: không có từ {row.get('Tu', '')!r} trong danh mục.")
            continue
        where = f"Dòng {n} ({entry['word']})"
        entry.update({f: row.get(c, "") for c, f in FIELDS.items()})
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
    errors = apply(data, args.file)
    if errors:
        print("Chưa cập nhật vì có lỗi:", *errors, sep="\n- ")
        return 1
    if not any(w["review_status"] == "unreviewed" for w in data["words"]):
        data["review_status"], data["note"] = "approved", "Từ vựng theo chủ đề do AI soạn, đã được người duyệt kiểm tra."
    DATA.write_bytes((json.dumps(data, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    counts = {s: sum(w["review_status"] == s for w in data["words"]) for s in TO_STATUS.values()}
    print(f"Đã cập nhật: duyệt {counts['approved']}, loại {counts['rejected']}, chưa duyệt {counts['unreviewed']}. Khởi động lại máy chủ để dùng.")
    if moved := moved_sets(data, args.file):
        print("Cột Bo_tu khác dữ liệu, chưa chuyển:", *moved, sep="\n- ")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
