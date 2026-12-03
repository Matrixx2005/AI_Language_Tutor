"""Tuần 12D: Đồng bộ nội dung đã rà soát từ BAI_TAP_DA_DUYET.xlsx vào bảng exercises (mặc định --dry-run).

Đặc tính an toàn bắt buộc:
- Chỉ xử lý dòng có exercise_id tồn tại trong DB với review_status='unreviewed' và validation_status='validated'.
- Không bao giờ chạm bài đã approved, bài đã rejected, hay bài ngoài danh sách.
- Parse NGHIÊM theo từng trong 9 dạng bài dựa trên khuôn payload trong DB; từ chối (REFUSE) mọi dòng mơ hồ hoặc đổi cấu trúc.
- Chạy lại validator (validators.validate_draft / kids_types.validate_kids_exercise) trên bản mới.
- Nếu bài đã có lượt làm bài (ExerciseAttempt) mà answer_key thay đổi → REFUSE.
- Tính lại content_hash và kiểm tra xung đột trùng lặp với bài khác trong DB hoặc cùng đợt.
- Dừng NGUYÊN TỬ: nếu bất kỳ dòng "Giữ" nào bị REFUSE thì KHÔNG ghi gì (trừ khi bật --skip-refused).
- Ghi thật trong MỘT transaction + ghi log audit JSONL (id, trạng thái cũ → mới, hash cũ → mới).

Cách dùng:
  python scripts/apply_reviewed_xlsx.py --xlsx docs/tuan-11/BAI_TAP_DA_DUYET.xlsx
  python scripts/apply_reviewed_xlsx.py --xlsx docs/tuan-11/BAI_TAP_DA_DUYET.xlsx --apply
  python scripts/apply_reviewed_xlsx.py --xlsx docs/tuan-11/BAI_TAP_DA_DUYET.xlsx --apply --skip-refused
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.languages import get_language_config  # noqa: E402
from app.db.session import get_sessionmaker  # noqa: E402
from app.exercises.kids_types import KIDS_RULE_GRADED_TYPES, validate_kids_exercise  # noqa: E402
from app.exercises.validators import Draft, content_hash as classic_content_hash, validate_draft  # noqa: E402
from app.models.exercise import Exercise, ExerciseAttempt  # noqa: E402
from app.retrieval.corpus import load_lessons  # noqa: E402

DEFAULT_REVIEWER = "ai_assisted_review_2026-12-03; owner_confirmed"
SUPPORTED_TYPES = frozenset({
    "mcq", "cloze", "reorder", "error_correction", "translate_vi_en",
    "true_false", "word_order_kids", "listen_choose", "fix_the_sentence",
})


@dataclass(frozen=True)
class ParsedContent:
    prompt_payload: dict
    answer_key: dict
    explanation: str


class ParseRefusal(ValueError):
    """Ném ra khi dòng Excel mơ hồ, sai khuôn hoặc làm đổi cấu trúc không được phép."""


def _kids_content_hash(exercise_type: str, document_id: str, payload: dict, key: dict) -> str:
    raw = json.dumps(
        {"t": exercise_type, "d": document_id, "p": payload, "k": key, "g": "template_v1"},
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def compute_exercise_hash(ex: Exercise, payload: dict, key: dict, config) -> str:
    if ex.exercise_type in KIDS_RULE_GRADED_TYPES:
        return _kids_content_hash(ex.exercise_type, ex.document_id, payload, key)
    return classic_content_hash(ex.language_code, ex.exercise_type, payload, config)


def render_display_fields(exercise_type: str, payload: dict, key: dict) -> tuple[str, str]:
    """Render ngược từ (payload, key) ra (DE, DA) giống định dạng sheet 'Bài tập' — dùng cho round-trip test."""
    if exercise_type == "mcq":
        opts = payload.get("options") or []
        letters = "ABCD"
        lines = [str(payload.get("question", ""))]
        ans = str(key.get("answer", ""))
        ans_letter = ""
        for i, o in enumerate(opts):
            lines.append(f"{letters[i]}. {o}")
            if str(o) == ans:
                ans_letter = f"{letters[i]}. {o}"
        return "\n".join(lines), ans_letter

    if exercise_type == "cloze":
        acc = key.get("accepted") or []
        return str(payload.get("sentence", "")), " / ".join(str(a) for a in acc) + "\n(các đáp án được chấp nhận)"

    if exercise_type == "reorder":
        toks = payload.get("tokens") or []
        acc = key.get("accepted") or []
        return "Sắp xếp thành câu đúng:\n" + " / ".join(str(t) for t in toks), "\n".join(str(a) for a in acc)

    if exercise_type == "error_correction":
        acc = key.get("accepted") or []
        ws = str(key.get("wrong_span", ""))
        corr = str(key.get("correction", ""))
        de = "Tìm và sửa lỗi:\n" + str(payload.get("sentence", ""))
        da = "\n".join(str(a) for a in acc) + f'\n(Lỗi: "{ws}" → "{corr}")'
        return de, da

    if exercise_type == "translate_vi_en":
        de = "Dịch sang tiếng Anh:\n" + str(payload.get("source_vi", ""))
        rubric = "; ".join(str(r) for r in (key.get("rubric") or []))
        da = f"{key.get('reference', '')}\nTiêu chí: {rubric}"
        return de, da

    if exercise_type == "true_false":
        ans = "ĐÚNG" if str(key.get("answer", "")).lower() == "true" else "SAI"
        return str(payload.get("statement", "")), ans

    if exercise_type == "word_order_kids":
        toks = payload.get("tokens") or []
        acc = key.get("accepted") or []
        return "Xếp thành câu đúng:\n" + " / ".join(str(t) for t in toks), "\n".join(str(a) for a in acc)

    if exercise_type == "listen_choose":
        speak = str(payload.get("speak_text", ""))
        opts = payload.get("options") or []
        de = f'(Bé nghe đọc: "{speak}")\nChọn câu nghe được:\n' + "\n".join(f"- {o}" for o in opts)
        return de, str(key.get("answer", ""))

    if exercise_type == "fix_the_sentence":
        toks = payload.get("tokens") or []
        choices = payload.get("choices") or []
        de = "Bấm vào từ sai rồi chọn từ đúng:\n" + " ".join(str(t) for t in toks) + "\nLựa chọn: " + " / ".join(str(c) for c in choices)
        reps = key.get("accepted_replacements") or []
        return de, str(reps[0]) if reps else ""

    raise ParseRefusal(f"unsupported_type:{exercise_type}")


def parse_display_to_structured(
    exercise_type: str,
    de_text: str,
    da_text: str,
    gt_text: str,
    old_payload: dict,
    old_key: dict,
) -> ParsedContent:
    """Parse NGHIÊM từ chữ hiển thị về (prompt_payload, answer_key, explanation) dựa trên khuôn DB cũ."""
    if exercise_type not in SUPPORTED_TYPES:
        raise ParseRefusal(f"unsupported_type:{exercise_type}")

    de = (de_text or "").strip()
    da = (da_text or "").strip()
    gt = (gt_text or "").strip()
    if not de or not da or not gt:
        raise ParseRefusal("empty_required_field")

    # Giữ các metadata không đổi của payload cũ (nhưng TUYỆT ĐỐI bỏ wrong_index khỏi payload)
    base_payload = {k: v for k, v in (old_payload or {}).items() if k != "wrong_index"}

    if exercise_type == "mcq":
        lines = [ln.strip() for ln in de.splitlines() if ln.strip()]
        if len(lines) < 5:
            raise ParseRefusal("mcq_malformed_lines")
        opt_lines = lines[-4:]
        q_text = "\n".join(lines[:-4]).strip()
        if not q_text:
            raise ParseRefusal("mcq_missing_question")
        letters = ("A", "B", "C", "D")
        parsed_opts: list[str] = []
        for idx, ln in enumerate(opt_lines):
            m = re.match(rf"^{letters[idx]}\.\s*(.+)$", ln)
            if not m:
                raise ParseRefusal(f"mcq_option_prefix_mismatch_{letters[idx]}")
            parsed_opts.append(m.group(1).strip())
        if len(parsed_opts) != len(old_payload.get("options") or []):
            raise ParseRefusal("mcq_option_count_changed")

        m_ans = re.match(r"^([ABCD])\.\s*(.+)$", da.splitlines()[0].strip())
        if not m_ans:
            raise ParseRefusal("mcq_malformed_answer")
        ans_idx = letters.index(m_ans.group(1))
        ans_text = m_ans.group(2).strip()
        if parsed_opts[ans_idx] != ans_text:
            raise ParseRefusal("mcq_answer_text_mismatch_option")

        new_payload = {**base_payload, "question": q_text, "options": parsed_opts}
        new_key = {**old_key, "answer": ans_text}
        return ParsedContent(new_payload, new_key, gt)

    if exercise_type == "cloze":
        if len(re.findall(r"_{3,}", de)) != 1:
            raise ParseRefusal("cloze_not_exactly_one_blank")
        da_lines = [ln.strip() for ln in da.splitlines() if ln.strip() and not ln.strip().startswith("(")]
        if len(da_lines) != 1:
            raise ParseRefusal("cloze_ambiguous_answer_lines")
        accepted = [part.strip() for part in da_lines[0].split("/") if part.strip()]
        if not accepted:
            raise ParseRefusal("cloze_empty_accepted")
        new_payload = {**base_payload, "sentence": de}
        new_key = {**old_key, "accepted": accepted}
        return ParsedContent(new_payload, new_key, gt)

    if exercise_type == "reorder":
        lines = [ln.strip() for ln in de.splitlines() if ln.strip()]
        if len(lines) != 2 or not lines[0].lower().startswith("sắp xếp"):
            raise ParseRefusal("reorder_malformed_prompt")
        tokens = [t.strip() for t in lines[1].split("/") if t.strip()]
        old_tokens = old_payload.get("tokens") or []
        if len(tokens) != len(old_tokens) or sorted(tokens) != sorted(str(t) for t in old_tokens):
            raise ParseRefusal("reorder_tokens_structure_changed")
        accepted = [ln.strip() for ln in da.splitlines() if ln.strip()]
        if not accepted:
            raise ParseRefusal("reorder_empty_accepted")
        new_payload = {**base_payload, "tokens": tokens}
        new_key = {**old_key, "accepted": accepted}
        return ParsedContent(new_payload, new_key, gt)

    if exercise_type == "error_correction":
        lines = [ln.strip() for ln in de.splitlines() if ln.strip()]
        if len(lines) != 2 or not lines[0].lower().startswith("tìm và sửa lỗi"):
            raise ParseRefusal("error_correction_malformed_prompt")
        sentence = lines[1]
        da_lines = [ln.strip() for ln in da.splitlines() if ln.strip()]
        err_meta = [ln for ln in da_lines if ln.startswith("(Lỗi:")]
        acc_lines = [ln for ln in da_lines if not ln.startswith("(Lỗi:")]
        if not acc_lines or len(err_meta) != 1:
            raise ParseRefusal("error_correction_malformed_answer")
        m_span = re.match(r'^\(Lỗi:\s*"([^"]+)"\s*→\s*"([^"]+)"\)$', err_meta[0])
        if not m_span:
            raise ParseRefusal("error_correction_malformed_span")
        new_payload = {**base_payload, "sentence": sentence}
        new_key = {
            **old_key,
            "accepted": acc_lines,
            "wrong_span": m_span.group(1).strip(),
            "correction": m_span.group(2).strip(),
        }
        return ParsedContent(new_payload, new_key, gt)

    if exercise_type == "translate_vi_en":
        lines = [ln.strip() for ln in de.splitlines() if ln.strip()]
        if len(lines) != 2 or not lines[0].lower().startswith("dịch sang tiếng anh"):
            raise ParseRefusal("translate_malformed_prompt")
        source_vi = lines[1]
        da_lines = [ln.strip() for ln in da.splitlines() if ln.strip()]
        rubric_lines = [ln for ln in da_lines if ln.startswith("Tiêu chí:")]
        ref_lines = [ln for ln in da_lines if not ln.startswith("Tiêu chí:") and not ln.startswith("(Cũng chấp nhận:")]
        if len(ref_lines) != 1 or len(rubric_lines) != 1:
            raise ParseRefusal("translate_malformed_answer")
        rubric_raw = rubric_lines[0][len("Tiêu chí:"):].strip()
        rubric = [r.strip() for r in rubric_raw.split(";") if r.strip()]
        if not (1 <= len(rubric) <= 5):
            raise ParseRefusal("translate_invalid_rubric_count")
        new_payload = {**base_payload, "source_vi": source_vi}
        new_key = {**old_key, "reference": ref_lines[0], "rubric": rubric}
        return ParsedContent(new_payload, new_key, gt)

    if exercise_type == "true_false":
        ans_norm = da.upper()
        if ans_norm == "ĐÚNG":
            ans_val = "true"
        elif ans_norm == "SAI":
            ans_val = "false"
        else:
            raise ParseRefusal("true_false_invalid_answer")
        if str(old_key.get("answer", "")).lower() != ans_val:
            raise ParseRefusal("true_false_answer_polarity_changed")
        m_q = re.search(r'"([^"]+)"', de)
        new_payload = {**base_payload, "statement": de}
        if m_q:
            new_payload["sentence"] = m_q.group(1).strip()
        new_key = {**old_key, "answer": ans_val}
        return ParsedContent(new_payload, new_key, gt)

    if exercise_type == "word_order_kids":
        lines = [ln.strip() for ln in de.splitlines() if ln.strip()]
        if len(lines) != 2 or not lines[0].lower().startswith("xếp thành câu đúng"):
            raise ParseRefusal("word_order_kids_malformed_prompt")
        tokens = [t.strip() for t in lines[1].split("/") if t.strip()]
        old_tokens = old_payload.get("tokens") or []
        if len(tokens) != len(old_tokens) or sorted(tokens) != sorted(str(t) for t in old_tokens):
            raise ParseRefusal("word_order_kids_tokens_structure_changed")
        accepted = [ln.strip() for ln in da.splitlines() if ln.strip()]
        if not accepted:
            raise ParseRefusal("word_order_kids_empty_accepted")
        new_payload = {**base_payload, "tokens": tokens}
        new_key = {**old_key, "accepted": accepted}
        return ParsedContent(new_payload, new_key, gt)

    if exercise_type == "listen_choose":
        lines = [ln.strip() for ln in de.splitlines() if ln.strip()]
        if len(lines) < 5:
            raise ParseRefusal("listen_choose_malformed_prompt")
        m_speak = re.match(r'^\(Bé nghe đọc:\s*"(.+)"\)$', lines[0])
        if not m_speak:
            raise ParseRefusal("listen_choose_missing_speak_header")
        speak_text = m_speak.group(1).strip()
        opt_lines = [ln[2:].strip() for ln in lines[2:] if ln.startswith("- ")]
        old_opts = old_payload.get("options") or []
        if len(opt_lines) != len(old_opts):
            raise ParseRefusal("listen_choose_option_count_changed")
        ans = da.splitlines()[0].strip()
        if ans not in opt_lines:
            raise ParseRefusal("listen_choose_answer_not_in_options")
        new_payload = {**base_payload, "speak_text": speak_text, "options": opt_lines}
        new_key = {**old_key, "answer": ans}
        return ParsedContent(new_payload, new_key, gt)

    if exercise_type == "fix_the_sentence":
        lines = [ln.strip() for ln in de.splitlines() if ln.strip()]
        if len(lines) != 3 or not lines[0].lower().startswith("bấm vào từ sai") or not lines[2].startswith("Lựa chọn:"):
            raise ParseRefusal("fix_sentence_malformed_prompt")
        tokens = [t.strip() for t in lines[1].split() if t.strip()]
        choices = [c.strip() for c in lines[2][len("Lựa chọn:"):].split("/") if c.strip()]
        old_tokens = old_payload.get("tokens") or []
        old_choices = old_payload.get("choices") or []
        if len(tokens) != len(old_tokens) or tokens != [str(t) for t in old_tokens]:
            raise ParseRefusal("fix_sentence_tokens_structure_changed")
        if len(choices) != len(old_choices):
            raise ParseRefusal("fix_sentence_choices_count_changed")
        # wrong_index luôn chuyển sang answer_key (KHÔNG còn trong prompt_payload!)
        wrong_idx = old_key.get("wrong_index") if "wrong_index" in old_key else old_payload.get("wrong_index")
        if not isinstance(wrong_idx, int) or not (0 <= wrong_idx < len(tokens)):
            raise ParseRefusal("fix_sentence_invalid_wrong_index")
        rep = da.splitlines()[0].strip()
        if not rep:
            raise ParseRefusal("fix_sentence_empty_replacement")
        new_payload = {**base_payload, "tokens": tokens, "choices": choices}
        new_key = {**old_key, "wrong_index": wrong_idx, "accepted_replacements": [rep]}
        return ParsedContent(new_payload, new_key, gt)

    raise ParseRefusal(f"unsupported_type:{exercise_type}")


def _load_xlsx_rows_stdlib(xlsx_path: Path, sheet_name: str = "Bài tập") -> list[dict]:
    """Đọc sheet .xlsx bằng thư viện chuẩn Python (zipfile + xml) khi môi trường không cài openpyxl."""
    import xml.etree.ElementTree as ET
    import zipfile

    ns = {
        "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
        "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    }
    with zipfile.ZipFile(xlsx_path, "r") as zf:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            sst = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in sst.findall("m:si", ns):
                shared.append("".join(t.text or "" for t in si.findall(".//m:t", ns)))

        wb_xml = ET.fromstring(zf.read("xl/workbook.xml"))
        rels_xml = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        rid_to_target = {
            rel.attrib["Id"]: rel.attrib["Target"]
            for rel in rels_xml
            if "Id" in rel.attrib and "Target" in rel.attrib
        }
        target_sheet = None
        for sh in wb_xml.findall(".//m:sheet", ns):
            if sh.attrib.get("name") == sheet_name:
                rid = sh.attrib.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
                target_sheet = rid_to_target.get(rid or "")
                break
        if not target_sheet:
            raise ValueError(f"Không tìm thấy sheet '{sheet_name}' trong {xlsx_path}")
        clean_target = target_sheet.lstrip("/")
        sheet_xml_path = clean_target if clean_target.startswith("xl/") else f"xl/{clean_target}"
        ws_xml = ET.fromstring(zf.read(sheet_xml_path))

        def _col_index(ref: str) -> int:
            letters = "".join(ch for ch in ref if ch.isalpha())
            idx = 0
            for ch in letters:
                idx = idx * 26 + (ord(ch.upper()) - ord("A") + 1)
            return idx - 1

        def _cell_val(c_el) -> str | int | None:
            ctype = c_el.attrib.get("t", "")
            if ctype == "inlineStr":
                return "".join(t.text or "" for t in c_el.findall(".//m:t", ns))
            v_el = c_el.find("m:v", ns)
            if v_el is None or v_el.text is None:
                return None
            if ctype == "s":
                return shared[int(v_el.text)]
            return v_el.text

        raw_rows: list[list] = []
        for row_el in ws_xml.findall(".//m:sheetData/m:row", ns):
            vals: list = []
            for c_el in row_el.findall("m:c", ns):
                ci = _col_index(c_el.attrib.get("r", "A1"))
                while len(vals) <= ci:
                    vals.append(None)
                vals[ci] = _cell_val(c_el)
            raw_rows.append(vals)

    if not raw_rows:
        return []
    headers = [str(h) if h is not None else "" for h in raw_rows[0]]
    out: list[dict] = []
    for rvals in raw_rows[1:]:
        row = {headers[i]: (rvals[i] if i < len(rvals) else None) for i in range(len(headers)) if headers[i]}
        if not row.get("exercise_id"):
            continue
        out.append(row)
    return out


def load_xlsx_rows(xlsx_path: Path) -> list[dict]:
    try:
        import openpyxl
    except ModuleNotFoundError:
        return _load_xlsx_rows_stdlib(xlsx_path)

    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    if "Bài tập" not in wb.sheetnames:
        raise ValueError(f"Không tìm thấy sheet 'Bài tập' trong {xlsx_path}")
    ws = wb["Bài tập"]
    headers = [ws.cell(1, c).value for c in range(1, ws.max_column + 1)]
    rows: list[dict] = []
    for r in range(2, ws.max_row + 1):
        row = {str(headers[c - 1]): ws.cell(r, c).value for c in range(1, ws.max_column + 1)}
        if not row.get("exercise_id"):
            continue
        rows.append(row)
    return rows


def apply_reviewed_rows(
    session: Session,
    rows: list[dict],
    *,
    dry_run: bool = True,
    skip_refused: bool = False,
    reviewer: str = DEFAULT_REVIEWER,
    audit_log_path: Path | None = None,
) -> dict:
    """Áp dụng các dòng đã rà soát từ BAI_TAP_DA_DUYET.xlsx vào bảng exercises (mặc định dry_run=True)."""
    config = get_language_config("en")
    lesson_ids = {x.document_id for x in load_lessons("en")}

    attempted_ids = set(session.scalars(select(ExerciseAttempt.exercise_id).distinct()))
    all_db_exercises = {ex.exercise_id: ex for ex in session.scalars(select(Exercise))}
    hash_owner: dict[str, uuid.UUID] = {ex.content_hash: ex.exercise_id for ex in all_db_exercises.values()}

    planned_keep: list[dict] = []
    planned_reject: list[dict] = []
    refused: list[dict] = []
    skipped_ineligible: list[dict] = []
    unchanged_count = 0
    batch_new_hashes: dict[str, uuid.UUID] = {}

    for row in rows:
        stt = row.get("STT")
        eid_raw = str(row.get("exercise_id", "")).strip()
        decision = str(row.get("quyet_dinh") or "").strip()
        if not decision:
            skipped_ineligible.append({"stt": stt, "exercise_id": eid_raw, "reason": "empty_decision"})
            continue

        try:
            eid = uuid.UUID(eid_raw)
        except ValueError:
            refused.append({"stt": stt, "exercise_id": eid_raw, "type": "unknown", "reason": "invalid_uuid"})
            continue

        ex = all_db_exercises.get(eid)
        if ex is None:
            skipped_ineligible.append({"stt": stt, "exercise_id": eid_raw, "reason": "not_found_in_db"})
            continue
        if ex.review_status != "unreviewed" or ex.validation_status != "validated":
            skipped_ineligible.append({
                "stt": stt,
                "exercise_id": eid_raw,
                "reason": f"ineligible_status:{ex.review_status}/{ex.validation_status}",
            })
            continue

        dec_low = decision.lower()
        if dec_low in ("bỏ", "bo"):
            planned_reject.append({
                "stt": stt,
                "ex": ex,
                "old_status": ex.review_status,
                "old_hash": ex.content_hash,
            })
            continue

        if dec_low not in ("giữ", "giu"):
            skipped_ineligible.append({"stt": stt, "exercise_id": eid_raw, "reason": f"unsupported_decision:{decision}"})
            continue

        # Dòng "Giữ": parse nghiêm theo từng dạng
        try:
            parsed = parse_display_to_structured(
                ex.exercise_type,
                str(row.get("Đề bài (bé nhìn thấy)") or ""),
                str(row.get("Đáp án đúng") or ""),
                str(row.get("Giải thích") or ""),
                ex.prompt_payload or {},
                ex.answer_key or {},
            )
        except ParseRefusal as exc:
            refused.append({"stt": stt, "exercise_id": eid_raw, "type": ex.exercise_type, "reason": f"parse:{exc}"})
            continue

        # Chặn đổi answer_key nếu bài đã có lượt làm bài (ExerciseAttempt)
        if ex.exercise_id in attempted_ids and parsed.answer_key != (ex.answer_key or {}):
            refused.append({
                "stt": stt,
                "exercise_id": eid_raw,
                "type": ex.exercise_type,
                "reason": "attempted_answer_key_changed",
            })
            continue

        # Chạy validator tương ứng của dạng bài
        if ex.exercise_type in KIDS_RULE_GRADED_TYPES:
            v_errs = validate_kids_exercise(ex.exercise_type, parsed.prompt_payload, parsed.answer_key)
        else:
            draft = Draft(
                exercise_type=ex.exercise_type,
                level_code=ex.level_code,
                error_type=ex.error_type,
                document_id=ex.document_id,
                payload=parsed.prompt_payload,
                answer_key=parsed.answer_key,
                explanation=parsed.explanation,
            )
            v_errs = validate_draft(draft, config, lesson_ids)
        if v_errs:
            refused.append({
                "stt": stt,
                "exercise_id": eid_raw,
                "type": ex.exercise_type,
                "reason": "validator:" + ",".join(v_errs),
            })
            continue

        # Tính lại content_hash và kiểm tra xung đột duy nhất
        new_hash = compute_exercise_hash(ex, parsed.prompt_payload, parsed.answer_key, config)
        existing_owner = hash_owner.get(new_hash)
        if existing_owner is not None and existing_owner != ex.exercise_id:
            refused.append({
                "stt": stt,
                "exercise_id": eid_raw,
                "type": ex.exercise_type,
                "reason": f"content_hash_conflict_with_db:{existing_owner}",
            })
            continue
        batch_owner = batch_new_hashes.get(new_hash)
        if batch_owner is not None and batch_owner != ex.exercise_id:
            refused.append({
                "stt": stt,
                "exercise_id": eid_raw,
                "type": ex.exercise_type,
                "reason": f"content_hash_conflict_in_batch:{batch_owner}",
            })
            continue
        batch_new_hashes[new_hash] = ex.exercise_id

        content_changed = (
            parsed.prompt_payload != (ex.prompt_payload or {})
            or parsed.answer_key != (ex.answer_key or {})
            or parsed.explanation != (ex.explanation or "")
        )
        if not content_changed:
            unchanged_count += 1

        planned_keep.append({
            "stt": stt,
            "ex": ex,
            "parsed": parsed,
            "old_status": ex.review_status,
            "old_hash": ex.content_hash,
            "new_hash": new_hash,
            "content_changed": content_changed,
            "diff": {
                "stt": stt,
                "exercise_id": eid_raw,
                "type": ex.exercise_type,
                "prompt_changed": parsed.prompt_payload != (ex.prompt_payload or {}),
                "key_changed": parsed.answer_key != (ex.answer_key or {}),
                "explanation_changed": parsed.explanation != (ex.explanation or ""),
            },
        })

    blocked_atomic = bool(refused) and not skip_refused
    applied_keep = 0
    applied_reject = 0
    audit_entries: list[dict] = []

    if not dry_run and not blocked_atomic:
        now = datetime.now(timezone.utc)
        for item in planned_keep:
            ex: Exercise = item["ex"]
            parsed: ParsedContent = item["parsed"]
            ex.prompt_payload = parsed.prompt_payload
            ex.answer_key = parsed.answer_key
            ex.explanation = parsed.explanation
            ex.content_hash = item["new_hash"]
            ex.review_status = "approved"
            ex.reviewer = reviewer
            ex.reviewed_at = now
            applied_keep += 1
            audit_entries.append({
                "timestamp": now.isoformat(),
                "exercise_id": str(ex.exercise_id),
                "stt": item["stt"],
                "decision": "Giữ",
                "old_status": item["old_status"],
                "new_status": "approved",
                "old_hash": item["old_hash"],
                "new_hash": item["new_hash"],
                "content_changed": item["content_changed"],
                "reviewer": reviewer,
            })

        for item in planned_reject:
            ex = item["ex"]
            ex.review_status = "rejected_by_human"
            ex.reviewer = reviewer
            ex.reviewed_at = now
            applied_reject += 1
            audit_entries.append({
                "timestamp": now.isoformat(),
                "exercise_id": str(ex.exercise_id),
                "stt": item["stt"],
                "decision": "Bỏ",
                "old_status": item["old_status"],
                "new_status": "rejected_by_human",
                "old_hash": item["old_hash"],
                "new_hash": item["old_hash"],
                "content_changed": False,
                "reviewer": reviewer,
            })

        session.commit()

        if audit_log_path is not None:
            audit_log_path.parent.mkdir(parents=True, exist_ok=True)
            with audit_log_path.open("a", encoding="utf-8") as fh:
                for entry in audit_entries:
                    fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

    keep_by_type = Counter(item["ex"].exercise_type for item in planned_keep)
    refused_by_type = Counter(r["type"] for r in refused)
    reject_by_type = Counter(item["ex"].exercise_type for item in planned_reject)

    return {
        "dry_run": dry_run,
        "skip_refused": skip_refused,
        "blocked_atomic": blocked_atomic,
        "total_xlsx_rows": len(rows),
        "planned_approve": len(planned_keep),
        "planned_approve_with_content_change": sum(1 for i in planned_keep if i["content_changed"]),
        "planned_approve_unchanged_content": unchanged_count,
        "planned_reject": len(planned_reject),
        "refused_count": len(refused),
        "skipped_ineligible_count": len(skipped_ineligible),
        "applied_approve": applied_keep,
        "applied_reject": applied_reject,
        "approve_by_type": dict(sorted(keep_by_type.items())),
        "reject_by_type": dict(sorted(reject_by_type.items())),
        "refused_by_type": dict(sorted(refused_by_type.items())),
        "refused_details": refused,
        "skipped_ineligible": skipped_ineligible[:20],
        "changed_diffs_sample": [i["diff"] for i in planned_keep if i["content_changed"]][:15],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Đồng bộ nội dung đã rà soát từ BAI_TAP_DA_DUYET.xlsx vào DB.")
    parser.add_argument("--xlsx", type=Path, required=True, help="Đường dẫn file BAI_TAP_DA_DUYET.xlsx")
    parser.add_argument("--apply", action="store_true", help="Ghi thật vào DB (mặc định là --dry-run, không ghi).")
    parser.add_argument("--skip-refused", action="store_true", help="Bỏ qua các dòng refuse và chỉ ghi dòng hợp lệ.")
    parser.add_argument("--reviewer", type=str, default=DEFAULT_REVIEWER)
    parser.add_argument("--audit-log", type=Path, default=None, help="Đường dẫn file JSONL ghi log audit khi --apply.")
    args = parser.parse_args()

    rows = load_xlsx_rows(args.xlsx)
    SessionLocal = get_sessionmaker()
    with SessionLocal() as db:
        summary = apply_reviewed_rows(
            db,
            rows,
            dry_run=not args.apply,
            skip_refused=args.skip_refused,
            reviewer=args.reviewer,
            audit_log_path=args.audit_log,
        )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if args.apply and summary["blocked_atomic"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
