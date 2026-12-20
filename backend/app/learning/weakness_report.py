"""Tuần 13 – Lượt 2 (C1, C3 — sau đăng ký, sản phẩm, KHÔNG thuộc thí nghiệm):
Báo cáo điểm yếu (Điểm cần luyện) + Bài học nhỏ từ lỗi.

Hàm thuần: KHÔNG DB, KHÔNG HTTP, KHÔNG LLM, tất định 100%.
Taxonomy lỗi (`languages/en.yaml`) đang ở trạng thái CHƯA DUYỆT → mọi nhãn lỗi và nhóm hiển thị đều gắn "gợi ý".
An toàn trẻ em: không dùng chữ "sai", "kém", "yếu" trực tiếp với nhóm tuổi `child` (dùng "cần luyện thêm").
"""
from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache

from app.core.config import PROJECT_ROOT
from app.core.languages import ErrorType, get_language_config
from app.learning.display_names import lesson_names
from app.learning.error_hints import get_visible_error_hint
from app.learning.lesson_cards import build_quick_lesson_card

WINDOW_DAYS = 14
MIN_REPEAT_COUNT_14D = 2
WEAK_LESSON_MASTERY = 0.50
STRENGTH_MIN_MASTERY = 0.70
STRENGTH_MAX_ERRORS_14D = 1
MIN_EVENTS_FOR_TREND = 3
MAX_WEAKNESSES_ADULT = 5
MAX_WEAKNESSES_CHILD = 3
MAX_STRENGTHS = 2

NEW_LEARNER_MESSAGE_VI = "Mình chưa có đủ dữ liệu, hãy làm vài bài nhé"
TAXONOMY_UNREVIEWED_NOTE = "Nhãn gợi ý, danh mục lỗi chưa duyệt."

# 5 nhóm hiển thị cho 18 mã lỗi chuyên biệt (mã `other` không tính vào nhóm).
# Ghi rõ: phân nhóm gợi ý, taxonomy chưa duyệt.
ERROR_GROUPS_SPEC: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "articles_nouns",
        "Mạo từ và danh từ",
        ("article", "plural_countable", "pronoun_possessive", "quantity_degree"),
    ),
    (
        "verbs",
        "Động từ",
        (
            "subject_verb_agreement",
            "tense_form",
            "missing_be_auxiliary",
            "modal_verb",
            "verb_pattern",
            "future_form",
            "passive",
            "conditional",
        ),
    ),
    (
        "sentence_structure",
        "Cấu trúc câu",
        ("word_order", "linking_clause", "comparison"),
    ),
    (
        "preposition_lexical",
        "Giới từ và chọn từ",
        ("preposition", "word_choice_literal"),
    ),
    (
        "spelling",
        "Chính tả",
        ("spelling_capitalization",),
    ),
)

CODE_TO_GROUP: dict[str, tuple[str, str]] = {
    code: (gid, gname)
    for gid, gname, codes in ERROR_GROUPS_SPEC
    for code in codes
}

# Cặp ví dụ thứ 2 dự phòng tất định (gợi ý, chưa duyệt) khi bài học trong corpus không có Common mistake riêng
# hoặc với 2 mã chưa gắn bài ngữ pháp (`spelling_capitalization`, `word_choice_literal`).
SECOND_EXAMPLES: dict[str, tuple[str, str]] = {
    "article": ("I ate a apple.", "I ate an apple."),
    "plural_countable": ("There are three child.", "There are three children."),
    "subject_verb_agreement": ("She like English.", "She likes English."),
    "tense_form": ("Did you went home?", "Did you go home?"),
    "missing_be_auxiliary": ("Where you live?", "Where do you live?"),
    "preposition": ("We meet at Monday.", "We meet on Monday."),
    "word_order": ("She speaks very well English.", "She speaks English very well."),
    "comparison": ("This bag is heavyer than mine.", "This bag is heavier than mine."),
    "pronoun_possessive": ("Me and Minh are friends.", "Minh and I are friends."),
    "modal_verb": ("He musts go now.", "He must go now."),
    "conditional": ("If she study hard, she passes.", "If she studies hard, she will pass."),
    "passive": ("English speaks in many countries.", "English is spoken in many countries."),
    "verb_pattern": ("We decided going early.", "We decided to go early."),
    "linking_clause": ("The book who I bought is good.", "The book that I bought is good."),
    "quantity_degree": ("There is two cats here.", "There are two cats here."),
    "future_form": ("Look at the sky! It will raining.", "Look at the sky! It is going to rain."),
    "spelling_capitalization": ("we study english on monday.", "We study English on Monday."),
    "word_choice_literal": ("I very like music.", "I really like music."),
}

_CORPUS_MISTAKE_RE = re.compile(
    r"Common mistake:\s*([^.?!]+[.?!]?)\s*Correct:\s*([^.?!]+[.?!]?)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class MasteryRowInput:
    document_id: str
    mastery: float
    title: str = ""


@dataclass(frozen=True)
class ErrorEventInput:
    error_type: str
    created_at: datetime
    document_id: str | None = None


@dataclass(frozen=True)
class WeaknessItem:
    error_code: str
    name_vi: str
    group_id: str
    group_name_vi: str
    label_tag: str  # luôn là "gợi ý"
    status_vi: str
    reason_vi: str
    count_14d: int
    related_mastery: float | None  # 0..1 nếu người học đã có mastery bài liên quan
    progress_percent: int  # 0..100 hiển thị thanh dịu (mức vững hiện tại)
    related_lesson_ids: tuple[str, ...]
    primary_lesson_id: str | None
    practice_path: str
    minilesson_path: str

    def to_dict(self) -> dict:
        return {
            "error_code": self.error_code,
            "name_vi": self.name_vi,
            "group_id": self.group_id,
            "group_name_vi": self.group_name_vi,
            "label_tag": self.label_tag,
            "status_vi": self.status_vi,
            "reason_vi": self.reason_vi,
            "count_14d": self.count_14d,
            "related_mastery": round(self.related_mastery, 4) if self.related_mastery is not None else None,
            "progress_percent": self.progress_percent,
            "related_lesson_ids": list(self.related_lesson_ids),
            "primary_lesson_id": self.primary_lesson_id,
            "practice_path": self.practice_path,
            "minilesson_path": self.minilesson_path,
        }


@dataclass(frozen=True)
class StrengthItem:
    document_id: str
    title: str
    mastery: float
    reason_vi: str

    def to_dict(self) -> dict:
        return {
            "document_id": self.document_id,
            "title": self.title,
            "mastery": round(self.mastery, 4),
            "reason_vi": self.reason_vi,
        }


@dataclass(frozen=True)
class RadarAxis:
    group_id: str
    group_name_vi: str
    label_tag: str
    score: float | None  # 0..100 hoặc None khi chưa có dữ liệu (TUYỆT ĐỐI không điền 0)
    covered_lessons: int
    total_lessons: int

    def to_dict(self) -> dict:
        return {
            "group_id": self.group_id,
            "group_name_vi": self.group_name_vi,
            "label_tag": self.label_tag,
            "score": self.score,
            "covered_lessons": self.covered_lessons,
            "total_lessons": self.total_lessons,
        }


@dataclass(frozen=True)
class TrendComparison:
    status: str  # "improving" | "steady" | "needs_attention" | "insufficient_data"
    label_vi: str  # "tiến bộ" | "giữ nguyên" | "cần chú ý" | "chưa đủ dữ liệu"
    recent_14d_events: int
    previous_14d_events: int

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "label_vi": self.label_vi,
            "recent_14d_events": self.recent_14d_events,
            "previous_14d_events": self.previous_14d_events,
        }


@dataclass(frozen=True)
class WeaknessReport:
    age_group: str
    level_code: str
    is_empty: bool
    empty_message_vi: str | None
    taxonomy_note: str
    weaknesses: tuple[WeaknessItem, ...]
    strengths: tuple[StrengthItem, ...]
    trend_14d: TrendComparison
    radar_axes: tuple[RadarAxis, ...]

    def to_dict(self) -> dict:
        return {
            "age_group": self.age_group,
            "level_code": self.level_code,
            "is_empty": self.is_empty,
            "empty_message_vi": self.empty_message_vi,
            "taxonomy_note": self.taxonomy_note,
            "weaknesses": [w.to_dict() for w in self.weaknesses],
            "strengths": [s.to_dict() for s in self.strengths],
            "trend_14d": self.trend_14d.to_dict(),
            "radar_axes": [a.to_dict() for a in self.radar_axes],
        }


def _age_group_of(profile: object | None) -> str:
    age = str(getattr(profile, "age_group", "") or "") if profile is not None else ""
    return age if age in ("child", "teen", "adult") else "adult"


def _level_of(profile: object | None) -> str:
    lvl = str(getattr(profile, "current_level_code", "") or "") if profile is not None else ""
    return lvl if lvl in ("A1", "A2", "B1") else "A1"


def _coerce_mastery_row(row: object) -> MasteryRowInput | None:
    if isinstance(row, MasteryRowInput):
        doc_id, m, title = row.document_id, float(row.mastery), row.title
    elif isinstance(row, Mapping):
        doc_id = str(row.get("document_id") or "")
        m = float(row.get("mastery", 0.0))
        title = str(row.get("title") or "")
    else:
        doc_id = str(getattr(row, "document_id", "") or "")
        m = float(getattr(row, "mastery", 0.0))
        title = str(getattr(row, "title", "") or "")
    if not doc_id:
        return None
    clamped = max(0.0, min(1.0, m))
    return MasteryRowInput(document_id=doc_id, mastery=clamped, title=title)


def _coerce_error_event(ev: object) -> ErrorEventInput | None:
    if isinstance(ev, ErrorEventInput):
        return ev
    if isinstance(ev, Mapping):
        code = str(ev.get("error_type") or "")
        ts = ev.get("created_at")
        doc = ev.get("document_id")
    else:
        code = str(getattr(ev, "error_type", "") or "")
        ts = getattr(ev, "created_at", None)
        doc = getattr(ev, "document_id", None)
    if not code or not isinstance(ts, datetime):
        return None
    return ErrorEventInput(error_type=code, created_at=ts, document_id=str(doc) if doc else None)


def _compute_trend_14d(events: Sequence[ErrorEventInput], now: datetime, valid_codes: set[str]) -> TrendComparison:
    recent = 0
    previous = 0
    for ev in events:
        if ev.error_type not in valid_codes:
            continue
        age_days = (now - ev.created_at).total_seconds() / 86400.0
        if 0.0 <= age_days <= WINDOW_DAYS:
            recent += 1
        elif WINDOW_DAYS < age_days <= WINDOW_DAYS * 2:
            previous += 1
    if recent < MIN_EVENTS_FOR_TREND or previous < MIN_EVENTS_FOR_TREND:
        return TrendComparison("insufficient_data", "chưa đủ dữ liệu", recent, previous)
    if recent < previous:
        return TrendComparison("improving", "tiến bộ", recent, previous)
    if recent == previous:
        return TrendComparison("steady", "giữ nguyên", recent, previous)
    return TrendComparison("needs_attention", "cần chú ý", recent, previous)


def build_weakness_report(
    profile: object | None,
    mastery_rows: Iterable[object],
    error_events: Iterable[object],
    now: datetime,
    *,
    taxonomy: Sequence[ErrorType] | None = None,
    lesson_titles: Mapping[str, str] | None = None,
) -> WeaknessReport:
    """Dựng báo cáo điểm cần luyện tất định từ dữ liệu sẵn có (0 DB, 0 HTTP, 0 LLM)."""
    age = _age_group_of(profile)
    level = _level_of(profile)
    tax = tuple(taxonomy) if taxonomy is not None else get_language_config("en").error_taxonomy
    titles = (
        dict(lesson_titles)
        if lesson_titles is not None
        else lesson_names("en")
    )
    valid_codes = {t.id for t in tax}
    groupable_codes = set(CODE_TO_GROUP.keys()) & (valid_codes - {"other"})

    m_rows = [c for r in (mastery_rows or ()) if (c := _coerce_mastery_row(r)) is not None]
    mastery_by_doc: dict[str, float] = {}
    title_by_doc: dict[str, str] = dict(titles)
    for r in m_rows:
        mastery_by_doc[r.document_id] = r.mastery
        if r.title:
            title_by_doc[r.document_id] = r.title

    e_rows = [c for ev in (error_events or ()) if (c := _coerce_error_event(ev)) is not None]
    valid_events = [ev for ev in e_rows if ev.error_type in valid_codes]

    trend = _compute_trend_14d(valid_events, now, valid_codes)

    # Biểu đồ 5 trục (0..100) = trung bình mastery bài liên quan mỗi nhóm; thiếu dữ liệu -> None (không điền 0).
    tax_by_id = {t.id: t for t in tax}
    axes: list[RadarAxis] = []
    for gid, gname, codes in ERROR_GROUPS_SPEC:
        group_docs: list[str] = []
        for code in codes:
            t = tax_by_id.get(code)
            if t is None:
                continue
            for d in t.topics:
                if d not in group_docs:
                    group_docs.append(d)
        present_vals = [mastery_by_doc[d] for d in group_docs if d in mastery_by_doc]
        score = round((sum(present_vals) / len(present_vals)) * 100.0, 1) if present_vals else None
        axes.append(
            RadarAxis(
                group_id=gid,
                group_name_vi=gname,
                label_tag="gợi ý",
                score=score,
                covered_lessons=len(present_vals),
                total_lessons=len(group_docs),
            )
        )

    # Người mới hoàn toàn: chưa có mastery và chưa có sự kiện lỗi hợp lệ
    if not mastery_by_doc and not valid_events:
        return WeaknessReport(
            age_group=age,
            level_code=level,
            is_empty=True,
            empty_message_vi=NEW_LEARNER_MESSAGE_VI,
            taxonomy_note=TAXONOMY_UNREVIEWED_NOTE,
            weaknesses=(),
            strengths=(),
            trend_14d=trend,
            radar_axes=tuple(axes),
        )

    # Đếm lỗi trong 14 ngày gần nhất theo mã lỗi và theo bài học
    counts_14d: dict[str, int] = {}
    doc_errors_14d: dict[str, int] = {}
    for ev in valid_events:
        age_days = (now - ev.created_at).total_seconds() / 86400.0
        if 0.0 <= age_days <= WINDOW_DAYS:
            counts_14d[ev.error_type] = counts_14d.get(ev.error_type, 0) + 1
            if ev.document_id:
                doc_errors_14d[ev.document_id] = doc_errors_14d.get(ev.document_id, 0) + 1

    # Xét các mã lỗi thuộc 5 nhóm (bỏ `other`): lặp >= 2 lần trong 14 ngày HOẶC mastery bài liên quan < 0.5
    candidates: list[tuple[tuple, WeaknessItem]] = []
    for t in tax:
        if t.id == "other" or t.id not in groupable_codes:
            continue
        gid, gname = CODE_TO_GROUP[t.id]
        c14 = counts_14d.get(t.id, 0)
        rel_pairs = [(d, mastery_by_doc[d]) for d in t.topics if d in mastery_by_doc]
        rel_pairs.sort(key=lambda pair: (round(pair[1], 6), pair[0]))
        min_mastery = rel_pairs[0][1] if rel_pairs else None

        by_repeat = c14 >= MIN_REPEAT_COUNT_14D
        by_mastery = min_mastery is not None and min_mastery < WEAK_LESSON_MASTERY
        if not (by_repeat or by_mastery):
            continue

        ordered_lessons = tuple(
            [d for d, _ in rel_pairs] + [d for d in t.topics if d not in mastery_by_doc]
        )
        primary_doc = ordered_lessons[0] if ordered_lessons else None

        if min_mastery is not None:
            prog_pct = max(8, min(100, round(min_mastery * 100)))
        else:
            # Chưa có mastery bài ngữ pháp nhưng gặp lỗi lặp lại -> mức khởi đầu dịu dựa theo số lần gặp
            prog_pct = max(15, 70 - min(c14, 5) * 10)

        if age == "child":
            status_vi = "Cần luyện thêm"
            if by_repeat and by_mastery:
                reason_vi = f"Cần luyện thêm · gặp {c14} lần trong 14 ngày (mức nắm bài {round(min_mastery * 100)}%)"
            elif by_repeat:
                reason_vi = f"Cần luyện thêm · gặp {c14} lần trong 14 ngày"
            else:
                reason_vi = f"Cần luyện thêm · mức nắm bài {round(min_mastery * 100)}%"
        else:
            status_vi = "Ưu tiên luyện thêm" if (c14 >= 3 or (min_mastery is not None and min_mastery < 0.30)) else "Cần luyện thêm"
            if by_repeat and by_mastery:
                reason_vi = f"Gặp {c14} lần trong 14 ngày · mức nắm bài {round(min_mastery * 100)}%"
            elif by_repeat:
                reason_vi = f"Gặp {c14} lần trong 14 ngày"
            else:
                reason_vi = f"Mức nắm bài {round(min_mastery * 100)}% (dưới 50%)"

        # Điểm mức độ ưu tiên (lớn hơn xếp trước): cả 2 tiêu chí -> số lần gặp -> độ thiếu mastery -> tên mã ổn định
        mastery_gap = round(1.0 - (min_mastery if min_mastery is not None else 0.5), 6)
        sort_key = (
            -(1 if (by_repeat and by_mastery) else 0),
            -c14,
            -mastery_gap,
            t.id,
        )
        candidates.append(
            (
                sort_key,
                WeaknessItem(
                    error_code=t.id,
                    name_vi=t.name_vi,
                    group_id=gid,
                    group_name_vi=gname,
                    label_tag="gợi ý",
                    status_vi=status_vi,
                    reason_vi=reason_vi,
                    count_14d=c14,
                    related_mastery=min_mastery,
                    progress_percent=prog_pct,
                    related_lesson_ids=ordered_lessons,
                    primary_lesson_id=primary_doc,
                    practice_path=f"/practice?error={t.id}&size=5",
                    minilesson_path=f"/api/v1/learn/error-minilesson?error={t.id}",
                ),
            )
        )

    candidates.sort(key=lambda item: item[0])
    max_weak = MAX_WEAKNESSES_CHILD if age == "child" else MAX_WEAKNESSES_ADULT
    weaknesses = tuple(item for _, item in candidates[:max_weak])

    # Điểm mạnh: tối đa 2 bài có mastery >= 0.70 và ít lỗi liên quan trong 14 ngày (<= 1)
    doc_to_codes: dict[str, list[str]] = {}
    for t in tax:
        for d in t.topics:
            doc_to_codes.setdefault(d, []).append(t.id)

    strong_candidates: list[tuple[tuple, StrengthItem]] = []
    for doc_id, m_val in mastery_by_doc.items():
        if m_val < STRENGTH_MIN_MASTERY:
            continue
        linked_err_count = doc_errors_14d.get(doc_id, 0) + sum(
            counts_14d.get(c, 0) for c in doc_to_codes.get(doc_id, ())
        )
        if linked_err_count > STRENGTH_MAX_ERRORS_14D:
            continue
        t_name = title_by_doc.get(doc_id, doc_id)
        pct = round(m_val * 100)
        reason_s = (
            f"Nắm vững {pct}%, không vấp trong 14 ngày"
            if linked_err_count == 0
            else f"Nắm vững {pct}%, rất ít nhầm trong 14 ngày"
        )
        strong_candidates.append(
            (
                (-round(m_val, 6), linked_err_count, doc_id),
                StrengthItem(document_id=doc_id, title=t_name, mastery=m_val, reason_vi=reason_s),
            )
        )
    strong_candidates.sort(key=lambda item: item[0])
    strengths = tuple(item for _, item in strong_candidates[:MAX_STRENGTHS])

    return WeaknessReport(
        age_group=age,
        level_code=level,
        is_empty=False,
        empty_message_vi=None,
        taxonomy_note=TAXONOMY_UNREVIEWED_NOTE,
        weaknesses=weaknesses,
        strengths=strengths,
        trend_14d=trend,
        radar_axes=tuple(axes),
    )


@lru_cache(maxsize=2)
def _corpus_common_mistakes() -> dict[str, tuple[str, str]]:
    path = PROJECT_ROOT / "data" / "processed" / "grammar_lessons_v1.json"
    if not path.is_file():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    items = raw.get("lessons", raw.get("items", [])) if isinstance(raw, dict) else raw
    out: dict[str, tuple[str, str]] = {}
    for doc in items:
        if not isinstance(doc, dict) or not doc.get("document_id"):
            continue
        m = _CORPUS_MISTAKE_RE.search(str(doc.get("content") or ""))
        if m:
            w, r = m.group(1).strip(), m.group(2).strip()
            if w and r and w.casefold() != r.casefold():
                out[str(doc["document_id"])] = (w, r)
    return out


def build_error_minilesson(error_code: str, *, lang: str = "en", age_group: str = "adult") -> dict | None:
    """C3: Bài học nhỏ từ lỗi (0 LLM, tất định), tái dùng lesson_cards + error_hints + error_taxonomy.

    Mã lạ hoặc `other` -> trả None để tầng API trả 404 sạch, không lộ chi tiết nội bộ.
    """
    code = str(error_code or "").strip()
    if not code or code == "other":
        return None
    config = get_language_config(lang)
    tax_entry = next((t for t in config.error_taxonomy if t.id == code), None)
    if tax_entry is None:
        return None

    hint = get_visible_error_hint(code)  # None = gợi ý chưa duyệt
    primary_lesson = tax_entry.topics[0] if tax_entry.topics else None
    card = build_quick_lesson_card(primary_lesson, lang=lang) if primary_lesson else None

    # Quy tắc ngắn bằng tiếng Việt (từ error_hints + thẻ học nhanh, không dùng chữ sai/kém/yếu với trẻ em)
    lesson_summary_en = str(card["explanation_vi"]) if card and card.get("explanation_vi") else ""
    # Gợi ý chưa duyệt → dùng giải thích của thẻ học nhanh (chỉ bản nháp đã duyệt hoặc corpus đã duyệt).
    rule_vi = f"{hint.explain_vi} {hint.hint_l2_vi}".strip() if hint else lesson_summary_en
    tip_vi = hint.hint_l1_vi if hint else ""

    # 2 ví dụ "chưa đúng -> đúng" từ taxonomy + bài học corpus/bản dự phòng (gắn nhãn "gợi ý")
    pairs: list[dict[str, str]] = []
    if tax_entry.example_wrong and tax_entry.example_right and tax_entry.example_wrong != "-":
        pairs.append({"wrong": tax_entry.example_wrong, "right": tax_entry.example_right, "label_tag": "gợi ý"})

    corpus_mistakes = _corpus_common_mistakes()
    for doc_id in tax_entry.topics:
        pair = corpus_mistakes.get(doc_id)
        if pair and all(p["wrong"].casefold() != pair[0].casefold() for p in pairs):
            pairs.append({"wrong": pair[0], "right": pair[1], "label_tag": "gợi ý"})
            if len(pairs) >= 2:
                break

    if len(pairs) < 2 and code in SECOND_EXAMPLES:
        fb_w, fb_r = SECOND_EXAMPLES[code]
        if all(p["wrong"].casefold() != fb_w.casefold() for p in pairs):
            pairs.append({"wrong": fb_w, "right": fb_r, "label_tag": "gợi ý"})

    gid, gname = CODE_TO_GROUP.get(code, ("other", "Nhóm khác"))
    return {
        "error_code": code,
        "title_vi": tax_entry.name_vi,
        "group_id": gid,
        "group_name_vi": gname,
        "label_tag": "gợi ý",
        "taxonomy_note": TAXONOMY_UNREVIEWED_NOTE,
        "age_group": age_group if age_group in ("child", "teen", "adult") else "adult",
        "rule_vi": rule_vi,
        "lesson_card": {
            "lesson_id": card["lesson_id"],
            "title": card["title"],
            "level": card["level"],
            "explanation": lesson_summary_en,
        }
        if card
        else None,
        "tip_vi": tip_vi,
        "examples": pairs[:2],
        "practice_path": f"/practice?error={code}&size=5",
    }
