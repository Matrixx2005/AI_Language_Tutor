"""Tuần 9 (B1–B4 & A3): đọc kho mở rộng trong `data/extended/` tách biệt hoàn toàn khỏi corpus đóng băng Tuần 7.

- Nếu `data/extended/` chưa có dữ liệu (chưa tải), mọi hàm trả kết quả rỗng một cách an toàn.
- Không bao giờ sửa `data/processed/grammar_lessons_v1.json`.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.core.config import PROJECT_ROOT

EXTENDED_DIR = PROJECT_ROOT / "data" / "extended"
NGSL_PATH = EXTENDED_DIR / "ngsl_1_2.json"
TATOEBA_PATH = EXTENDED_DIR / "tatoeba_en_vi.json"
_WORD_RE = re.compile(r"[a-zA-Z]+(?:'[a-zA-Z]+)?")


@dataclass(frozen=True)
class TatoebaPair:
    pair_id: str
    en: str
    vi: str
    level: str
    source: str = "Tatoeba"
    review_status: str = "unreviewed"


@dataclass(frozen=True)
class VocabSupport:
    target_word: str | None
    ngsl_rank: int | None
    ngsl_band: str | None
    examples: tuple[TatoebaPair, ...]


@lru_cache(maxsize=4)
def load_ngsl(path: Path = NGSL_PATH) -> dict[str, int]:
    """Trả map `{lemma_lowercase: rank}` (1..2800). Chưa có file → `{}`."""
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict) and "ranks" in raw and isinstance(raw["ranks"], dict):
            return {str(k).lower(): int(v) for k, v in raw["ranks"].items()}
        if isinstance(raw, dict):
            return {str(k).lower(): int(v) for k, v in raw.items() if isinstance(v, int)}
    except (OSError, ValueError, TypeError):
        return {}
    return {}


@lru_cache(maxsize=4)
def load_tatoeba(path: Path = TATOEBA_PATH) -> tuple[TatoebaPair, ...]:
    """Nạp các cặp câu Anh–Việt đã lọc từ Tatoeba. Chưa có file → `()`."""
    if not path.is_file():
        return ()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        items = raw.get("items", raw) if isinstance(raw, dict) else raw
        if not isinstance(items, list):
            return ()
        return tuple(
            TatoebaPair(
                pair_id=str(it.get("id", idx)),
                en=str(it["en"]),
                vi=str(it["vi"]),
                level=str(it.get("level", "A2")),
                source="Tatoeba",
                review_status=str(it.get("review_status", "unreviewed")),
            )
            for idx, it in enumerate(items, start=1)
            if isinstance(it, dict) and it.get("en") and it.get("vi")
        )
    except (OSError, ValueError, TypeError, KeyError):
        return ()


def ngsl_band_for_rank(rank: int | None) -> str | None:
    if rank is None:
        return None
    if rank <= 1000:
        return "NGSL top 1000 (cơ bản A1–A2)"
    if rank <= 2000:
        return "NGSL 1001–2000 (thông dụng A2–B1)"
    return "NGSL 2001–2800 (mở rộng B1)"


def extract_target_word(query: str) -> str | None:
    """Rút 1 từ tiếng Anh chính từ câu hỏi từ vựng (bỏ các từ hỏi phổ biến)."""
    skip = {
        "what", "does", "mean", "meaning", "word", "vocab", "vocabulary", "how",
        "use", "in", "english", "example", "examples", "of", "the", "a", "an",
        "is", "are", "for", "to", "with", "about", "define", "explain",
    }
    words = [w.lower() for w in _WORD_RE.findall(query)]
    candidates = [w for w in words if w not in skip and len(w) >= 2]
    return candidates[0] if candidates else (words[0] if words else None)


def lookup_vocab_support(
    query: str,
    *,
    max_examples: int = 3,
    ngsl_path: Path = NGSL_PATH,
    tatoeba_path: Path = TATOEBA_PATH,
) -> VocabSupport:
    """Tra mức NGSL và ví dụ Tatoeba đã lọc cho chế độ `vocab` (A3)."""
    target = extract_target_word(query)
    if not target:
        return VocabSupport(None, None, None, ())
    ngsl = load_ngsl(ngsl_path)
    rank = ngsl.get(target)
    band = ngsl_band_for_rank(rank)
    pairs = load_tatoeba(tatoeba_path)
    pattern = re.compile(rf"\b{re.escape(target)}(?:s|es|ed|ing)?\b", re.IGNORECASE)
    matched: list[TatoebaPair] = []
    for pair in pairs:
        if pattern.search(pair.en):
            matched.append(pair)
            if len(matched) >= max_examples:
                break
    return VocabSupport(target_word=target, ngsl_rank=rank, ngsl_band=band, examples=tuple(matched))


def format_vocab_data_block(support: VocabSupport) -> str:
    """Đóng gói dữ liệu NGSL + Tatoeba vào khối DỮ LIỆU phân cách để gửi kèm prompt `vocab`."""
    if not support.target_word or (support.ngsl_rank is None and not support.examples):
        return ""
    lines = ["\n<<<DU_LIEU_TU_VUNG>>>"]
    lines.append(f"Tu muc tieu: {support.target_word}")
    if support.ngsl_rank is not None:
        lines.append(f"Muc NGSL 1.2: hang {support.ngsl_rank} ({support.ngsl_band})")
    for ex in support.examples:
        en_clean = ex.en.replace("<<<", "").replace(">>>", "")
        vi_clean = ex.vi.replace("<<<", "").replace(">>>", "")
        lines.append(f"- {en_clean} ({vi_clean}) [Tatoeba, {ex.level}, {ex.review_status}]")
    lines.append("<<<HET_DU_LIEU_TU_VUNG>>>")
    return "\n".join(lines)
