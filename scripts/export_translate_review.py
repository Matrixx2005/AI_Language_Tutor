"""Phiếu duyệt bài DỊCH Việt→Anh chưa duyệt (sau đăng ký). CHỈ ĐỌC DB, 0 LLM, 0 mạng.

  python scripts/export_translate_review.py            # ghi docs/bai-tap/BAI_DICH_CHUA_DUYET.xlsx

Phiếu đúng định dạng mà scripts/apply_reviewed_xlsx.py đọc (sheet "Bài tập", cột quyet_dinh Giữ/Bỏ), nên áp kết quả bằng:
  python scripts/apply_reviewed_xlsx.py --xlsx docs/bai-tap/BAI_DICH_CHUA_DUYET.xlsx --reviewer "Tên"            # thử, không ghi
  python scripts/apply_reviewed_xlsx.py --xlsx docs/bai-tap/BAI_DICH_CHUA_DUYET.xlsx --reviewer "Tên" --apply    # ghi thật

Chỉ lấy nội dung bài tập (đề, đáp án tham chiếu, tiêu chí, giải thích) và SỐ lượt làm; không đọc bài làm của người học.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import review_common as rc  # noqa: E402  (tự thêm backend/ vào sys.path)
from apply_reviewed_xlsx import render_display_fields  # noqa: E402
from review_xlsx import Column, Pack, has_any_answer, write_pack  # noqa: E402

XLSX = rc.ROOT / "docs" / "bai-tap" / "BAI_DICH_CHUA_DUYET.xlsx"
SHEET = "Bài tập"
DE, DA, GT = "Đề bài (bé nhìn thấy)", "Đáp án đúng", "Giải thích"  # tên cột apply_reviewed_xlsx.py yêu cầu
COLUMNS = [
    Column("STT", 6), Column("exercise_id", 38), Column("Cấp", 6), Column("Bài học", 34), Column("Nguồn", 18),
    Column(DE, 46), Column(DA, 52), Column(GT, 46), Column("Cảnh báo tự động", 36), Column("Số lượt làm", 10),
    Column("quyet_dinh", 11, fill=True, choices=("Giữ", "Bỏ")), Column("Ghi chú của bạn", 40, fill=True),
]


def warnings(source_vi: str, reference: str, rubric: list, explanation: str, attempts: int) -> list[str]:
    """Gợi ý để xem trước, KHÔNG thay cho đánh giá của người duyệt."""
    out = []
    if not source_vi.strip():
        out.append("đề trống")
    if not reference.strip():
        out.append("thiếu đáp án tham chiếu")
    elif not reference[0].isupper() or reference.rstrip()[-1:] not in ".?!":
        out.append("đáp án chưa viết hoa đầu câu hoặc thiếu dấu câu cuối")
    if not rubric:
        out.append("thiếu tiêu chí chấm")
    if re.search(r"[A-Za-z]{4,}", re.sub(r"[^\x00-\x7f]", " ", source_vi)) and not any(c in rc.VI_CHARS for c in source_vi.lower()):
        out.append("đề có vẻ không phải tiếng Việt")
    if len(source_vi.split()) > 25:
        out.append("đề dài (> 25 từ)")
    if not explanation.strip():
        out.append("thiếu giải thích")
    if attempts:
        out.append(f"đã có {attempts} lượt làm: sửa đáp án/tiêu chí sẽ bị từ chối")
    return out


def load_rows() -> list[dict]:
    from sqlalchemy import func, select

    from app.core.languages import get_language_config
    from app.db.session import get_sessionmaker
    from app.models import Exercise, ExerciseAttempt
    from app.retrieval.corpus import load_lessons

    titles = {x.document_id: x.title for x in load_lessons("en")}
    rows = []
    with get_sessionmaker()() as db:
        counts = dict(db.execute(select(ExerciseAttempt.exercise_id, func.count()).group_by(ExerciseAttempt.exercise_id)).all())
        q = (select(Exercise).where(Exercise.exercise_type == "translate_vi_en", Exercise.validation_status == "validated",
                                    Exercise.review_status == "unreviewed")
             .order_by(Exercise.level_code, Exercise.document_id, Exercise.created_at))
        for n, ex in enumerate(db.scalars(q), start=1):
            payload, key = ex.prompt_payload or {}, ex.answer_key or {}
            de, da = render_display_fields(ex.exercise_type, payload, key)
            used = counts.get(ex.exercise_id, 0)
            meta = ex.generation_meta if isinstance(ex.generation_meta, dict) else {}
            rows.append({
                "STT": str(n), "exercise_id": str(ex.exercise_id), "Cấp": ex.level_code,
                "Bài học": titles.get(ex.document_id, ex.document_id), "Nguồn": str(meta.get("model_id") or "không rõ"),
                DE: de, DA: da, GT: ex.explanation or "",
                "Cảnh báo tự động": "; ".join(warnings(str(payload.get("source_vi", "")), str(key.get("reference", "")),
                                                      list(key.get("rubric") or []), ex.explanation or "", used)),
                "Số lượt làm": str(used),
            })
        get_language_config("en")  # bảo đảm cấu hình đọc được, giống apply_reviewed_xlsx
    return rows


def build_pack(rows: list[dict]) -> Pack:
    guide = [
        ("quyet_dinh", "Giữ: bài dùng được (có thể sửa nội dung trước). Bỏ: không dùng bài này. Để trống: chưa quyết."),
        ("Sửa nội dung", f"Sửa thẳng trong cột '{DE}', '{DA}', '{GT}' rồi chọn Giữ. GIỮ NGUYÊN khuôn: dòng đầu đề là "
                         "'Dịch sang tiếng Anh:', đáp án có dòng 'Tiêu chí: a; b; c'. Sai khuôn thì công cụ áp dụng từ chối dòng đó."),
        ("Cần xem gì", "Câu tiếng Việt tự nhiên, đúng trình độ; đáp án tham chiếu đúng ngữ pháp và đúng nghĩa; tiêu chí chấm nhắm đúng "
                       "điểm ngữ pháp của bài học; các cách dịch khác cũng đúng thì tiêu chí không được bắt lỗi chúng."),
        ("Vì sao quan trọng", "Gemini chấm bài dịch theo đáp án + tiêu chí; Jev chấm sơ bộ (đang tắt) chỉ nhìn đề. Đề hoặc tiêu chí sai "
                              "thì cả hai chấm sai. Bài đã duyệt là thước đo chuẩn để đo Jev."),
        ("Số lượt làm", "Bài đã có người làm thì KHÔNG đổi được đáp án/tiêu chí (để không làm sai điểm cũ); muốn đổi thì chọn Bỏ và ghi chú."),
        ("Cột 'Đề bài (bé nhìn thấy)'", "Tên cột giữ nguyên vì công cụ áp dụng cần đúng tên; bài dịch dành cho người lớn."),
        ("Áp dụng", 'python scripts/apply_reviewed_xlsx.py --xlsx docs/bai-tap/BAI_DICH_CHUA_DUYET.xlsx --reviewer "Tên" '
                    "(chạy thử), thêm --apply để ghi thật."),
    ]
    info = [("Số bài", str(len(rows))), ("Lọc", "translate_vi_en, validated, unreviewed (DB chính, chỉ đọc)"), ("Nhãn", rc.LABEL),
            ("Có cảnh báo", str(sum(bool(r["Cảnh báo tự động"]) for r in rows))),
            ("Đã có lượt làm", str(sum(r["Số lượt làm"] != "0" for r in rows)))]
    return Pack(XLSX.name, "Duyệt bài dịch Việt→Anh", COLUMNS, rows, guide, info, sheet=SHEET)


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--file", type=Path, default=XLSX)
    args = ap.parse_args()
    pack = build_pack(load_rows())
    if args.file.exists() and has_any_answer(args.file, pack):
        print(f"{args.file} đã có phần duyệt. Áp dụng trước, hoặc đổi tên file cũ rồi xuất lại.")
        return 1
    write_pack(pack, args.file)
    print(f"Đã ghi {len(pack.rows)} bài dịch vào {args.file} (có cảnh báo: {pack.info[3][1]}, đã có lượt làm: {pack.info[4][1]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
