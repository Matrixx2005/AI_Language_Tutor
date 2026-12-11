"""Tuần 13 – Lượt 6 (sau đăng ký – sản phẩm, không thuộc thí nghiệm): phần dùng chung cho lint và gói duyệt dữ liệu.

Hàm thuần + đọc/ghi file; 0 LLM, 0 mạng, 0 DB. Mọi lần ghi đi qua `write_json`/`ensure_writable`: TỪ CHỐI ghi vào đường dẫn đóng băng.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(ROOT / "backend"))

LABEL = "sau đăng ký – sản phẩm, không thuộc thí nghiệm"
SEED = 20261211
LEVELS = ("A1", "A2", "B1")
REVIEW_DIR = ROOT / "data" / "review"
PACK_DIR = ROOT / "docs" / "tuan-13" / "review"
CORPUS = ROOT / "data" / "processed" / "grammar_lessons_v1.json"
PLACEMENT = ROOT / "data" / "evaluation" / "placement_v1.json"
QUERIES_V1 = ROOT / "data" / "evaluation" / "rag_queries_v1.json"
QUERIES_V2 = ROOT / "data" / "evaluation" / "rag_queries_v2.json"
SPLIT_V1 = ROOT / "data" / "evaluation" / "split_manifest.json"
SPLIT_V2 = ROOT / "data" / "evaluation" / "split_manifest_v2.json"
GRADING = ROOT / "data" / "evaluation" / "grading_v1.json"
TATOEBA = ROOT / "data" / "extended" / "tatoeba_en_vi.json"
NGSL = ROOT / "data" / "extended" / "ngsl_1_2.json"
FROZEN_DIRS = ("experiments", "data/evaluation", "data/processed", "languages", "backend/alembic", "backend/app/retrieval")


class FrozenPathError(RuntimeError):
    """Cố ghi vào đường dẫn đóng băng."""


def ensure_writable(path: Path, *, root: Path = ROOT) -> Path:
    resolved = Path(path).resolve()
    for d in FROZEN_DIRS:
        if resolved.is_relative_to((root / d).resolve()):
            raise FrozenPathError(f"TỪ CHỐI ghi vào đường dẫn đóng băng: {path}")
    return Path(path)


def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def json_bytes(data) -> bytes:
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def write_json(path: Path, data) -> str:
    """Ghi JSON (LF) và trả sha256 của file."""
    ensure_writable(path)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    blob = json_bytes(data)
    Path(path).write_bytes(blob)
    return hashlib.sha256(blob).hexdigest()


def sha256_text(path: Path) -> str:
    """sha256 của file văn bản sau khi chuẩn hóa CRLF → LF (ổn định giữa các lần checkout trên Windows)."""
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def rank_key(seed: int, *parts: str) -> str:
    """Khóa sắp thứ tự "ngẫu nhiên" nhưng tất định theo seed."""
    return hashlib.sha256(":".join((str(seed), *parts)).encode("utf-8")).hexdigest()


# ---------- câu tiếng Anh / tiếng Việt ----------

VI_CHARS = set("ăâđêôơưàáạảãằắặẳẵầấậẩẫèéẹẻẽềếệểễìíịỉĩòóọỏõồốộổỗờớợởỡùúụủũừứựửữỳýỵỷỹ")
WORD_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
# Từ viết hoa được phép giữa câu (cùng danh sách với scripts/build_extended_corpus.py: I, ngày, tháng, English, Vietnamese).
ALLOWED_CAPS = frozenset("""I I'm I've I'll I'd English Vietnamese Monday Tuesday Wednesday Thursday Friday Saturday Sunday
January February March April May June July August September October November December""".split())
FIRST_NAMES = frozenset("""tom mary john sami layla ken dan bob alice jane jack bill mike kate ann anna peter paul david sarah lisa
mark jim joe sam ben tim alex max chris nick steve george henry frank fred harry tony carl eric greg jeff kevin larry scott brian
bruce betty carol diane donna emily helen janet jenny julie karen kelly laura linda maria nancy paula sally susan wendy boston
tokyo paris london america japan france australia china germany italy spain russia canada england europe asia vietnam hanoi
christmas japanese french german american british chinese spanish russian italian""".split())
# Không phù hợp trẻ em — danh sách do Claude soạn, CHƯA DUYỆT. Khớp trọn từ; thà loại nhầm còn hơn bỏ sót.
NOT_FOR_KIDS_EN = frozenset("""kill kills killed killing killer murder murdered dead die dies died dying death suicide gun guns weapon
bomb drug drugs cocaine heroin sex sexual sexy porn naked nude beer wine alcohol drunk drink-driving whiskey vodka bar pub gamble
gambling casino cigarette cigarettes smoke smokes smoked smoking stupid idiot idiots fool foolish dumb damn hell fuck shit bitch ass
bastard prostitute rape blood bloody knife knives shoot shot prison jail divorce divorced kiss kissed kissing lover lovers boyfriend
girlfriend pregnant abortion marry married marriage affair hate hates hated rob robbed robbery steal steals stole stolen thief thieves
police arrest arrested criminal criminals crime terrorist terrorists kidnap kidnapped hostage war wars soldier soldiers army enemy
attack attacked fight fought fighting punch slap slapped beat poison poisoned corpse funeral grave coffin bury buried ghost devil
cancer lawyer sue court guilty bullet sword torture slave slavery underwear bra breast breasts lie liar ugly fat crazy insane mad
shut bribe cheat cheated cheating jerk scold scolded hang hanged suffer suffering hurt""".split())
NOT_FOR_KIDS_VI = frozenset("""mày tao thằng ngươi mụ giết chết đĩ ngu điên khốn máu súng rượu bia ma túy""".split()) - {"ma", "túy"}
NOT_FOR_KIDS_VI_PHRASES = ("thuốc lá", "ma túy", "tự tử", "đồ ngốc", "con điếm", "thịt chó")


def en_words(text: str) -> list[str]:
    return WORD_RE.findall(str(text or "").replace("’", "'"))


def vi_words(text: str) -> list[str]:
    return re.findall(r"[^\W\d_]+", str(text or "").casefold())


def has_vi_diacritics(text: str) -> bool:
    return any(ch in VI_CHARS for ch in str(text or "").casefold())


def has_digit(text: str) -> bool:
    return any(ch.isdigit() for ch in str(text or ""))


def proper_names(en: str) -> list[str]:
    """Từ có vẻ là tên riêng: viết hoa ở giữa câu (trừ ALLOWED_CAPS) hoặc có trong FIRST_NAMES ở bất kỳ vị trí nào."""
    out = []
    for i, w in enumerate(en_words(en)):
        base = w.split("'")[0]
        if base.lower() in FIRST_NAMES and w not in ALLOWED_CAPS and w[0].isupper():
            out.append(w)
        elif i > 0 and w[0].isupper() and w not in ALLOWED_CAPS and not _after_sentence_end(en, w):
            out.append(w)
    return out


def _after_sentence_end(en: str, word: str) -> bool:
    return re.search(r"[.!?]\s+" + re.escape(word) + r"\b", en.replace("’", "'")) is not None


def kids_blocked(en: str, vi: str) -> list[str]:
    bad = [w for w in (x.lower() for x in en_words(en)) if w in NOT_FOR_KIDS_EN]
    bad += [w for w in vi_words(vi) if w in NOT_FOR_KIDS_VI]
    bad += [p for p in NOT_FOR_KIDS_VI_PHRASES if p in str(vi).casefold()]
    return bad


def squash(text: str) -> str:
    """Chuẩn hóa để so trùng: chữ thường, bỏ dấu câu, gộp khoảng trắng."""
    return " ".join(re.findall(r"[\w']+", str(text or "").casefold().replace("’", "'")))


def load_corpus(path: Path = CORPUS) -> list[dict]:
    return read_json(path)


def corpus_pending(lessons: list[dict]) -> list[dict]:
    """Bài chưa người duyệt: trạng thái chỉ nằm trong chuỗi `source` của corpus đóng băng."""
    return [x for x in lessons if "pending human review" in x["source"]]
