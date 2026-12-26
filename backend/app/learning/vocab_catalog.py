"""Danh mục từ vựng (hàm thuần, 0 DB, 0 LLM): bộ chủ đề, từ thông dụng, từ chức năng không dạy bằng thẻ.

Với mỗi người học, một từ chỉ có MỘT nghĩa và MỘT tiến độ dù nằm trong nhiều bộ (xem `for_audience`). Nghĩa lấy theo thứ tự: bản đã duyệt trước, rồi
`vocab_topics_v1.json`, rồi `vocab_glosses_vi.json`.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from app.core.config import PROJECT_ROOT
from app.learning.dictation import CHILD_UNSAFE_WORDS

VOCAB_TOPICS_PATH = PROJECT_ROOT / "data" / "extended" / "vocab_topics_v1.json"
COMMON_SET_SIZE = 50
MINE_SET_ID = "mine"

# Từ chức năng (the, of, and…) học qua ngữ pháp và câu mẫu: không ghép nghĩa 1–1 được nên không làm thẻ từ / câu hỏi.
_FUNCTION_POS = frozenset({"det", "conj", "pron", "prep"})
_FUNCTION_WORDS = frozenset({
    "be", "will", "would", "can", "could", "may", "might", "shall", "should", "must", "ought", "not", "so", "then", "there",
    "than", "as", "a", "an", "the", "to", "of", "and", "or", "if", "that", "which", "who", "whom", "whose", "what", "how",
    "when", "where", "why", "too", "also", "just", "even", "no", "yes",
})


def is_function_word(word: str, pos: str | None = None) -> bool:
    return word in _FUNCTION_WORDS or (pos or "") in _FUNCTION_POS


@lru_cache(maxsize=2)
def load_topic_data(path: Path = VOCAB_TOPICS_PATH) -> tuple[dict[str, dict], list[dict]]:
    """(từ → mục từ, danh sách bộ). Thiếu hoặc hỏng file → rỗng, phần còn lại của trang vẫn chạy."""
    if not path.is_file():
        return {}, []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        # Từ giáo viên LOẠI thì không hiện ở đâu cả, kể cả khi bật xem nội dung chưa duyệt.
        words = {str(w["word"]).lower(): w for w in raw["words"] if w.get("review_status") != "rejected"}
        return words, [{**s, "words": [w for w in s["words"] if w in words]} for s in raw["sets"]]
    except (OSError, ValueError, TypeError, KeyError):
        return {}, []


def for_audience(words: dict[str, dict], sets: list[dict], *, child: bool) -> tuple[dict[str, dict], list[dict]]:
    """Danh mục theo nhóm tuổi. Từ có bản riêng cho bé (khoá `kids`) thì bé thấy bản đó, người khác thấy bản chính.

    `kids.split` = hai bản khác hẳn nghĩa ("book": quyển sách / đặt trước): từ đó chỉ nằm trong bộ hợp nhóm tuổi của người học,
    để nghĩa trong bộ, thẻ ôn và câu hỏi luôn là một. Từ hoặc câu ví dụ không hợp trẻ em ("blood") thì bé không thấy.
    """
    split = {w for w, e in words.items() if (e.get("kids") or {}).get("split")}
    other = "topic" if child else "kids"
    if child:
        words = {w: {**e, **e["kids"]} if e.get("kids") else e for w, e in words.items()}
        words = {w: e for w, e in words.items()
                 if not set(re.findall("[a-z]+", f"{w} {e.get('example_en', '')}".lower())) & CHILD_UNSAFE_WORDS}
    return words, [{**s, "words": [w for w in s["words"] if w in words and not (s["kind"] == other and w in split)]} for s in sets]


def resolve_entry(word: str, topics: dict[str, dict], glosses: dict[str, dict]) -> dict | None:
    """Mục từ dùng để hiển thị: bản đã duyệt thắng; chưa bản nào duyệt thì ưu tiên bộ chủ đề."""
    found = [e for e in (topics.get(word), glosses.get(word)) if e]
    return next((e for e in found if e.get("review_status") == "approved"), found[0] if found else None)


def common_sets(glosses: dict[str, dict]) -> list[dict]:
    """Từ thông dụng theo NGSL, chia bộ 50 từ theo tần suất, bỏ từ chức năng."""
    words = [w for w, g in sorted(glosses.items(), key=lambda kv: (kv[1].get("ngsl_rank") or 99_999, kv[0]))
             if not is_function_word(w, g.get("pos"))]
    return [
        {"id": f"common-{n}", "title_vi": f"Từ thông dụng {n}", "icon": "common", "kind": "common", "words": words[i:i + COMMON_SET_SIZE]}
        for n, i in enumerate(range(0, len(words), COMMON_SET_SIZE), start=1)
    ]
