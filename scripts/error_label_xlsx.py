"""Phiếu NGƯỜI gán loại lỗi cho bài làm sai (chuẩn vàng để đo Jev/Gemini, bước 7 hướng 2). Sau đăng ký. 0 LLM, 0 mạng.

  python scripts/error_label_xlsx.py export      # đọc DB → data/private/nhan_loi/PHIEU_GAN_LOAI_LOI.xlsx
  python scripts/error_label_xlsx.py import      # phiếu đã điền → data/private/nhan_loi/nhan_loi_nguoi.csv
  python scripts/measure_jev_labels.py --report --human-labels data/private/nhan_loi/nhan_loi_nguoi.csv

Phiếu chứa câu trả lời THẬT của người học (người lớn, đã che PII) → nằm trong data/private/ (git bỏ qua), KHÔNG commit,
không gửi đi đâu. Phiếu "mù": KHÔNG hiện gợi ý của Jev hay Gemini, để nhãn người không bị kéo theo máy (nếu thấy gợi ý,
người gán dễ đồng ý → số đo khớp bị thổi phồng). Không ghi đè phiếu đã có ô được điền.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import review_common as rc  # noqa: E402  (tự thêm backend/ vào sys.path)
from jev_label_errors import load_wrong_attempts, open_session  # noqa: E402
from review_xlsx import LESSON_SHEET, Column, Pack, has_any_answer, read_sheets, write_pack  # noqa: E402

OUT_DIR = rc.ROOT / "data" / "private" / "nhan_loi"
XLSX = OUT_DIR / "PHIEU_GAN_LOAI_LOI.xlsx"
CSV_OUT = OUT_DIR / "nhan_loi_nguoi.csv"
SHEET = "GAN_LOI"
SEP = " — "
NOT_ERROR, UNCLEAR = "KHONG_PHAI_LOI", "KHONG_RO"  # không tính vào chuẩn vàng
TYPE_NAMES = {"mcq": "Trắc nghiệm", "cloze": "Điền chỗ trống", "translate_vi_en": "Dịch Việt→Anh", "reorder": "Sắp xếp câu",
              "error_correction": "Sửa lỗi câu"}


def choice_list(language: str = "en") -> list[str]:
    from app.core.languages import get_language_config

    items = [f"{t.id}{SEP}{t.name_vi}" for t in get_language_config(language).error_taxonomy]
    return [*items, f"{NOT_ERROR}{SEP}câu trả lời thật ra ĐÚNG", f"{UNCLEAR}{SEP}không xác định được"]


def columns(n_choices: int) -> list[Column]:
    ref = f"{LESSON_SHEET}!$A$2:$A${n_choices + 1}"
    return [
        Column("STT", 6), Column("Ma_bai_lam", 38), Column("Dang_bai", 16), Column("De_bai", 48), Column("Dap_an_tham_chieu", 34),
        Column("Cau_tra_loi_nguoi_hoc", 40),
        Column("LOAI_LOI", 40, fill=True, choices_ref=ref, required=True,
               note="Chọn MỘT loại lỗi CHÍNH. Câu thật ra đúng → KHONG_PHAI_LOI; không chắc → KHONG_RO."),
        Column("GHI_CHU", 36, fill=True),
    ]


def build_pack(rows, language: str = "en") -> Pack:
    from app.core.languages import get_language_config
    from app.llm.safety import redact_pii_checked

    choices = choice_list(language)
    data = [{"STT": str(i), "Ma_bai_lam": str(r.attempt_id), "Dang_bai": TYPE_NAMES.get(r.exercise_type, r.exercise_type),
             "De_bai": r.question, "Dap_an_tham_chieu": r.reference, "Cau_tra_loi_nguoi_hoc": redact_pii_checked(r.answer)[0]}
            for i, r in enumerate(rows, 1)]
    guide = [
        ("Mục đích", "Bạn gán loại lỗi CHÍNH cho từng bài sai. Nhãn của bạn là chuẩn để đo Jev và Gemini (cần ~100 bài)."),
        ("Phiếu mù", "Phiếu cố ý KHÔNG hiện gợi ý của Jev/Gemini để bạn không bị kéo theo máy. Đừng tra cứu nhãn máy khi gán."),
        ("LOAI_LOI", "Chọn trong danh sách (sheet DANH_SACH_BAI). Nhiều lỗi → chọn lỗi ảnh hưởng nghĩa/ngữ pháp nhất."),
        (NOT_ERROR, "Câu trả lời thật ra đúng (máy chấm nhầm). Bị loại khỏi chuẩn vàng, nhưng nên ghi chú lại."),
        (UNCLEAR, "Không xác định được. Bị loại khỏi chuẩn vàng."),
        ("Quyền riêng tư", "File có câu trả lời thật của người học (người lớn, đã che PII). Chỉ lưu trên máy này, không gửi, không commit."),
        ("Xong thì", "Lưu file, đóng Excel, chạy: python scripts/error_label_xlsx.py import"),
        *[(t.id, f"{t.name_vi}. {t.description_vi} Ví dụ: {t.example_wrong} → {t.example_right}")
          for t in get_language_config(language).error_taxonomy],
    ]
    info = [("Số bài", str(len(data))), ("Nguồn", "Bài SAI đã chấm của tài khoản người lớn, mới nhất trước"),
            ("Nhãn", rc.LABEL), ("Danh mục lỗi", "languages/en.yaml → error_taxonomy (CHƯA DUYỆT)")]
    return Pack(filename=XLSX.name, title="Gán loại lỗi", columns=columns(len(choices)), rows=data, guide=guide, info=info,
                lessons=choices, sheet=SHEET)


def read_labels(path: Path, language: str = "en") -> tuple[list[dict[str, str]], dict[str, int]]:
    """Phiếu đã điền → [{attempt_id, error_type}] chỉ gồm loại trong danh mục + thống kê."""
    from app.core.languages import get_language_config

    valid = {t.id for t in get_language_config(language).error_taxonomy}
    out, stats = [], {"empty": 0, "not_error": 0, "unclear": 0, "invalid": 0}
    for row in read_sheets(path).get(SHEET, []):
        value = (row.get("LOAI_LOI") or "").split(SEP)[0].strip()
        if not value:
            stats["empty"] += 1
        elif value == NOT_ERROR:
            stats["not_error"] += 1
        elif value == UNCLEAR:
            stats["unclear"] += 1
        elif value in valid:
            out.append({"attempt_id": (row.get("Ma_bai_lam") or "").strip(), "error_type": value})
        else:
            stats["invalid"] += 1
    return out, stats


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("export", "import"))
    parser.add_argument("--xlsx", type=Path, default=XLSX)
    parser.add_argument("--csv", type=Path, default=CSV_OUT)
    parser.add_argument("--limit", type=int, default=150)
    parser.add_argument("--force", action="store_true", help="ghi đè phiếu dù đã có ô được điền")
    args = parser.parse_args(argv)

    if args.command == "export":
        if args.xlsx.exists() and not args.force:
            pack0 = Pack(filename="", title="", columns=columns(0), rows=[], guide=[], info=[], sheet=SHEET)
            if has_any_answer(args.xlsx, pack0):
                print(f"TỪ CHỐI: {args.xlsx} đã có ô được điền — không ghi đè (dùng --force nếu thật sự muốn).")
                return 1
        with open_session() as db:
            rows = load_wrong_attempts(db, limit=max(1, args.limit))
        write_pack(build_pack(rows), args.xlsx)
        print(f"Đã ghi {args.xlsx} ({len(rows)} bài). File có dữ liệu người học: KHÔNG commit, không gửi đi.")
        return 0

    labels, stats = read_labels(args.xlsx)
    rc.ensure_writable(args.csv)
    args.csv.parent.mkdir(parents=True, exist_ok=True)
    with args.csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["attempt_id", "error_type"])
        writer.writeheader()
        writer.writerows(labels)
    print(f"Nhãn hợp lệ: {len(labels)}; trống {stats['empty']}, {NOT_ERROR} {stats['not_error']}, {UNCLEAR} {stats['unclear']}, "
          f"không hợp lệ {stats['invalid']}. Đã ghi {args.csv}")
    print(f"Đo: python scripts/measure_jev_labels.py --report --human-labels {args.csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
