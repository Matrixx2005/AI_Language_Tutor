"""Phiếu duyệt danh mục lỗi (languages/en.yaml → error_taxonomy) bằng Excel (0 LLM, 0 mạng, 0 DB). Sau đăng ký.

  python scripts/error_taxonomy_xlsx.py export                          # ghi docs/DANH_MUC_LOI_DUYET.xlsx
  python scripts/error_taxonomy_xlsx.py import --reviewer "Tên người duyệt"
        # đọc phiếu đã điền, kiểm tra, ghi data/review/error_taxonomy_review_v1.json

languages/ là cấu hình ĐÓNG BĂNG: import KHÔNG sửa en.yaml. Áp các thay đổi đã duyệt vào en.yaml là một bước riêng,
cần chủ dự án đồng ý (đổi danh mục làm thay đổi prompt chấm bài và các số đo cũ).
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import review_common as rc  # noqa: E402  (tự thêm backend/ vào sys.path)
from review_xlsx import DATA_SHEET, Column, Pack, has_any_answer, read_sheets, write_pack  # noqa: E402

from app.core.languages import get_language_config  # noqa: E402

LANG = "en"
YAML = rc.ROOT / "languages" / f"{LANG}.yaml"
XLSX = rc.ROOT / "docs" / "DANH_MUC_LOI_DUYET.xlsx"
OUT = rc.REVIEW_DIR / "error_taxonomy_review_v1.json"
NEW_ROWS = 5  # dòng trống để đề xuất loại lỗi mới
RESULTS = ("ĐẠT", "SỬA", "GỘP", "THÊM")
EDITABLE = {"Ten": "name_vi", "Mo_ta": "description_vi", "Vi_du_sai": "example_wrong", "Vi_du_dung": "example_right"}
ID_RE = re.compile(r"^[a-z][a-z0-9_]{2,40}$")
COLUMNS = [
    Column("Ma", 24), Column("Ten", 32), Column("Mo_ta", 60), Column("Bai_hoc_lien_quan", 44),
    Column("Vi_du_sai", 34), Column("Vi_du_dung", 34),
    Column("KET_QUA", 10, fill=True, choices=RESULTS), Column("GOP_VAO", 24, fill=True), Column("GHI_CHU", 44, fill=True),
]


def taxonomy():
    return get_language_config(LANG).error_taxonomy


def lesson_titles() -> dict[str, str]:
    data = rc.read_json(rc.CORPUS)
    records = data if isinstance(data, list) else data.get("lessons") or data.get("records") or []
    return {r["document_id"]: f"{r['title']} ({r['level']})" for r in records}


def build_pack() -> Pack:
    titles = lesson_titles()
    rows = [{"Ma": t.id, "Ten": t.name_vi, "Mo_ta": t.description_vi,
             "Bai_hoc_lien_quan": "; ".join(titles.get(d, d) for d in t.topics) or "—",
             "Vi_du_sai": t.example_wrong, "Vi_du_dung": t.example_right} for t in taxonomy()]
    rows += [{"Ma": ""} for _ in range(NEW_ROWS)]
    guide = [
        ("KET_QUA", "ĐẠT: giữ nguyên. SỬA: đã sửa Ten/Mo_ta/Vi_du ngay trong dòng. GỘP: bỏ loại này, gộp vào mã ở cột GOP_VAO. "
                    "THÊM: dòng trống cuối bảng, đề xuất loại mới. Để trống: chưa duyệt."),
        ("Ma", "Không sửa mã của loại có sẵn (dữ liệu lỗi cũ dùng mã này). Loại mới: chữ thường, số, gạch dưới, ví dụ 'question_form'."),
        ("GOP_VAO", "Chỉ điền khi KET_QUA = GỘP: mã loại sẽ nhận các lỗi của loại này. Không gộp được 'other'."),
        ("Bai_hoc_lien_quan", "Chỉ để tham khảo. Muốn đổi bài học liên quan thì ghi ở GHI_CHU."),
        ("Câu hỏi gợi ý 1", "Hai loại có dễ lẫn nhau không? Ví dụ tense_form / future_form / subject_verb_agreement / missing_be_auxiliary "
                            "cùng nói về động từ: một câu sai có thể thuộc nhiều loại."),
        ("Câu hỏi gợi ý 2", "linking_clause gộp 3 thứ (từ nối, mệnh đề quan hệ, câu tường thuật): có nên tách?"),
        ("Câu hỏi gợi ý 3", "Còn lỗi phổ biến nào của người Việt chưa có (ví dụ câu hỏi/trợ động từ, so/such, a lot of)?"),
        ("Câu hỏi gợi ý 4", "Tên và mô tả có đủ rõ để người học hiểu khi đọc ở trang 'Lỗi của tôi' không?"),
        ("Sau khi điền", 'Chạy: python scripts/error_taxonomy_xlsx.py import --reviewer "Tên". Script kiểm tra và ghi kết quả, KHÔNG sửa en.yaml.'),
    ]
    info = [("Nguồn", f"languages/{LANG}.yaml → error_taxonomy (sha256 {rc.sha256_text(YAML)[:12]})"),
            ("Số loại", str(len(taxonomy()))), ("Trạng thái hiện tại", "CHƯA DUYỆT"), ("Nhãn", rc.LABEL),
            ("Dùng cho", "Chấm bài bằng Gemini (chuẩn hóa mã lỗi), trang 'Lỗi của tôi', kế hoạch Jev phân loại lỗi (docs/JEV_BUOC_7_KE_HOACH.md)")]
    return Pack(XLSX.name, "Duyệt danh mục lỗi", COLUMNS, rows, guide, info)


def clean(raw: dict) -> dict[str, str]:
    return {k: " ".join(str(v).split()) for k, v in raw.items()}


def apply(path: Path) -> tuple[list[dict], list[str]]:
    """Đọc phiếu → (kết quả từng loại, danh sách lỗi). Có lỗi thì không ghi gì."""
    types = {t.id: t for t in taxonomy()}
    items, errors, seen = [], [], set()
    rows = [clean(r) for r in read_sheets(path).get(DATA_SHEET, [])]
    merged = {r.get("Ma") for r in rows if r.get("KET_QUA", "").upper() == "GỘP"}
    for n, row in enumerate(rows, start=2):
        code, result = row.get("Ma", ""), row.get("KET_QUA", "").upper()
        if not any(row.values()):
            continue
        where = f"Dòng {n} ({code or 'dòng mới'})"
        if result and result not in RESULTS:
            errors.append(f"{where}: KET_QUA chỉ nhận {', '.join(RESULTS)} hoặc để trống.")
            continue
        if code in seen:
            errors.append(f"{where}: mã bị lặp.")
            continue
        seen.add(code)
        old = types.get(code)
        if old is None:  # dòng đề xuất loại mới
            if result != "THÊM":
                errors.append(f"{where}: mã không có trong danh mục; loại mới phải chọn THÊM.")
            elif not ID_RE.match(code) or not row.get("Ten") or not row.get("Mo_ta"):
                errors.append(f"{where}: loại mới cần Ma (chữ thường, số, _), Ten và Mo_ta.")
            else:
                items.append({"id": code, "result": "add", "fields": {f: row.get(c, "") for c, f in EDITABLE.items()},
                              "note": row.get("GHI_CHU", "")})
            continue
        changed = {f: row.get(c, "") for c, f in EDITABLE.items() if row.get(c, "") != getattr(old, f)}
        item = {"id": code, "result": {"": "unreviewed", "ĐẠT": "approved", "SỬA": "edit", "GỘP": "merge", "THÊM": "?"}[result],
                "note": row.get("GHI_CHU", "")}
        if result == "THÊM":
            errors.append(f"{where}: THÊM chỉ dùng cho dòng mới.")
        elif result == "ĐẠT" and changed:
            errors.append(f"{where}: đã sửa {', '.join(changed)} nên chọn SỬA thay vì ĐẠT.")
        elif result == "SỬA":
            if not changed and not item["note"]:
                errors.append(f"{where}: chọn SỬA thì sửa nội dung trong dòng hoặc ghi lý do ở GHI_CHU.")
            if any(not v for v in changed.values()):
                errors.append(f"{where}: không được để trống Ten/Mo_ta/Ví dụ.")
            item["fields"] = changed
        elif result == "GỘP":
            target = row.get("GOP_VAO", "")
            if code == "other":
                errors.append(f"{where}: không gộp được 'other' (mã dự phòng bắt buộc).")
            elif target not in types or target == code or target in merged:
                errors.append(f"{where}: GOP_VAO phải là một mã có sẵn khác, không phải loại cũng đang bị gộp.")
            item["merge_into"] = target
        elif not result and changed:
            errors.append(f"{where}: đã sửa nội dung nhưng chưa chọn KET_QUA.")
        items.append(item)
    missing = set(types) - seen
    if missing:
        errors.append(f"Thiếu dòng của: {', '.join(sorted(missing))} (đừng xóa dòng có sẵn).")
    return items, errors


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["export", "import"])
    ap.add_argument("--file", type=Path, default=XLSX)
    ap.add_argument("--reviewer", default="", help="tên người duyệt (bắt buộc khi import)")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    if args.action == "export":
        pack = build_pack()
        if args.file.exists() and has_any_answer(args.file, pack):
            print(f"{args.file} đã có phần duyệt. Chạy import trước, hoặc đổi tên file cũ rồi xuất lại.")
            return 1
        write_pack(pack, args.file)
        print(f"Đã ghi phiếu {len(taxonomy())} loại lỗi (+{NEW_ROWS} dòng đề xuất) vào {args.file}")
        return 0
    if not args.reviewer.strip():
        print('Cần --reviewer "Tên người duyệt".')
        return 1
    items, errors = apply(args.file)
    if errors:
        print("Chưa ghi vì có lỗi:", *errors, sep="\n- ")
        return 1
    counts = {k: sum(i["result"] == k for i in items) for k in ("approved", "edit", "merge", "add", "unreviewed")}
    rc.write_json(args.out, {
        "label": rc.LABEL, "language_code": LANG, "source": f"languages/{LANG}.yaml",
        "source_sha256": rc.sha256_text(YAML), "reviewer": args.reviewer.strip(),
        "reviewed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "complete": counts["unreviewed"] == 0, "counts": counts, "items": items,
        "applied_to_yaml": False,
    })
    print(f"Đã ghi {args.out.relative_to(rc.ROOT)}: đạt {counts['approved']}, sửa {counts['edit']}, gộp {counts['merge']}, "
          f"thêm {counts['add']}, chưa duyệt {counts['unreviewed']}.")
    print("en.yaml CHƯA đổi (cấu hình đóng băng). Áp thay đổi vào danh mục là bước riêng, cần chủ dự án đồng ý.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
