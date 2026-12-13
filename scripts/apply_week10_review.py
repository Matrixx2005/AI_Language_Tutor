"""Áp kết quả duyệt thủ công của phiếu Tuần 10 (docs/tuan-10/*_REVIEW.md) vào data/extended. MẶC ĐỊNH CHỈ XEM (dry-run).

  python scripts/apply_week10_review.py            # dry-run: in số lượng, KHÔNG ghi gì
  python scripts/apply_week10_review.py --write    # ghi thật (chỉ khi phiếu không có lỗi nào)

Quy tắc:
- Chỉ mục được đánh `[x] ĐẠT` mới đổi thành review_status="approved". Mục chưa đánh dấu, `SỬA`, `LOẠI` giữ nguyên.
  Không có "duyệt tất cả"; mục đã approved từ trước giữ nguyên.
- Gói bài (PACKS_REVIEW.md): chỉ duyệt gói vừa `[x] ĐẠT` vừa `[x]` ở cột "Đã đọc toàn văn".
- Phiếu có BẤT KỲ lỗi nào (ID lạ, nội dung phiếu khác dữ liệu, đánh nhiều lựa chọn, `[x]` không ghi lựa chọn…) → in hết lỗi,
  KHÔNG ghi phần nào.
- Khi ghi: giữ nguyên định dạng file (thụt lề 2, dấu xuống dòng cuối), cập nhật sha256 trong data/extended/MANIFEST.json.

Sau đăng ký – sản phẩm, không thuộc thí nghiệm. 0 LLM, 0 mạng, 0 DB. Không đọc .env.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import review_common as rc  # noqa: E402

DOCS_DIR = ROOT / "docs" / "tuan-10"
DATA_DIR = ROOT / "data" / "extended"
CHOICES = ("ĐẠT", "SỬA", "LOẠI")
APPROVED_LABEL = "Đã duyệt"
_BOX = re.compile(r"\[([ xX✓✔])\]\s*(ĐẠT|SỬA|LOẠI)?")


class ReviewSheetError(ValueError):
    def __init__(self, errors: list[str]):
        super().__init__(f"{len(errors)} lỗi trong phiếu duyệt")
        self.errors = errors


# ---------- đọc phiếu ----------

def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _plain(cell: str) -> str:
    return cell.strip().strip("`").strip()


def parse_table(text: str) -> list[dict[str, str]]:
    """Bảng markdown đầu tiên có cột "#": trả danh sách dòng (tên cột → ô). Bỏ qua mọi đoạn văn ngoài bảng."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("| # |") and i + 1 < len(lines) and set(lines[i + 1].replace("|", "").strip()) <= set("-: "):
            header = _cells(line)
            rows = []
            for row in lines[i + 2:]:
                if not row.startswith("|"):
                    break
                cells = _cells(row)
                if len(cells) != len(header):
                    raise ReviewSheetError([f"dòng bảng sai số cột ({len(cells)} ≠ {len(header)}): {row[:80]}"])
                rows.append(dict(zip(header, cells)))
            return rows
    return []


def parse_decision(cell: str) -> str | None:
    """`[x] ĐẠT / [ ] SỬA / [ ] LOẠI` → "ĐẠT"; chưa đánh dấu → None. Đánh nhiều ô hoặc `[x]` không kèm lựa chọn → lỗi."""
    checked = [(m.group(2) or "") for m in _BOX.finditer(cell) if m.group(1).strip()]
    if not checked:
        return None
    if any(c not in CHOICES for c in checked):
        raise ValueError(f"ô quyết định có [x] không kèm ĐẠT/SỬA/LOẠI: {cell!r}")
    if len(checked) > 1:
        raise ValueError(f"đánh dấu nhiều lựa chọn: {cell!r}")
    return checked[0]


def parse_check(cell: str) -> bool:
    """Ô tích đơn (`[x]`): True nếu đã tích."""
    m = _BOX.search(cell)
    return bool(m and m.group(1).strip())


# ---------- đối chiếu với dữ liệu ----------

@dataclass
class KindPlan:
    kind: str
    doc: str
    data_files: list[str]
    sheet_rows: int = 0
    decisions: Counter = field(default_factory=Counter)
    to_approve: list[str] = field(default_factory=list)
    already_approved: list[str] = field(default_factory=list)
    not_fully_read: list[str] = field(default_factory=list)
    total_items: int = 0
    approved_before: int = 0


@dataclass
class Plan:
    kinds: list[KindPlan]
    errors: list[str]


def _read(path: Path) -> tuple[dict, bool]:
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    return json.loads(raw), raw.endswith(b"\n")


def _collect(kp: KindPlan, rows, errors, *, key_col, lookup, check_row, read_col=None) -> None:
    seen: dict[str, str | None] = {}
    for n, row in enumerate(rows, 1):
        kp.sheet_rows += 1
        key = _plain(row.get(key_col, ""))
        where = f"{kp.doc} dòng #{row.get('#', n)} ({key or '?'})"
        try:
            decision = parse_decision(row.get("Quyết định", ""))
        except ValueError as exc:
            errors.append(f"{where}: {exc}")
            continue
        if key in seen and seen[key] != decision:
            errors.append(f"{where}: mục lặp lại với quyết định khác")
            continue
        seen[key] = decision
        item = lookup(key)
        if item is None:
            errors.append(f"{where}: không có trong dữ liệu")
            continue
        problem = check_row(row, item)
        if problem:
            errors.append(f"{where}: phiếu khác dữ liệu hiện tại ({problem}) — xuất lại phiếu trước khi duyệt")
            continue
        kp.decisions[decision or "chưa đánh dấu"] += 1
        if decision != "ĐẠT":
            continue
        if read_col and not parse_check(row.get(read_col, "")):
            kp.not_fully_read.append(key)
            continue
        (kp.already_approved if item.get("review_status") == "approved" else kp.to_approve).append(key)


def build_plan(docs_dir: Path = DOCS_DIR, data_dir: Path = DATA_DIR) -> Plan:
    errors: list[str] = []
    kinds: list[KindPlan] = []

    def rows_of(name: str) -> list[dict[str, str]]:
        path = docs_dir / name
        if not path.exists():
            errors.append(f"thiếu phiếu {path}")
            return []
        try:
            return parse_table(path.read_text(encoding="utf-8"))
        except ReviewSheetError as exc:
            errors.extend(f"{name}: {e}" for e in exc.errors)
            return []

    # Chép chính tả (Tatoeba)
    tat, _ = _read(data_dir / "tatoeba_en_vi.json")
    by_id = {x["id"]: x for x in tat["items"]}
    kp = KindPlan("chép chính tả", "DICTATION_REVIEW.md", ["tatoeba_en_vi.json"],
                  total_items=len(by_id), approved_before=sum(x.get("review_status") == "approved" for x in by_id.values()))
    _collect(kp, rows_of(kp.doc), errors, key_col="ID", lookup=by_id.get,
             check_row=lambda r, it: None if (r.get("Câu tiếng Anh", "") == it["en"].strip() and r.get("Bản dịch tiếng Việt", "") == it["vi"].strip())
             else "câu tiếng Anh/bản dịch")
    kinds.append(kp)

    # Từ vựng (nghĩa tiếng Việt NGSL)
    gl, _ = _read(data_dir / "vocab_glosses_vi.json")
    by_word = {x["word"]: x for x in gl["items"]}
    kp = KindPlan("từ mới", "VOCAB_REVIEW.md", ["vocab_glosses_vi.json"],
                  total_items=len(by_word), approved_before=sum(x.get("review_status") == "approved" for x in by_word.values()))
    _collect(kp, rows_of(kp.doc), errors, key_col="Từ", lookup=by_word.get,
             check_row=lambda r, it: None if r.get("Nghĩa tiếng Việt", "") == str(it.get("meaning_vi", "")).strip() else "nghĩa tiếng Việt")
    kinds.append(kp)

    # Gói bài: chỉ gói đã đọc toàn văn
    packs = {p.stem: _read(p)[0] for p in sorted((data_dir / "packs").glob("*.json"))}
    kp = KindPlan("gói bài", "PACKS_REVIEW.md", [f"packs/{k}.json" for k in packs],
                  total_items=len(packs), approved_before=sum(p.get("review_status") == "approved" for p in packs.values()))
    _collect(kp, rows_of(kp.doc), errors, key_col="ID", lookup=packs.get,
             check_row=lambda r, it: None if r.get("Tiêu đề", "") == str(it.get("title", "")).strip() else "tiêu đề",
             read_col="Đã đọc toàn văn")
    kinds.append(kp)
    return Plan(kinds, errors)


# ---------- ghi ----------

def _approve(item: dict, today: str, doc: str) -> None:
    item["review_status"] = "approved"
    if "label" in item:
        item["label"] = APPROVED_LABEL
    item["reviewed_at"] = today
    item["review_source"] = f"docs/tuan-10/{doc}"


def _write(path: Path, data: dict, trailing_newline: bool) -> str:
    rc.ensure_writable(path)
    blob = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8") + (b"\n" if trailing_newline else b"")
    path.write_bytes(blob)
    return hashlib.sha256(blob).hexdigest()


def apply_plan(plan: Plan, data_dir: Path = DATA_DIR, *, today: str | None = None) -> dict[str, str]:
    """Ghi các mục cần duyệt. Trả {đường dẫn tương đối data/extended: sha256 mới}. Không ghi nếu phiếu có lỗi."""
    if plan.errors:
        raise ReviewSheetError(plan.errors)
    today = today or date.today().isoformat()
    written: dict[str, str] = {}
    dictation, vocab, packs = plan.kinds
    for kp, name, key in ((dictation, "tatoeba_en_vi.json", "id"), (vocab, "vocab_glosses_vi.json", "word")):
        if not kp.to_approve:
            continue
        path = data_dir / name
        data, nl = _read(path)
        want = set(kp.to_approve)
        for item in data["items"]:
            if item[key] in want:
                _approve(item, today, kp.doc)
        written[name] = _write(path, data, nl)
    for pid in packs.to_approve:
        path = data_dir / "packs" / f"{pid}.json"
        data, nl = _read(path)
        _approve(data, today, packs.doc)
        written[f"packs/{pid}.json"] = _write(path, data, nl)
    if written:
        _update_manifest(data_dir, written)
    return written


def _update_manifest(data_dir: Path, written: dict[str, str]) -> None:
    path = data_dir / "MANIFEST.json"
    if not path.exists():
        return
    manifest, nl = _read(path)
    rel = {f"data/extended/{k}": v for k, v in written.items()}
    for src in manifest.get("sources", []):
        if src.get("output_file") in rel:
            src["output_sha256"] = rel[src["output_file"]]
        for p in src.get("packs", []):
            if p.get("file") in rel:
                p["sha256"] = rel[p["file"]]
    _write(path, manifest, nl)


# ---------- in báo cáo ----------

def report(plan: Plan) -> str:
    out = []
    for kp in plan.kinds:
        d = kp.decisions
        out.append(f"[{kp.kind}] {kp.doc}: {kp.sheet_rows} dòng phiếu — ĐẠT {d['ĐẠT']}, SỬA {d['SỬA']}, LOẠI {d['LOẠI']}, "
                   f"chưa đánh dấu {d['chưa đánh dấu']}")
        out.append(f"    sẽ đổi thành approved: {len(kp.to_approve)}  (đã approved sẵn: {len(kp.already_approved)})")
        if kp.not_fully_read:
            out.append(f"    ĐẠT nhưng CHƯA đánh dấu đã đọc toàn văn → KHÔNG duyệt: {', '.join(kp.not_fully_read)}")
        out.append(f"    dữ liệu: {kp.total_items} mục, approved {kp.approved_before} → {kp.approved_before + len(kp.to_approve)}")
    if plan.errors:
        out.append(f"LỖI ({len(plan.errors)}) — sẽ KHÔNG ghi gì:")
        out.extend(f"  - {e}" for e in plan.errors)
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Áp phiếu duyệt Tuần 10 vào data/extended (mặc định dry-run).")
    parser.add_argument("--write", action="store_true", help="Ghi thật. Không có cờ này thì chỉ in số lượng (dry-run).")
    parser.add_argument("--dry-run", action="store_true", help="Chỉ in số lượng (mặc định).")
    parser.add_argument("--docs-dir", type=Path, default=DOCS_DIR)
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    args = parser.parse_args(argv)
    if args.write and args.dry_run:
        parser.error("--write và --dry-run không dùng cùng nhau")
    plan = build_plan(args.docs_dir, args.data_dir)
    print(report(plan))
    if plan.errors:
        return 2
    if not args.write:
        print("DRY-RUN: chưa ghi gì. Thêm --write để ghi.")
        return 0
    written = apply_plan(plan, args.data_dir)
    print("Đã ghi: " + (", ".join(sorted(written)) if written else "không có mục nào cần đổi"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
