"""Tuần 13 – Lượt 6 (D4): xuất gói phiếu duyệt → docs/tuan-13/review/*.xlsx.

  python scripts/export_review_packs.py                 # xuất 6 file; file đã có người điền thì TỪ CHỐI ghi đè
  python scripts/export_review_packs.py --force         # ghi đè cả file đã điền (mất phần đã điền!)

Sau đăng ký – sản phẩm, không thuộc thí nghiệm. Chỉ đọc nguồn, 0 LLM, tất định (id và thứ tự dòng cố định theo seed).
"""
from __future__ import annotations

import argparse
import hashlib
import re
from collections import defaultdict
from pathlib import Path

import data_lint
import review_common as rc
from review_xlsx import LESSON_SHEET, Column, Pack, has_any_answer, write_pack

EXERCISES = rc.REVIEW_DIR / "gold_exercises_draft_v1.json"
SECOND_N, QUERY_N, OWN_N = 40, 30, 30
YES_NO = ("Có", "Không")
KEEP_DROP_EDIT = ("Giữ", "Bỏ", "Sửa")
TYPE_VI = {"cloze": "Điền từ", "reorder": "Sắp xếp từ", "translate_vi_en": "Dịch Việt → Anh"}
REVIEWER = [Column("nguoi_duyet", 18, fill=True, required=True, note="Tên hoặc biệt danh người duyệt. Bắt buộc ở mọi dòng."),
            Column("ngay_duyet", 14, fill=True, required=True, note="Ngày duyệt, dạng 2026-12-20 hoặc 20/12/2026. Bắt buộc ở mọi dòng.")]
COMMON_GUIDE = [
    ("Cách điền", "Chỉ điền các cột nền vàng ở sheet DUYET. KHÔNG sửa cột khác, KHÔNG thêm/xóa/đổi thứ tự cột, KHÔNG xóa dòng: "
                  "lệnh nhập sẽ từ chối CẢ FILE nếu thiếu dòng, thiếu người duyệt hoặc ngày duyệt."),
    ("Nhãn", "Mọi nội dung đang CHƯA DUYỆT. Cột máy điền chỉ là gợi ý, ô trống KHÔNG có nghĩa là đúng."),
]


def lesson_options(lessons: list[dict]) -> list[str]:
    return [f"{x['document_id']} | {x['title']}" for x in lessons]


def _info(pack_title: str, rows: list[dict], sources: dict[str, Path]) -> list[tuple[str, str]]:
    ids = "\n".join(str(r["id"]) for r in rows)
    return [("Gói", pack_title), ("Nhãn", rc.LABEL), ("Seed", str(rc.SEED)), ("Số dòng", str(len(rows))),
            ("sha256 danh sách id", hashlib.sha256(ids.encode("utf-8")).hexdigest()),
            *((f"sha256 nguồn: {p.relative_to(rc.ROOT).as_posix()}", rc.sha256_text(p)) for p in sources.values())]


def stratified(items: list[dict], key, n: int, seed_name: str) -> list[dict]:
    """Lấy n mục theo tỉ lệ từng tầng (số dư lớn nhất); trong tầng xếp theo khóa băm của seed."""
    groups: dict = defaultdict(list)
    for it in items:
        groups[key(it)].append(it)
    exact = {g: n * len(v) / len(items) for g, v in groups.items()}
    take = {g: int(x) for g, x in exact.items()}
    for g in sorted(groups, key=lambda g: (take[g] - exact[g], str(g)))[: n - sum(take.values())]:
        take[g] += 1
    out = []
    for g in sorted(groups, key=str):
        out += sorted(groups[g], key=lambda it: rc.rank_key(rc.SEED, seed_name, it["id"]))[: take[g]]
    return out


# ---------- 1 + 2: bộ vàng ----------


def _prompt_text(x: dict) -> str:
    p = x["prompt_payload"]
    if x["exercise_type"] == "cloze":
        return f"{p['sentence']}   [{' / '.join(p['options'])}]"
    return " / ".join(p["tokens"]) if x["exercise_type"] == "reorder" else p["source_vi"]


def gold_columns(lessons: list[dict]) -> list[Column]:
    ref = f"{LESSON_SHEET}!$A$2:$A${len(lessons) + 2}"
    return [
        Column("id", 34), Column("dang", 16), Column("cap_de_xuat", 10), Column("bai_ngu_phap_de_xuat", 34), Column("cau_viet", 40),
        Column("de_bai", 40), Column("dap_an", 36), Column("bien_the_chap_nhan", 40), Column("co_gan_boi_may", 34),
        Column("tieng_viet_tu_nhien", 14, True, YES_NO, required=True, note="Câu tiếng Việt đọc tự nhiên, đúng nghĩa câu Anh? Có / Không."),
        Column("dap_an_dung_duy_nhat", 18, True, ("Có", "Không", "Có đáp án khác"), note_allowed=True, required=True,
               note="Đáp án là đúng VÀ duy nhất? Nếu còn đáp án khác cũng đúng, ghi: Có đáp án khác: <đáp án>."),
        Column("cap_do_dung", 14, True, ("Giữ", "Đổi sang A1", "Đổi sang A2", "Đổi sang B1"), required=True, note="Cấp đề xuất có đúng không?"),
        Column("bai_ngu_phap_dung", 24, True, choices_ref=ref, required=True, note="Giữ, hoặc chọn bài đúng trong danh sách."),
        Column("phu_hop_tre_em", 14, True, YES_NO, required=True, note="Trẻ 6–12 tuổi đọc được, không bạo lực/bia rượu/xúc phạm? Có / Không."),
        Column("quyet_dinh", 12, True, KEEP_DROP_EDIT, required=True, note="Giữ = dùng nguyên. Bỏ = loại. Sửa = dùng câu ở cột ban_sua."),
        Column("ban_sua", 40, True, note="Chỉ khi quyết định Sửa. Dịch/Sắp xếp: câu Anh đúng. Điền từ: từ đúng; thêm đáp án khác cách nhau bằng dấu |."),
        *REVIEWER,
    ]


GOLD_GUIDE = [
    *COMMON_GUIDE,
    ("tieng_viet_tu_nhien", "Có: người Việt nói như vậy và nghĩa khớp câu Anh. Không: dịch từng chữ, thiếu/thừa nghĩa, sai chính tả, xưng hô lạ."),
    ("dap_an_dung_duy_nhat", "Có: chỉ một đáp án đúng. Không: đáp án của máy không đúng. Có đáp án khác: <ghi> khi còn cách làm đúng khác "
                             "(điền từ: is/was đều được; sắp xếp: trạng từ đổi chỗ được). Bài dịch: xét đáp án mẫu có đúng không."),
    ("cap_do_dung", "Xét NGỮ PHÁP của câu: A1 (be, hiện tại đơn, there is, can…), A2 (quá khứ, tiếp diễn, so sánh, will…), B1 (điều kiện, bị động…)."),
    ("bai_ngu_phap_dung", "Câu có thật sự luyện bài đó không? Không thì chọn bài đúng. Máy gán bằng mẫu từ nên có thể nhầm."),
    ("phu_hop_tre_em", "Không: bạo lực, bia rượu, yêu đương, xúc phạm, hoặc quá khó hiểu với trẻ."),
    ("quyet_dinh", "Giữ khi mọi cột trước đều ổn (hoặc chỉ đổi cấp/bài). Sửa khi chỉ cần chữa câu. Bỏ khi còn phân vân: thà ít mà chắc."),
    ("Thành ngữ", "Câu tục ngữ/thành ngữ dịch thoát ý (ví dụ 'ăn cháo đá bát') nên Bỏ vì không thể chấm công bằng."),
]


def gold_rows(exercises: list[dict], lessons: list[dict]) -> list[dict]:
    title = {x["document_id"]: x["title"] for x in lessons}
    rows = []
    for x in exercises:
        key = x["answer_key"]
        notes = [f for f, on in x["flags"].items() if on] + [f"ngsl_coverage={x['ngsl_coverage']}"]
        rows.append({"id": x["exercise_key"], "dang": TYPE_VI[x["exercise_type"]], "cap_de_xuat": x["level_code"],
                     "bai_ngu_phap_de_xuat": f"{title[x['document_id']]} ({x['document_id']})", "cau_viet": x["source_vi"],
                     "de_bai": _prompt_text(x), "dap_an": key.get("reference") or key["accepted"][0],
                     "bien_the_chap_nhan": " | ".join(key.get("accepted", [])), "co_gan_boi_may": ", ".join(notes)})
    return rows


def pack_gold(exercises: list[dict], lessons: list[dict]) -> Pack:
    rows = gold_rows(exercises, lessons)
    return Pack("BO_VANG_BAI_TAP.xlsx", "Bộ vàng – người duyệt 1", gold_columns(lessons), rows, GOLD_GUIDE,
                _info("Bộ vàng – người duyệt 1", rows, {"bài nháp": EXERCISES, "corpus": rc.CORPUS}), ["Giữ", *lesson_options(lessons)])


def pack_second(exercises: list[dict], lessons: list[dict]) -> Pack:
    rows = stratified(gold_rows(exercises, lessons), lambda r: r["cap_de_xuat"], SECOND_N, "nguoi2")
    rows.sort(key=lambda r: rc.rank_key(rc.SEED, "thu_tu_nguoi2", r["id"]))
    guide = [("ĐỘC LẬP", "Bạn là người duyệt THỨ HAI. Không hỏi, không xem bài của người thứ nhất trước khi điền xong."), *GOLD_GUIDE]
    return Pack("NGUOI_DUYET_2.xlsx", "Bộ vàng – người duyệt 2 (độc lập)", gold_columns(lessons), rows, guide,
                _info("Bộ vàng – người duyệt 2", rows, {"bài nháp": EXERCISES, "corpus": rc.CORPUS}), ["Giữ", *lesson_options(lessons)])


# ---------- 3: corpus ----------


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]


def examples(text: str) -> list[str]:
    """Phần sau dấu hai chấm của từng câu — ví dụ theo cách viết của corpus (máy tách, có thể sót)."""
    return [m.group(1).strip() for s in sentences(text) if (m := re.search(r":\s+(.+)$", s))]


def pack_corpus(lessons: list[dict]) -> Pack:
    cols = [Column("id", 34), Column("cap", 8), Column("tieu_de", 30), Column("noi_dung", 80), Column("vi_du_may_tach", 50),
            Column("giai_thich_dung", 14, True, YES_NO, required=True, note="Phần giải thích ngữ pháp đúng? Có / Không."),
            Column("vi_du_dung", 14, True, YES_NO, required=True, note="MỌI ví dụ đều đúng và tự nhiên? Có / Không."),
            Column("dung_cap_do", 14, True, YES_NO, required=True, note="Phù hợp cấp ghi ở cột cap? Có / Không."),
            Column("tieng_viet_tu_nhien", 18, True, (*YES_NO, "Không áp dụng"), required=True,
                   note="Corpus viết bằng tiếng Anh: chọn Không áp dụng nếu không có tiếng Việt."),
            Column("quyet_dinh", 12, True, ("Duyệt", "Sửa", "Bỏ"), required=True, note="Duyệt / Sửa / Bỏ."),
            Column("ghi_chu", 40, True, note="Nêu câu cần sửa và câu đề nghị (bắt buộc khi chọn Sửa hoặc Bỏ)."), *REVIEWER]
    rows = [{"id": x["document_id"], "cap": x["level"], "tieu_de": x["title"], "noi_dung": x["content"],
             "vi_du_may_tach": "\n".join(f"{i}. {e}" for i, e in enumerate(examples(x["content"]), 1))} for x in rc.corpus_pending(lessons)]
    guide = [*COMMON_GUIDE,
             ("Lưu ý", "Corpus đang ĐÓNG BĂNG cho thí nghiệm: kết quả duyệt chỉ được GHI LẠI, không tự sửa corpus."),
             ("giai_thich_dung", "Quy tắc nêu đúng, không thiếu điều kiện quan trọng (đối chiếu sách ngữ pháp đáng tin)."),
             ("vi_du_dung", "Đọc cả noi_dung; cột vi_du_may_tach do máy tách nên có thể sót."),
             ("dung_cap_do", "Theo CEFR: A1 cơ bản nhất, A2, B1.")]
    return Pack("CORPUS_15_BAI_CHUA_DUYET.xlsx", "Corpus – 15 bài chưa duyệt", cols, rows, guide, _info("Corpus", rows, {"corpus": rc.CORPUS}))


# ---------- 4: placement ----------


def pack_placement(items: list[dict]) -> Pack:
    found: dict[str, list[str]] = defaultdict(list)
    for rule, f in data_lint.lint_placement(items).to_dict()["findings"].items():
        for it in f["items"]:
            found[it["id"]].append(rule)
    cols = [Column("id", 22), Column("cap", 8), Column("nhom", 12), Column("cau_hoi", 46), Column("A", 18), Column("B", 18), Column("C", 18),
            Column("D", 18), Column("dap_an", 18), Column("giai_thich", 50), Column("lint_may", 24),
            Column("dap_an_dung_duy_nhat", 14, True, YES_NO, required=True, note="Đáp án đúng và là duy nhất? Có / Không."),
            Column("co_dap_an_khac_cung_dung", 16, True, ("Không", "A", "B", "C", "D"), required=True,
                   note="Có phương án khác cũng đúng? Không, hoặc chọn chữ của phương án đó."),
            Column("dung_cap_do", 14, True, YES_NO, required=True, note="Câu đúng cấp ghi ở cột cap? Có / Không."),
            Column("giai_thich_dung", 14, True, YES_NO, required=True, note="Lời giải thích đúng? Có / Không."),
            Column("quyet_dinh", 12, True, KEEP_DROP_EDIT, required=True, note="Giữ / Sửa / Bỏ."),
            Column("ban_sua", 40, True, note="Bắt buộc khi quyết định Sửa."), *REVIEWER]
    rows = []
    for q in items:
        rows.append({"id": q["question_id"], "cap": q["level_code"], "nhom": q["category"], "cau_hoi": q["question_text"],
                     **dict(zip("ABCD", q["options"], strict=True)), "dap_an": q["correct_answer"], "giai_thich": q["explanation"],
                     "lint_may": ", ".join(found[q["question_id"]]) or "không phát hiện"})
    guide = [*COMMON_GUIDE, ("Lưu ý", "File câu hỏi đang ĐÓNG BĂNG: kết quả chỉ để ĐO tỷ lệ nhãn chưa đúng, không tự sửa đề."),
             ("co_dap_an_khac_cung_dung", "Thử điền lần lượt cả 4 phương án vào câu, đọc to: phương án nào cũng thuận thì chọn chữ đó.")]
    return Pack("PLACEMENT_30_CAU.xlsx", "Placement – 30 câu", cols, rows, guide, _info("Placement", rows, {"placement": rc.PLACEMENT}))


# ---------- 5: truy vấn mẫu ----------

QUERY_WARNING = "Duyệt chỉ để ĐO tỷ lệ nhãn sai, không đổi bộ test đã đóng băng."


def pack_queries(queries: list[dict], lessons: list[dict]) -> Pack:
    docs = {x["document_id"]: x for x in lessons}
    pool = [{**q, "id": q["query_id"]} for q in queries if q.get("document_id")]
    cols = [Column("id", 18), Column("phan", 8), Column("kieu", 14), Column("truy_van", 50), Column("bai_dap_an", 40), Column("trich_bai", 60),
            Column("bai_dap_an_dung", 20, True, ("Đúng", "Sai", "Có bài khác cũng đúng"), note_allowed=True, required=True,
                   note="Bài đáp án có trả lời đúng truy vấn không? Nếu bài khác cũng đúng ghi: Có bài khác cũng đúng: <id>."),
            Column("truy_van_tu_nhien", 14, True, YES_NO, required=True, note="Người học thật có hỏi như vậy không? Có / Không."),
            Column("quyet_dinh", 12, True, KEEP_DROP_EDIT, required=True, note="Giữ / Sửa / Bỏ (chỉ để đo, không đổi bộ test)."),
            Column("ghi_chu", 34, True, note="Ghi chú tự do."), *REVIEWER]
    rows = []
    for q in stratified(pool, lambda q: (q["split"], q["query_type"]), QUERY_N, "truyvan"):
        d = docs[q["document_id"]]
        rows.append({"id": q["id"], "phan": q["split"], "kieu": q["query_type"], "truy_van": q["query"],
                     "bai_dap_an": f"{d['title']} ({d['document_id']})", "trich_bai": "\n".join(sentences(d["content"])[:3])})
    return Pack("TRUY_VAN_MAU_30.xlsx", "Truy vấn mẫu – 30", cols, rows,
                [("CẢNH BÁO", QUERY_WARNING), *COMMON_GUIDE, ("Danh sách bài", "Xem sheet DANH_SACH_BAI để tìm id của bài khác.")],
                _info("Truy vấn mẫu", rows, {"queries_v2": rc.QUERIES_V2, "corpus": rc.CORPUS}), lesson_options(lessons))


# ---------- 6: truy vấn độc lập ----------


def pack_own_queries(lessons: list[dict]) -> Pack:
    ref = f"{LESSON_SHEET}!$A$2:$A${len(lessons) + 1}"
    cols = [Column("id", 10), Column("nguoi_viet", 18, True, required=True, note="Tên hoặc biệt danh người viết."),
            Column("truy_van", 60, True, required=True, note="Một câu hỏi bằng lời của bạn. Không nhờ AI, không chép từ bài."),
            Column("bai_dap_an", 50, True, choices_ref=ref, required=True, note="Chọn bài trả lời đúng câu hỏi."),
            Column("ghi_chu", 34, True, note="Ghi chú tự do (có thể nêu kiểu hỏi).")]
    rows = [{"id": f"tv-{i:02d}"} for i in range(1, OWN_N + 1)]
    guide = [("Cách viết", "Viết bằng lời của MÌNH như đang hỏi thầy cô. KHÔNG xem kết quả truy hồi cũ, KHÔNG nhờ AI viết hay sửa."),
             ("Đa dạng kiểu hỏi", "Trộn: thuật ngữ ('thì hiện tại đơn là gì'), ví dụ ('She go to school có đúng không'), "
                                  "so sánh ('will khác going to chỗ nào'), tình huống ('muốn kể chuyện hôm qua thì nói sao')."),
             ("Phân bố", "Nên phủ ít nhất 20 bài khác nhau, đủ A1, A2, B1. Viết có dấu hay không dấu đều được."),
             ("Lưu ý", "Bộ này chỉ chạy MỘT LẦN, sau khi nhập xong; không được viết lại sau khi xem kết quả."),
             ("Cách điền", "Dòng nào chưa viết thì để trống cả dòng; không xóa dòng, không sửa cột id.")]
    return Pack("TRUY_VAN_DOC_LAP.xlsx", "Truy vấn độc lập – 30", cols, rows, guide,
                _info("Truy vấn độc lập", rows, {"corpus": rc.CORPUS}), lesson_options(lessons))


def build_packs() -> dict[str, Pack]:
    lessons = rc.load_corpus()
    exercises = rc.read_json(EXERCISES)["items"]
    packs = [pack_gold(exercises, lessons), pack_second(exercises, lessons), pack_corpus(lessons), pack_placement(rc.read_json(rc.PLACEMENT)),
             pack_queries(rc.read_json(rc.QUERIES_V2)["queries"], lessons), pack_own_queries(lessons)]
    return {p.filename: p for p in packs}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out-dir", type=Path, default=rc.PACK_DIR)
    parser.add_argument("--force", action="store_true", help="ghi đè cả file đã có người điền")
    args = parser.parse_args(argv)
    refused = 0
    for name, pack in build_packs().items():
        path = args.out_dir / name
        rc.ensure_writable(path)
        if path.exists() and not args.force and has_any_answer(path, pack):
            print(f"TỪ CHỐI ghi đè {name}: file đã có người điền (dùng --force nếu thật sự muốn).")
            refused += 1
            continue
        write_pack(pack, path)
        print(f"{name:34}{len(pack.rows):>5} dòng")
    return 1 if refused else 0


if __name__ == "__main__":
    raise SystemExit(main())
