"""Tuần 9 (Phần B — B1–B3): tải, lọc, gán mức CEFR (bằng NGSL 1.2) và xuất kho mở rộng vào `data/extended/`.

- Tách biệt HOÀN TOÀN khỏi corpus đóng băng Tuần 7 (`data/processed/grammar_lessons_v1.json`).
- Nguồn:
  1. NGSL 1.2 (CC BY-SA 4.0): https://www.newgeneralservicelist.com/s/NGSL_12_stats.csv
  2. Tatoeba EN–VI (CC BY 2.0 FR, xuất qua ManyThings): https://www.manythings.org/anki/vie-eng.zip
- Mọi câu được gắn `review_status: "unreviewed"` và xuất 60 câu mẫu có hạt giống vào `docs/tuan-09/EXTENDED_REVIEW.md`.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import random
import re
import sys
import urllib.request
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.languages import get_language_config

NGSL_URL = "https://www.newgeneralservicelist.com/s/NGSL_12_stats.csv"
TATOEBA_URL = "https://www.manythings.org/anki/vie-eng.zip"
EXTENDED_DIR = ROOT / "data" / "extended"
FROZEN_CORPUS = ROOT / "data" / "processed" / "grammar_lessons_v1.json"
REVIEW_MD = ROOT / "docs" / "tuan-09" / "EXTENDED_REVIEW.md"
SAMPLE_SEED = 20261201

_WORD_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
_ALLOWED_CAPS = frozenset({
    "I", "I'm", "I've", "I'll", "I'd",
    "English", "Vietnamese",
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
    "January", "February", "March", "April", "May", "June", "July", "August",
    "September", "October", "November", "December",
})
_COMMON_FIRST_NAMES = frozenset({
    "tom", "mary", "john", "sami", "layla", "ken", "dan", "bob", "alice", "jane",
    "jack", "bill", "mike", "kate", "ann", "anna", "peter", "paul", "david", "sarah",
    "lisa", "mark", "jim", "joe", "sam", "ben", "tim", "alex", "max", "chris", "nick",
    "steve", "george", "henry", "frank", "fred", "harry", "tony", "carl", "eric",
    "greg", "jeff", "kevin", "larry", "scott", "brian", "bruce", "betty", "carol",
    "diane", "donna", "emily", "helen", "janet", "jenny", "julie", "karen", "kelly",
    "laura", "linda", "maria", "nancy", "paula", "sally", "susan", "wendy", "boston",
    "tokyo", "paris", "london", "america", "japan", "france", "australia", "china",
})
_EXTRA_BLOCKED = frozenset({
    "kill", "killed", "killing", "murder", "dead", "die", "died", "death", "suicide",
    "gun", "weapon", "bomb", "drug", "drugs", "cocaine", "heroin", "sex", "sexual",
    "porn", "naked", "nude", "beer", "wine", "alcohol", "drunk", "whiskey", "vodka",
    "gamble", "casino", "cigarette", "cigarettes", "smoke", "smoking", "stupid",
    "idiot", "damn", "hell", "fuck", "shit", "bitch", "prostitute", "rape", "blood",
    "knife", "shoot", "shot", "prison", "jail", "divorce", "divorced", "kiss",
    "kissed", "lover", "boyfriend", "girlfriend", "pregnant", "abortion", "marry",
    "married", "hate", "hated", "robbed", "stole", "thief", "police", "arrested",
})


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _download(url: str) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "*/*",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def parse_ngsl_csv(csv_bytes: bytes) -> dict[str, int]:
    """Đọc bảng NGSL 1.2 CSV → `{lemma_lower: rank (1..N)}`."""
    text = csv_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.reader(io.StringIO(text))
    ranks: dict[str, int] = {}
    rank = 0
    for row in reader:
        if not row:
            continue
        lemma = row[0].strip().lower()
        if not lemma or lemma in ("lemma", "word", "headword"):
            continue
        if not re.fullmatch(r"[a-z][a-z'-]*", lemma):
            continue
        if lemma not in ranks:
            rank += 1
            ranks[lemma] = rank
    return ranks


def _simple_lemma(word: str) -> str:
    w = word.lower()
    if "'" in w:
        w = w.split("'", 1)[0]
    for suf in ("ies", "ing", "ed", "es", "s"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            if suf == "ies":
                return w[:-3] + "y"
            return w[: -len(suf)]
    return w


def is_clean_tatoeba_pair(en: str, vi: str, blocked_words: frozenset[str]) -> bool:
    """Lọc câu Tatoeba Anh–Việt: 4–14 từ, có tiếng Việt, bỏ tên riêng và nội dung nhạy cảm."""
    en_s = en.strip()
    vi_s = vi.strip()
    if not en_s or not vi_s or len(vi_s) < 3:
        return False
    if any(ch in en_s for ch in ('"', "“", "”", "(", ")", "[", "]", "/", ";", ":")):
        return False
    words = _WORD_RE.findall(en_s)
    if not (4 <= len(words) <= 14):
        return False
    lower_words = [w.lower() for w in words]
    if any(w in blocked_words for w in lower_words):
        return False
    # Bỏ câu chứa tên riêng: từ đầu là tên phổ biến Tatoeba hoặc từ đứng sau vị trí 0 viết hoa (trừ _ALLOWED_CAPS)
    if lower_words[0] in _COMMON_FIRST_NAMES:
        return False
    for w in words[1:]:
        if w[0].isupper() and w not in _ALLOWED_CAPS:
            return False
    return True


def assign_cefr_level(en: str, ngsl_ranks: dict[str, int]) -> str:
    """Gán mức A1–B1 tất định cho câu tiếng Anh dựa trên tỉ lệ từ thuộc NGSL 1.2 + độ dài câu."""
    words = _WORD_RE.findall(en)
    if not words:
        return "B1"
    n = len(words)
    in_1000 = 0
    in_2000 = 0
    for w in words:
        lw = w.lower()
        rank = ngsl_ranks.get(lw) or ngsl_ranks.get(_simple_lemma(lw))
        if rank is not None:
            if rank <= 1000:
                in_1000 += 1
            if rank <= 2000:
                in_2000 += 1
    ratio_1000 = in_1000 / n
    ratio_2000 = in_2000 / n
    if n <= 8 and ratio_1000 >= 0.85:
        return "A1"
    if n <= 11 and ratio_2000 >= 0.75:
        return "A2"
    return "B1"


def write_review_markdown(items: list[dict], seed: int = SAMPLE_SEED) -> None:
    rng = random.Random(seed)
    by_level = {"A1": [], "A2": [], "B1": []}
    for it in items:
        by_level.setdefault(it["level"], []).append(it)
    sample: list[dict] = []
    for lv in ("A1", "A2", "B1"):
        pool = list(by_level[lv])
        rng.shuffle(pool)
        sample.extend(pool[:20])

    lines = [
        "# Duyệt mẫu kho mở rộng Tatoeba Anh–Việt (Tuần 9 — B3)",
        "",
        f"- **Tổng số câu sau lọc:** {len(items)} (tất cả đang ở trạng thái `unreviewed` — chưa người duyệt).",
        f"- **Mẫu ngẫu nhiên có hạt giống:** `seed={seed}` ({len(sample)} câu: tối đa 20 câu mỗi mức A1/A2/B1).",
        "- **Hướng dẫn chủ dự án:** đánh dấu `Đạt` / `Loại` / `Sửa mức` ở cột **Duyệt** trước khi bỏ nhãn `chưa duyệt`.",
        "",
        "| # | ID | Mức (NGSL) | Câu tiếng Anh | Bản dịch tiếng Việt | Duyệt |",
        "|---|---|---|---|---|---|",
    ]
    for idx, it in enumerate(sample, start=1):
        en_esc = it["en"].replace("|", "\\|")
        vi_esc = it["vi"].replace("|", "\\|")
        lines.append(f"| {idx} | `{it['id']}` | {it['level']} | {en_esc} | {vi_esc} | [ ] |")
    REVIEW_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    EXTENDED_DIR.mkdir(parents=True, exist_ok=True)
    cfg = get_language_config("en")
    blocked = frozenset(cfg.exercises.blocked_keywords if cfg.exercises else ()) | _EXTRA_BLOCKED

    print("1) Đang tải NGSL 1.2 CSV...")
    ngsl_bytes = _download(NGSL_URL)
    ngsl_ranks = parse_ngsl_csv(ngsl_bytes)
    print(f"   NGSL 1.2: {len(ngsl_ranks)} từ, {len(ngsl_bytes)} bytes")

    print("2) Đang tải Tatoeba EN–VI (vie-eng.zip)...")
    tat_zip_bytes = _download(TATOEBA_URL)
    print(f"   Tatoeba zip: {len(tat_zip_bytes)} bytes")

    items: list[dict] = []
    seen_en: set[str] = set()
    with zipfile.ZipFile(io.BytesIO(tat_zip_bytes)) as zf:
        txt_name = next((n for n in zf.namelist() if n.endswith(".txt") and not Path(n).name.startswith("_")), None)
        if not txt_name:
            raise RuntimeError("Không thấy file .txt trong vie-eng.zip")
        raw_lines = zf.read(txt_name).decode("utf-8", errors="replace").splitlines()
        for idx, line in enumerate(raw_lines, start=1):
            parts = line.split("\t")
            if len(parts) < 2:
                continue
            en, vi = parts[0].strip(), parts[1].strip()
            key = en.lower()
            if key in seen_en:
                continue
            if not is_clean_tatoeba_pair(en, vi, blocked):
                continue
            seen_en.add(key)
            level = assign_cefr_level(en, ngsl_ranks)
            items.append({
                "id": f"tatoeba-{idx}",
                "en": en,
                "vi": vi,
                "level": level,
                "source": "Tatoeba",
                "review_status": "unreviewed",
            })

    dist = dict(Counter(it["level"] for it in items))
    print(f"   Tatoeba sau lọc: {len(items)} câu | Phân bố mức: {dist}")

    ngsl_out = {
        "name": "NGSL 1.2",
        "license": "CC BY-SA 4.0",
        "source_url": NGSL_URL,
        "count": len(ngsl_ranks),
        "ranks": ngsl_ranks,
    }
    tatoeba_out = {
        "name": "Tatoeba EN-VI (filtered)",
        "license": "CC BY 2.0 FR",
        "source_url": TATOEBA_URL,
        "review_status": "unreviewed",
        "count": len(items),
        "level_distribution": dist,
        "items": items,
    }
    ngsl_json_bytes = json.dumps(ngsl_out, ensure_ascii=False, indent=2).encode("utf-8")
    tat_json_bytes = json.dumps(tatoeba_out, ensure_ascii=False, indent=2).encode("utf-8")
    (EXTENDED_DIR / "ngsl_1_2.json").write_bytes(ngsl_json_bytes)
    (EXTENDED_DIR / "tatoeba_en_vi.json").write_bytes(tat_json_bytes)

    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "extended_corpus_license": "CC BY-SA 4.0 (tách riêng khỏi mã nguồn MIT trong LICENSE)",
        "frozen_corpus_sha256": sha256_bytes(FROZEN_CORPUS.read_bytes()) if FROZEN_CORPUS.is_file() else None,
        "sources": [
            {
                "name": "NGSL 1.2",
                "url": NGSL_URL,
                "license": "CC BY-SA 4.0",
                "raw_bytes": len(ngsl_bytes),
                "raw_sha256": sha256_bytes(ngsl_bytes),
                "output_file": "data/extended/ngsl_1_2.json",
                "output_sha256": sha256_bytes(ngsl_json_bytes),
                "word_count": len(ngsl_ranks),
            },
            {
                "name": "Tatoeba EN-VI (via ManyThings Anki export, no audio)",
                "url": TATOEBA_URL,
                "license": "CC BY 2.0 FR",
                "raw_bytes": len(tat_zip_bytes),
                "raw_sha256": sha256_bytes(tat_zip_bytes),
                "output_file": "data/extended/tatoeba_en_vi.json",
                "output_sha256": sha256_bytes(tat_json_bytes),
                "filtered_pair_count": len(items),
                "level_distribution": dist,
                "review_status": "unreviewed",
            },
        ],
    }
    (EXTENDED_DIR / "MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_review_markdown(items)
    print(f"3) Đã ghi MANIFEST.json và {REVIEW_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
