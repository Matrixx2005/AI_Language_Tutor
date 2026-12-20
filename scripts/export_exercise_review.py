"""Phiếu duyệt bài tập CHƯA DUYỆT theo dạng bài (sau đăng ký). CHỈ ĐỌC DB, 0 LLM, 0 mạng.

  python scripts/export_exercise_review.py --types translate_vi_en --file docs/bai-tap/BAI_DICH_CHUA_DUYET.xlsx
  python scripts/export_exercise_review.py --types mcq,cloze,reorder,error_correction,true_false,listen_choose,word_order_kids,fix_the_sentence \
      --file docs/bai-tap/BAI_TAP_CON_LAI_CHUA_DUYET.xlsx

Phiếu đúng định dạng scripts/apply_reviewed_xlsx.py đọc (sheet "Bài tập", cột quyet_dinh Giữ/Bỏ), áp kết quả bằng:
  python scripts/apply_reviewed_xlsx.py --xlsx <phiếu.xlsx> --reviewer "Tên"            # thử, không ghi
  python scripts/apply_reviewed_xlsx.py --xlsx <phiếu.xlsx> --reviewer "Tên" --apply    # ghi thật

Chỉ lấy nội dung bài tập và SỐ lượt làm; không đọc bài làm của người học.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import review_common as rc  # noqa: E402  (tự thêm backend/ vào sys.path)
from apply_reviewed_xlsx import ParseRefusal, parse_display_to_structured, render_display_fields  # noqa: E402
from review_xlsx import Column, Pack, has_any_answer, write_pack  # noqa: E402

from app.exercises.kids_types import KIDS_RULE_GRADED_TYPES  # noqa: E402

SHEET = "Bài tập"
DE, DA, GT = "Đề bài (bé nhìn thấy)", "Đáp án đúng", "Giải thích"  # tên cột apply_reviewed_xlsx.py yêu cầu
# Tên dạng bài và khuôn PHẢI GIỮ khi sửa trong ô (sai khuôn → công cụ áp dụng từ chối dòng đó).
TYPES = {
    "mcq": ("Trắc nghiệm", "Đề: dòng câu hỏi, sau đó mỗi dòng 'A. ...' đến 'D. ...'. Đáp án: đúng một dòng 'X. ...' trùng một lựa chọn."),
    "cloze": ("Điền từ", "Đề: câu có '___'. Đáp án: các từ chấp nhận cách nhau ' / ', dòng sau '(các đáp án được chấp nhận)'."),
    "reorder": ("Sắp xếp câu", "Đề: dòng 'Sắp xếp thành câu đúng:' rồi các mảnh cách nhau ' / '. Đáp án: mỗi câu đúng một dòng."),
    "error_correction": ("Tìm và sửa lỗi", "Đề: dòng 'Tìm và sửa lỗi:' rồi câu sai. Đáp án: các câu đúng, dòng cuối '(Lỗi: \"sai\" → \"đúng\")'."),
    "translate_vi_en": ("Dịch Việt→Anh", "Đề: dòng 'Dịch sang tiếng Anh:' rồi câu tiếng Việt. Đáp án: câu tham chiếu, dòng 'Tiêu chí: a; b; c'."),
    "true_false": ("Đúng/Sai (trẻ em)", "Đề: một câu nhận định. Đáp án: ĐÚNG hoặc SAI."),
    "listen_choose": ("Nghe và chọn (trẻ em)", "Đề: dòng '(Bé nghe đọc: \"...\")', 'Chọn câu nghe được:', rồi mỗi lựa chọn một dòng '- ...'. "
                                               "Đáp án: trùng nguyên văn một lựa chọn."),
    "word_order_kids": ("Xếp câu (trẻ em)", "Đề: dòng 'Xếp thành câu đúng:' rồi các từ cách nhau ' / '. Đáp án: mỗi câu đúng một dòng."),
    "fix_the_sentence": ("Sửa từ sai (trẻ em)", "Đề: dòng 'Bấm vào từ sai rồi chọn từ đúng:', dòng câu, dòng 'Lựa chọn: a / b'. "
                                                "Đáp án: từ đúng, phải là một lựa chọn."),
}
COLUMNS = [
    Column("STT", 6), Column("exercise_id", 38), Column("Dạng bài", 20), Column("Đối tượng", 11), Column("Cấp", 6),
    Column("Bài học", 30), Column("Nguồn", 16), Column(DE, 46), Column(DA, 46), Column(GT, 44),
    Column("Cảnh báo tự động", 36), Column("Số lượt làm", 10),
    Column("quyet_dinh", 11, fill=True, choices=("Giữ", "Bỏ")), Column("Ghi chú của bạn", 40, fill=True),
]


REORDER_CHECK_MIN_TOKENS = 4  # từ 4 từ trở lên thường xếp được nhiều câu đúng


def warnings(exercise_type: str, payload: dict, key: dict, de: str, da: str, explanation: str, attempts: int) -> list[str]:
    """Gợi ý để xem trước, KHÔNG thay cho đánh giá của người duyệt."""
    out = []
    if not da.strip() or da.strip() in ("(các đáp án được chấp nhận)", "Tiêu chí:"):
        out.append("đáp án trống hoặc không khớp lựa chọn")
    if exercise_type == "translate_vi_en":
        source, reference = str(payload.get("source_vi", "")), str(key.get("reference", ""))
        if not source.strip():
            out.append("đề trống")
        if reference and (not reference[0].isupper() or reference.rstrip()[-1:] not in ".?!"):
            out.append("đáp án chưa viết hoa đầu câu hoặc thiếu dấu câu cuối")
        if not key.get("rubric"):
            out.append("thiếu tiêu chí chấm")
        if source and not any(c in rc.VI_CHARS for c in source.lower()):
            out.append("đề có vẻ không phải tiếng Việt")
        if len(source.split()) > 25:
            out.append("đề dài (> 25 từ)")
    elif exercise_type == "cloze" and "___" not in str(payload.get("sentence", "")):
        out.append("câu không có chỗ trống '___'")
    elif exercise_type in ("mcq", "listen_choose"):
        options = [str(o).strip().lower() for o in payload.get("options") or []]
        if len(set(options)) != len(options):
            out.append("có lựa chọn trùng nhau")
    elif exercise_type in ("reorder", "word_order_kids") and len(key.get("accepted") or []) > 1:
        out.append(f"{len(key['accepted'])} cách xếp được chấp nhận: kiểm tra có thiếu cách đúng nào không")
    elif exercise_type in ("reorder", "word_order_kids") and len(payload.get("tokens") or []) >= REORDER_CHECK_MIN_TOKENS:
        # 2026-12-20: "These are new shoes" đúng nhưng bị chấm sai vì đáp án chỉ có "These shoes are new".
        where = "ghi vào 'Ghi chú của bạn' (bài đã có lượt làm)" if attempts else "thêm vào 'Đáp án đúng', mỗi cách một dòng"
        out.append(f"chỉ 1 cách xếp được chấp nhận: có cách xếp đúng khác không? Nếu có, {where}")
    if re.search(r"\b(kill|die|blood|gun|drunk|beer|wine|sexy)\b", f"{de} {da}", re.IGNORECASE) and exercise_type in KIDS_RULE_GRADED_TYPES:
        out.append("từ có thể không hợp với trẻ em")
    if not explanation.strip():
        out.append("thiếu giải thích")
    if attempts:
        out.append(f"đã có {attempts} lượt làm: sửa đáp án sẽ bị từ chối")
    return out


def apply_would_refuse(exercise_type: str, payload: dict, key: dict, de: str, da: str, explanation: str, attempts: int) -> str:
    """Chạy thử bộ phân tích của apply_reviewed_xlsx.py với nội dung GIỮ NGUYÊN: dòng nào chọn Giữ mà vẫn bị từ chối thì báo trước."""
    try:
        parsed = parse_display_to_structured(exercise_type, de, da, explanation, payload, key)
    except ParseRefusal as exc:
        return f"chọn Giữ sẽ bị công cụ áp dụng từ chối ({exc})"
    if attempts and parsed.answer_key != key:
        return "chọn Giữ sẽ bị từ chối dù không sửa gì (công cụ chuẩn hóa đáp án, bài đã có lượt làm): xem HUONG_DAN"
    return ""


def load_rows(types: list[str]) -> list[dict]:
    from sqlalchemy import func, select

    from app.db.session import get_sessionmaker
    from app.models import Exercise, ExerciseAttempt
    from app.retrieval.corpus import load_lessons

    titles = {x.document_id: x.title for x in load_lessons("en")}
    order = {t: i for i, t in enumerate(types)}
    rows = []
    with get_sessionmaker()() as db:
        counts = dict(db.execute(select(ExerciseAttempt.exercise_id, func.count()).group_by(ExerciseAttempt.exercise_id)).all())
        q = select(Exercise).where(Exercise.exercise_type.in_(types), Exercise.validation_status == "validated",
                                   Exercise.review_status == "unreviewed")
        exercises = sorted(db.scalars(q), key=lambda e: (order[e.exercise_type], e.level_code, e.document_id, e.created_at))
        for n, ex in enumerate(exercises, start=1):
            payload, key = ex.prompt_payload or {}, ex.answer_key or {}
            de, da = render_display_fields(ex.exercise_type, payload, key)
            used = counts.get(ex.exercise_id, 0)
            notes = warnings(ex.exercise_type, payload, key, de, da, ex.explanation or "", used)
            if refuse := apply_would_refuse(ex.exercise_type, payload, key, de, da, ex.explanation or "", used):
                notes.insert(0, refuse)
            meta = ex.generation_meta if isinstance(ex.generation_meta, dict) else {}
            rows.append({
                "STT": str(n), "exercise_id": str(ex.exercise_id), "Dạng bài": TYPES[ex.exercise_type][0],
                "Đối tượng": "Trẻ em" if ex.exercise_type in KIDS_RULE_GRADED_TYPES else "Người lớn", "Cấp": ex.level_code,
                "Bài học": titles.get(ex.document_id, ex.document_id), "Nguồn": str(meta.get("model_id") or "không rõ"),
                DE: de, DA: da, GT: ex.explanation or "",
                "Cảnh báo tự động": "; ".join(notes),
                "Số lượt làm": str(used),
            })
    return rows


def build_pack(rows: list[dict], types: list[str], title: str) -> Pack:
    guide = [
        ("quyet_dinh", "Giữ: bài dùng được (có thể sửa nội dung trước). Bỏ: không dùng bài này. Để trống: chưa quyết."),
        ("Sửa nội dung", f"Sửa thẳng trong '{DE}', '{DA}', '{GT}' rồi chọn Giữ. Giữ nguyên khuôn của từng dạng (bên dưới); "
                         "sai khuôn hoặc đổi số lựa chọn/mảnh câu thì công cụ áp dụng từ chối dòng đó."),
        *((f"Khuôn: {TYPES[t][0]}", TYPES[t][1]) for t in types),
        ("Cần xem gì", "Đáp án đúng và là đáp án DUY NHẤT (hoặc đã liệt kê đủ các cách đúng); đề rõ, đúng trình độ; giải thích đúng và dễ hiểu; "
                       "bài luyện đúng điểm ngữ pháp của bài học."),
        ("Bài cho trẻ em", "Cột 'Đối tượng' = Trẻ em: từ ngữ và chủ đề phải phù hợp với trẻ; câu ngắn, quen thuộc."),
        ("Số lượt làm", "Bài đã có người làm thì KHÔNG đổi được đáp án (để không làm sai điểm cũ); muốn đổi thì chọn Bỏ và ghi chú."),
        ("Dòng 'chọn Giữ sẽ bị từ chối'", "Công cụ áp dụng dừng CẢ ĐỢT nếu một dòng Giữ bị từ chối. Với các dòng này: để trống quyet_dinh "
                                          "(duyệt sau), hoặc chọn Bỏ, hoặc khi áp dụng thêm --skip-refused để bỏ qua riêng các dòng đó."),
        ("Cảnh báo tự động", "Chỉ là gợi ý xem trước, không thay cho đánh giá của bạn; không có cảnh báo KHÔNG có nghĩa là bài đúng."),
        ("Áp dụng", 'python scripts/apply_reviewed_xlsx.py --xlsx <file này> --reviewer "Tên" (chạy thử), thêm --apply để ghi thật.'),
    ]
    by_type = {TYPES[t][0]: sum(r["Dạng bài"] == TYPES[t][0] for r in rows) for t in types}
    info = [("Số bài", str(len(rows))), ("Theo dạng", ", ".join(f"{k}: {v}" for k, v in by_type.items())),
            ("Lọc", "validated, unreviewed (DB chính, chỉ đọc)"), ("Nhãn", rc.LABEL),
            ("Có cảnh báo", str(sum(bool(r["Cảnh báo tự động"]) for r in rows))),
            ("Đã có lượt làm", str(sum(r["Số lượt làm"] != "0" for r in rows))),
            ("Chọn Giữ sẽ bị từ chối", str(sum(r["Cảnh báo tự động"].startswith("chọn Giữ sẽ bị") for r in rows)))]
    return Pack("phieu.xlsx", title, COLUMNS, rows, guide, info, sheet=SHEET)


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--types", required=True, help="các dạng bài, cách nhau bởi dấu phẩy")
    ap.add_argument("--file", type=Path, required=True)
    ap.add_argument("--title", default="Duyệt bài tập chưa duyệt")
    args = ap.parse_args()
    types = [t.strip() for t in args.types.split(",") if t.strip()]
    if unknown := [t for t in types if t not in TYPES]:
        print(f"Dạng bài không hỗ trợ: {', '.join(unknown)}. Hỗ trợ: {', '.join(TYPES)}")
        return 1
    pack = build_pack(load_rows(types), types, args.title)
    if args.file.exists() and has_any_answer(args.file, pack):
        print(f"{args.file} đã có phần duyệt. Áp dụng trước, hoặc đổi tên file cũ rồi xuất lại.")
        return 1
    write_pack(pack, args.file)
    print(f"Đã ghi {len(pack.rows)} bài vào {args.file} ({pack.info[1][1]}; có cảnh báo: {pack.info[4][1]}, đã có lượt làm: {pack.info[5][1]}, chọn Giữ sẽ bị từ chối: {pack.info[6][1]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
