"""Tuần 13 – Lượt 7: tên tác giả từng câu Tatoeba → data/extended/tatoeba_attribution.json (điều kiện ghi công CC BY 2.0 FR).

  python scripts/build_tatoeba_attribution.py --raw <đường_dẫn>/vie-eng.zip

Chỉ đọc file zip có sẵn (không tự tải) và chỉ nhận đúng bản có sha256 ghi ở data/extended/MANIFEST.json. Sau đăng ký – sản phẩm.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
import zipfile
from pathlib import Path

import review_common as rc

MANIFEST = rc.ROOT / "data" / "extended" / "MANIFEST.json"
DEFAULT_OUT = rc.ROOT / "data" / "extended" / "tatoeba_attribution.json"
LICENSE_URL = "https://creativecommons.org/licenses/by/2.0/fr/"
_LINE = re.compile(r"CC-BY 2\.0 \(France\) Attribution: tatoeba\.org #(\d+) \((.+?)\) & #(\d+) \((.+?)\)\s*$")


class AttributionError(ValueError):
    pass


def parse_raw(text: str) -> dict[tuple[str, str], tuple[str, str, str, str]]:
    """(câu Anh, câu Việt) → (mã câu Anh, tác giả Anh, mã câu Việt, tác giả Việt). Dòng lạ → lỗi (không bỏ qua âm thầm)."""
    out: dict[tuple[str, str], tuple[str, str, str, str]] = {}
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split("\t")
        m = _LINE.match(parts[2]) if len(parts) == 3 else None
        if m is None:
            raise AttributionError(f"Dòng {n} không đúng dạng ghi công")
        out.setdefault((parts[0].strip(), parts[1].strip()), m.groups())
    return out


def build(items: list[dict], raw: dict) -> dict:
    rows, missing = [], []
    for t in items:
        got = raw.get((t["en"].strip(), t["vi"].strip()))
        if got is None:
            missing.append(t["id"])
        else:
            rows.append({"id": t["id"], "en_sentence_id": got[0], "en_author": got[1], "vi_sentence_id": got[2], "vi_author": got[3]})
    if missing:
        raise AttributionError(f"{len(missing)} câu không tìm thấy tác giả, ví dụ {missing[:5]}")
    return {"name": "Ghi công câu Tatoeba EN–VI", "license": "CC BY 2.0 FR", "license_url": LICENSE_URL,
            "source": "https://tatoeba.org qua https://www.manythings.org/anki/",
            "sentence_url": "https://tatoeba.org/sentences/show/<mã câu>",
            "changes_vi": "Đã lọc câu, gán mức A1–B1; một phần được dùng để sinh bài tập (xáo trộn từ, khoét từ, thêm dạng rút gọn).",
            "count": len(rows), "authors": sorted({r[k] for r in rows for k in ("en_author", "vi_author")}, key=str.casefold), "items": rows}


def check_sha(blob: bytes, manifest: dict) -> None:
    want = next(s["raw_sha256"] for s in manifest["sources"] if s["name"].startswith("Tatoeba"))
    got = hashlib.sha256(blob).hexdigest()
    if got != want:
        raise AttributionError(f"sha256 file zip khác MANIFEST ({got[:12]}… ≠ {want[:12]}…): không phải bản đã dùng để lọc câu")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    try:
        check_sha(args.raw.read_bytes(), rc.read_json(MANIFEST))
        with zipfile.ZipFile(args.raw) as zf:
            raw = parse_raw(zf.read("vie.txt").decode("utf-8"))
        result = build(rc.read_json(rc.TATOEBA)["items"], raw)
    except AttributionError as e:
        print(f"DỪNG: {e}", file=sys.stderr)
        return 1
    print(f"{result['count']} câu, {len(result['authors'])} tác giả. sha256={rc.write_json(args.out, result)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
