"""Duyệt ví dụ Anh–Việt của thẻ học nhanh bằng Excel (0 LLM, 0 mạng, 0 DB).

  python scripts/lesson_examples_xlsx.py export     # ghi docs/the-hoc-nhanh/VI_DU_THE_HOC_NHANH.xlsx
  python scripts/lesson_examples_xlsx.py import     # đọc lại file đã duyệt, cập nhật data/extended/lesson_card_examples_v1.json

Cột KET_QUA: ĐẠT = duyệt, LOẠI = không dùng, để trống = chưa duyệt. Có thể sửa thẳng câu tiếng Anh và bản dịch trong file.
Thẻ học nhanh chỉ hiện câu ĐẠT (câu chưa duyệt chỉ hiện khi SHOW_UNREVIEWED_CONTENT=true).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import review_common as rc  # noqa: E402  (tự thêm backend/ vào sys.path)
from review_xlsx import DATA_SHEET, Column, Pack, has_any_answer, read_sheets, write_pack  # noqa: E402

from app.learning.display_names import lesson_name  # noqa: E402

DATA = rc.ROOT / "data" / "extended" / "lesson_card_examples_v1.json"
XLSX = rc.ROOT / "docs" / "the-hoc-nhanh" / "VI_DU_THE_HOC_NHANH.xlsx"
TO_STATUS = {"": "unreviewed", "ĐẠT": "approved", "LOẠI": "rejected"}
COLUMNS = [
    Column("Cap_do", 8), Column("Bai", 30), Column("Ma_bai", 34), Column("STT", 5),
    Column("Cau_tieng_Anh", 52), Column("Dich_tieng_Viet", 52),
    Column("KET_QUA", 12, fill=True, choices=("ĐẠT", "LOẠI")), Column("GHI_CHU", 30, fill=True),
]


def read() -> dict:
    return rc.read_json(DATA)


def _lessons() -> dict[str, dict]:
    return {x["document_id"]: x for x in rc.load_corpus()}


def _numbered(data: dict) -> list[tuple[int, dict]]:
    """Số thứ tự 1, 2, 3… của từng câu trong bài, theo thứ tự trong file."""
    seen: dict[str, int] = {}
    out = []
    for ex in data["examples"]:
        seen[ex["lesson_id"]] = seen.get(ex["lesson_id"], 0) + 1
        out.append((seen[ex["lesson_id"]], ex))
    return out


def build_pack(data: dict) -> Pack:
    lessons = _lessons()
    result = {v: k for k, v in TO_STATUS.items()}
    rows = []
    for n, ex in _numbered(data):
        lesson = lessons[ex["lesson_id"]]
        rows.append({
            "Cap_do": lesson["level"], "Bai": lesson_name("en", ex["lesson_id"], lesson["title"]), "Ma_bai": ex["lesson_id"],
            "STT": str(n), "Cau_tieng_Anh": ex["en"], "Dich_tieng_Viet": ex["vi"],
            "KET_QUA": result[ex["review_status"]], "GHI_CHU": ex.get("note", ""),
        })
    guide = [
        ("KET_QUA", "ĐẠT: hiện trên thẻ học nhanh. LOẠI: không dùng câu này. Để trống: chưa duyệt (không hiện)."),
        ("Câu, bản dịch", "Sửa thẳng vào ô nếu chưa ổn rồi chọn ĐẠT. Câu phải đúng ngữ pháp và minh họa đúng chủ điểm của bài."),
        ("Người học", "Thẻ hiện cho cả trẻ em: câu ngắn, từ ngữ lành mạnh."),
        ("Cap_do, Bai, Ma_bai, STT", "Không sửa các cột này."),
    ]
    return Pack(XLSX.name, "Ví dụ cho thẻ học nhanh", COLUMNS, rows, guide, [("Số câu", str(len(rows))), ("Nguồn", data["note"])])


def check_example(en: str, vi: str) -> list[str]:
    problems = []
    if not en or not vi:
        problems.append("thiếu câu tiếng Anh hoặc bản dịch")
    elif en[-1] not in ".?!":
        problems.append("câu tiếng Anh phải kết thúc bằng . ? hoặc !")
    if rc.has_vi_diacritics(en):
        problems.append("câu tiếng Anh có chữ tiếng Việt")
    if blocked := rc.kids_blocked(en, vi):
        problems.append(f"từ không hợp với trẻ em: {', '.join(blocked)}")
    return problems


def apply(data: dict, path: Path) -> list[str]:
    """Cập nhật `data` theo file Excel; trả danh sách lỗi (có lỗi thì không ghi gì)."""
    by_key = {(ex["lesson_id"], str(n)): ex for n, ex in _numbered(data)}
    errors = []
    for n, raw in enumerate(read_sheets(path).get(DATA_SHEET, []), start=2):
        row = {k: " ".join(str(v).split()) for k, v in raw.items()}
        if not any(row.values()):
            continue
        ex = by_key.get((row.get("Ma_bai", ""), row.get("STT", "")))
        if ex is None:
            errors.append(f"Dòng {n}: không có câu {row.get('Ma_bai', '')!r} số {row.get('STT', '')!r} trong dữ liệu.")
            continue
        where = f"Dòng {n} ({ex['lesson_id']} #{row['STT']})"
        status = TO_STATUS.get(row.get("KET_QUA", "").upper())
        if status is None:
            errors.append(f"{where}: cột KET_QUA chỉ nhận ĐẠT, LOẠI hoặc để trống.")
            continue
        ex.update({"en": row.get("Cau_tieng_Anh", ""), "vi": row.get("Dich_tieng_Viet", ""), "review_status": status})
        ex.pop("note", None)
        if row.get("GHI_CHU"):
            ex["note"] = row["GHI_CHU"]
        if status != "rejected" and (problems := check_example(ex["en"], ex["vi"])):
            errors.append(f"{where}: {'; '.join(problems)}.")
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
        args.file.parent.mkdir(parents=True, exist_ok=True)
        write_pack(pack, args.file)
        print(f"Đã ghi {len(pack.rows)} câu vào {args.file}")
        return 0
    errors = apply(data, args.file)
    if errors:
        print("Chưa cập nhật vì có lỗi:", *errors, sep="\n- ")
        return 1
    DATA.write_bytes((json.dumps(data, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    counts = {s: sum(ex["review_status"] == s for ex in data["examples"]) for s in TO_STATUS.values()}
    print(f"Đã cập nhật: duyệt {counts['approved']}, loại {counts['rejected']}, chưa duyệt {counts['unreviewed']}. Khởi động lại máy chủ để dùng.")
    if missing := sorted({ex["lesson_id"] for ex in data["examples"]} - {ex["lesson_id"] for ex in data["examples"] if ex["review_status"] == "approved"}):
        print(f"{len(missing)} bài chưa có câu nào ĐẠT (thẻ của bài đó chưa có ví dụ; nút ví dụ sẽ hỏi gia sư).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
