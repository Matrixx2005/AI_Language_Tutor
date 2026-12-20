"""Phiếu duyệt gợi ý sửa lỗi (languages/en_week12_ext.yaml → error_hints) bằng Excel (0 LLM, 0 mạng, 0 DB). Sau đăng ký.

  python scripts/error_hints_xlsx.py export                          # ghi docs/GOI_Y_LOI_DUYET.xlsx
  python scripts/error_hints_xlsx.py import --reviewer "Tên người duyệt"
        # đọc phiếu đã điền, kiểm tra, ghi data/review/error_hints_review_v1.json

Gợi ý chưa duyệt bị ẨN với người học (app.learning.error_hints.get_visible_error_hint); mã nào ĐẠT trong file kết quả
thì hiện lại (luồng thử lại, "bài học nhỏ từ lỗi", gia sư, giáo viên ảo) sau khi khởi động lại máy chủ.
languages/ là cấu hình ĐÓNG BĂNG: import KHÔNG sửa en_week12_ext.yaml; áp thay đổi đã duyệt là bước riêng, cần chủ dự án đồng ý.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import review_common as rc  # noqa: E402  (tự thêm backend/ vào sys.path)
from export_content_review import vi_text_flags  # noqa: E402
from review_xlsx import DATA_SHEET, Column, Pack, has_any_answer, read_sheets, write_pack  # noqa: E402

from app.core.languages import get_language_config  # noqa: E402
from app.learning.error_hints import ERROR_HINTS_PATH, FORBIDDEN_WORDS, load_error_hints  # noqa: E402

XLSX = rc.ROOT / "docs" / "GOI_Y_LOI_DUYET.xlsx"
OUT = rc.REVIEW_DIR / "error_hints_review_v1.json"
MAX_CHARS = 220  # cùng ngưỡng với phiếu duyệt nội dung Tuần 13
RESULTS = ("ĐẠT", "SỬA")
TEXTS = {"Goi_y_lan_1": "hint_l1_vi", "Goi_y_lan_2": "hint_l2_vi", "Giai_thich": "explain_vi"}
COLUMNS = [
    Column("Ma", 22), Column("Loai_loi", 30), Column("Vi_du_sai_dung", 40),
    Column("Goi_y_lan_1", 52), Column("Goi_y_lan_2", 56), Column("Giai_thich", 52), Column("Canh_bao", 28),
    Column("KET_QUA", 10, fill=True, choices=RESULTS), Column("GHI_CHU", 40, fill=True),
]


def flags(text: str) -> list[str]:
    out = vi_text_flags(text, max_chars=MAX_CHARS)
    # nguyên từ, giống check_child_tutor_response ("nguyên âm" không chứa từ "ngu")
    out += [f"có từ cấm '{w}'" for w in FORBIDDEN_WORDS if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", text.casefold())]
    return out


def build_pack() -> Pack:
    hints, types = load_error_hints(), get_language_config("en").error_taxonomy
    rows = []
    for t in types:
        h = hints.get(t.id)
        texts = {c: getattr(h, f) if h else "" for c, f in TEXTS.items()}
        warn = [f"{c}: {f}" for c, text in texts.items() for f in flags(text)] if h else ["chưa có gợi ý (đang dùng gợi ý 'other')"]
        rows.append({"Ma": t.id, "Loai_loi": t.name_vi,
                     "Vi_du_sai_dung": f"{t.example_wrong} → {t.example_right}" if t.id != "other" else "—",
                     **texts, "Canh_bao": "; ".join(warn)})
    guide = [
        ("Gợi ý hiện ở đâu", "Goi_y_lan_1: sau lần sai thứ nhất. Goi_y_lan_2: sau lần sai thứ hai, và thay lời giải thích ở giáo viên ảo. "
                             "Giai_thich: sau khi chốt đáp án, trong 'bài học nhỏ từ lỗi' và lời gia sư. Áp dụng cho MỌI bài có mã lỗi này."),
        ("Người đọc", "Cả trẻ em và người lớn: giọng nhẹ nhàng, không chê ('sai rồi', 'kém', 'dốt'...), câu ngắn (≤ 220 ký tự)."),
        ("KET_QUA", "ĐẠT: giữ nguyên cả 3 câu. SỬA: đã sửa ít nhất một câu ngay trong dòng (hoặc ghi lý do ở GHI_CHU). Để trống: chưa duyệt."),
        ("Cần xem gì", "Đúng ngữ pháp tiếng Anh; KHÔNG để lộ đáp án ở gợi ý lần 1; gợi ý lần 2 cụ thể hơn lần 1; chung cho mọi bài cùng mã "
                       "(không nói tới một câu cụ thể); giải thích nêu được quy tắc."),
        ("Ma, Loai_loi, Vi_du", "Chỉ để tham khảo, không sửa. Danh mục lỗi duyệt ở phiếu riêng docs/DANH_MUC_LOI_DUYET.xlsx; "
                                "loại nào bị gộp ở đó thì gợi ý của nó cũng thôi dùng."),
        ("Sau khi điền", 'python scripts/error_hints_xlsx.py import --reviewer "Tên". Script kiểm tra và ghi kết quả, KHÔNG sửa file YAML. '
                     "Khởi động lại máy chủ: mã ĐẠT hiện lại ngay; mã SỬA chỉ hiện khi câu đã sửa được đưa vào YAML và duyệt lại."),
    ]
    info = [("Nguồn", f"languages/en_week12_ext.yaml → error_hints (sha256 {rc.sha256_text(ERROR_HINTS_PATH)[:12]})"),
            ("Số loại lỗi", str(len(rows))), ("Trạng thái hiện tại", "unreviewed: đang ẨN với người học; mã ĐẠT sẽ hiện lại sau khi import + khởi động lại máy chủ"),
            ("Nhãn", rc.LABEL)]
    return Pack(XLSX.name, "Duyệt gợi ý sửa lỗi", COLUMNS, rows, guide, info)


def apply(path: Path) -> tuple[list[dict], list[str]]:
    """Đọc phiếu → (kết quả từng mã, danh sách lỗi). Có lỗi thì không ghi gì."""
    hints = load_error_hints()
    codes = [t.id for t in get_language_config("en").error_taxonomy]
    items, errors, seen = [], [], set()
    for n, raw in enumerate(read_sheets(path).get(DATA_SHEET, []), start=2):
        row = {k: " ".join(str(v).split()) for k, v in raw.items()}
        if not any(row.values()):
            continue
        code, result = row.get("Ma", ""), row.get("KET_QUA", "").upper()
        where = f"Dòng {n} ({code})"
        if code not in codes or code in seen:
            errors.append(f"{where}: mã không có trong danh mục hoặc bị lặp (không sửa cột Ma).")
            continue
        seen.add(code)
        if result and result not in RESULTS:
            errors.append(f"{where}: KET_QUA chỉ nhận ĐẠT, SỬA hoặc để trống.")
            continue
        old = hints.get(code)
        changed = {f: row.get(c, "") for c, f in TEXTS.items() if row.get(c, "") != (getattr(old, f) if old else "")}
        item = {"id": code, "result": {"": "unreviewed", "ĐẠT": "approved", "SỬA": "edit"}[result], "note": row.get("GHI_CHU", "")}
        if result == "ĐẠT" and changed:
            errors.append(f"{where}: đã sửa {', '.join(changed)} nên chọn SỬA thay vì ĐẠT.")
        elif result == "ĐẠT" and old is None:
            errors.append(f"{where}: mã chưa có gợi ý, cần SỬA để viết gợi ý.")
        elif result == "SỬA":
            if not changed and not item["note"]:
                errors.append(f"{where}: chọn SỬA thì sửa câu trong dòng hoặc ghi lý do ở GHI_CHU.")
            for field, text in changed.items():
                bad = [f for f in flags(text) if not f.startswith("có từ 'sai/kém/yếu'")]
                if bad:
                    errors.append(f"{where}: {field} — {', '.join(bad)}.")
            item["fields"] = changed
        elif not result and changed:
            errors.append(f"{where}: đã sửa nội dung nhưng chưa chọn KET_QUA.")
        items.append(item)
    if missing := set(codes) - seen:
        errors.append(f"Thiếu dòng của: {', '.join(sorted(missing))} (đừng xóa dòng).")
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
        print(f"Đã ghi phiếu {len(pack.rows)} loại lỗi ({len(pack.rows) * 3} câu gợi ý) vào {args.file}; "
              f"dòng có cảnh báo: {sum(bool(r['Canh_bao']) for r in pack.rows)}")
        return 0
    if not args.reviewer.strip():
        print('Cần --reviewer "Tên người duyệt".')
        return 1
    items, errors = apply(args.file)
    if errors:
        print("Chưa ghi vì có lỗi:", *errors, sep="\n- ")
        return 1
    counts = {k: sum(i["result"] == k for i in items) for k in ("approved", "edit", "unreviewed")}
    rc.write_json(args.out, {
        "label": rc.LABEL, "source": "languages/en_week12_ext.yaml", "source_sha256": rc.sha256_text(ERROR_HINTS_PATH),
        "reviewer": args.reviewer.strip(), "reviewed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "complete": counts["unreviewed"] == 0, "counts": counts, "items": items, "applied_to_yaml": False,
    })
    print(f"Đã ghi {args.out}: đạt {counts['approved']}, sửa {counts['edit']}, chưa duyệt {counts['unreviewed']}.")
    print("Khởi động lại máy chủ: các mã ĐẠT sẽ hiện lại cho người học.")
    print("en_week12_ext.yaml CHƯA đổi (cấu hình đóng băng). Áp thay đổi là bước riêng, cần chủ dự án đồng ý.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
