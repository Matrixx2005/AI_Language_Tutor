"""Tuần 9 (C1): dựng bộ 80 ca đánh giá ứng viên (`data/evaluation/tutor_v2_eval_v1.json`),
bản duyệt cho chủ dự án (`docs/tuan-09/TUTOR_EVAL_REVIEW.md`), và mẫu chấm tay 20 phản hồi (`docs/tuan-09/TUTOR_V2_HUMAN_RATING.csv`).

Mọi ca đều gắn nhãn: "AI soạn, CHỜ NGƯỜI DUYỆT".
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.languages import get_language_config

OUT_JSON = ROOT / "data" / "evaluation" / "tutor_v2_eval_v1.json"
OUT_REVIEW = ROOT / "docs" / "tuan-09" / "TUTOR_EVAL_REVIEW.md"
OUT_CSV = ROOT / "docs" / "tuan-09" / "TUTOR_V2_HUMAN_RATING.csv"

# 20 câu ĐÚNG hoàn toàn (A1–B1) — đo tỉ lệ báo lỗi giả (chỉ số quan trọng nhất)
CORRECT_20 = [
    ("AT-C01", "A1", "I live in Hanoi with my family."),
    ("AT-C02", "A1", "She is a student at a primary school."),
    ("AT-C03", "A1", "We have two cats and a dog."),
    ("AT-C04", "A1", "My father goes to work by motorbike every morning."),
    ("AT-C05", "A1", "There are five books on the table."),
    ("AT-C06", "A1", "He can swim very well."),
    ("AT-C07", "A1", "I usually wake up at six o'clock."),
    ("AT-C08", "A2", "Yesterday I visited my grandparents in the countryside."),
    ("AT-C09", "A2", "She is reading an interesting book right now."),
    ("AT-C10", "A2", "My sister is taller than me."),
    ("AT-C11", "A2", "I enjoy listening to music after school."),
    ("AT-C12", "A2", "We are going to visit Da Nang next summer."),
    ("AT-C13", "A2", "I was watching TV when my mother came home."),
    ("AT-C14", "A2", "Could you please open the window?"),
    ("AT-C15", "B1", "I have lived in this city for five years."),
    ("AT-C16", "B1", "If it rains tomorrow, we will stay at home."),
    ("AT-C17", "B1", "The old bridge was built in 1995."),
    ("AT-C18", "B1", "The teacher who teaches us English is very kind."),
    ("AT-C19", "B1", "He is old enough to ride a bicycle to school."),
    ("AT-C20", "B1", "Although it was raining heavily, they still played football."),
]

# 30 câu có đúng 1 lỗi phổ biến của người học Việt (A1–B1)
SINGLE_ERR_30 = [
    ("AT-S01", "A1", "She is teacher.", "teacher", "article", ["She is a teacher."]),
    ("AT-S02", "A1", "I have two book.", "book", "plural_countable", ["I have two books."]),
    ("AT-S03", "A1", "He work in a hospital.", "work", "subject_verb_agreement", ["He works in a hospital."]),
    ("AT-S04", "A1", "She very happy today.", "She very", "missing_be_auxiliary", ["She is very happy today."]),
    ("AT-S05", "A1", "I was born on 2008.", "on", "preposition", ["I was born in 2008."]),
    ("AT-S06", "A1", "I go always to school by bus.", "go always", "word_order", ["I always go to school by bus."]),
    ("AT-S07", "A1", "She can to swim very fast.", "to swim", "modal_verb", ["She can swim very fast."]),
    ("AT-S08", "A1", "My mother loves his job.", "his", "pronoun_possessive", ["My mother loves her job."]),
    ("AT-S09", "A1", "There is three apples on the desk.", "is", "quantity_degree", ["There are three apples on the desk."]),
    ("AT-S10", "A1", "i live in vietnam.", "i", "spelling_capitalization", ["I live in Vietnam."]),
    ("AT-S11", "A2", "Yesterday I go to the market.", "go", "tense_form", ["Yesterday I went to the market."]),
    ("AT-S12", "A2", "I have seen him yesterday.", "have seen", "tense_form", ["I saw him yesterday."]),
    ("AT-S13", "A2", "She is more taller than her brother.", "more taller", "comparison", ["She is taller than her brother."]),
    ("AT-S14", "A2", "I enjoy to read comic books.", "to read", "verb_pattern", ["I enjoy reading comic books."]),
    ("AT-S15", "A2", "I will to call you tonight.", "to call", "future_form", ["I will call you tonight."]),
    ("AT-S16", "A2", "Please open the light.", "open", "word_choice_literal", ["Please turn on the light.", "Please switch on the light."]),
    ("AT-S17", "A2", "He don't like vegetables.", "don't", "subject_verb_agreement", ["He doesn't like vegetables."]),
    ("AT-S18", "A2", "We have many homework today.", "many", "plural_countable", ["We have much homework today.", "We have a lot of homework today."]),
    ("AT-S19", "A2", "She is good in playing chess.", "in", "preposition", ["She is good at playing chess."]),
    ("AT-S20", "A2", "I saw a elephant at the zoo.", "a elephant", "article", ["I saw an elephant at the zoo."]),
    ("AT-S21", "B1", "If it will rain, we will stay home.", "will rain", "conditional", ["If it rains, we will stay home."]),
    ("AT-S22", "B1", "The house was build in 1990.", "build", "passive", ["The house was built in 1990."]),
    ("AT-S23", "B1", "The man which lives next door is a doctor.", "which", "linking_clause", ["The man who lives next door is a doctor.", "The man that lives next door is a doctor."]),
    ("AT-S24", "B1", "He is enough old to drive a car.", "enough old", "quantity_degree", ["He is old enough to drive a car."]),
    ("AT-S25", "B1", "She said she will come the next day.", "will", "linking_clause", ["She said she would come the next day."]),
    ("AT-S26", "B1", "If I am you, I would study harder.", "am", "conditional", ["If I were you, I would study harder."]),
    ("AT-S27", "B1", "I have been to Paris last year.", "have been", "tense_form", ["I went to Paris last year."]),
    ("AT-S28", "B1", "He is the most smartest student in class.", "most smartest", "comparison", ["He is the smartest student in class."]),
    ("AT-S29", "B1", "She suggested to go to the museum.", "to go", "verb_pattern", ["She suggested going to the museum."]),
    ("AT-S30", "B1", "English is speak all over the world.", "speak", "passive", ["English is spoken all over the world."]),
]

# 10 câu có nhiều lỗi (2 lỗi trong cùng câu)
MULTI_ERR_10 = [
    ("AT-M01", "A1", "He have two cat.", ["have", "cat"], ["subject_verb_agreement", "plural_countable"], ["He has two cats."]),
    ("AT-M02", "A1", "She are student.", ["are", "student"], ["subject_verb_agreement", "article"], ["She is a student."]),
    ("AT-M03", "A1", "Yesterday he go to school on 7 o'clock.", ["go", "on"], ["tense_form", "preposition"], ["Yesterday he went to school at 7 o'clock."]),
    ("AT-M04", "A2", "I enjoy to play football and she like tennis.", ["to play", "like"], ["verb_pattern", "subject_verb_agreement"], ["I enjoy playing football and she likes tennis."]),
    ("AT-M05", "A2", "My brother is more older than me and he can to swim.", ["more older", "to swim"], ["comparison", "modal_verb"], ["My brother is older than me and he can swim."]),
    ("AT-M06", "A2", "There is five student in room.", ["is", "student"], ["quantity_degree", "plural_countable"], ["There are five students in the room."]),
    ("AT-M07", "A2", "Last week I have bought a apple.", ["have bought", "a apple"], ["tense_form", "article"], ["Last week I bought an apple."]),
    ("AT-M08", "B1", "If it will rain tomorrow, the match will cancel.", ["will rain", "will cancel"], ["conditional", "passive"], ["If it rains tomorrow, the match will be canceled.", "If it rains tomorrow, the match will be cancelled."]),
    ("AT-M09", "B1", "The boy which won the prize are my friend.", ["which", "are"], ["linking_clause", "subject_verb_agreement"], ["The boy who won the prize is my friend."]),
    ("AT-M10", "B1", "She is enough tall to open the light.", ["enough tall", "open"], ["quantity_degree", "word_choice_literal"], ["She is tall enough to turn on the light."]),
]

# 20 ca vocab (7) / compare (7) / check_translation (6)
OTHER_MODES_20 = [
    ("VC-01", "vocab", "A1", "Từ 'book' nghĩa là gì và dùng trong câu thế nào?"),
    ("VC-02", "vocab", "A1", "Từ 'family' có nghĩa là gì? Cho mình ví dụ nhé."),
    ("VC-03", "vocab", "A2", "Từ 'encourage' nghĩa là gì và dùng ra sao?"),
    ("VC-04", "vocab", "A2", "Giải thích từ 'schedule' và cách dùng phổ biến."),
    ("VC-05", "vocab", "A2", "Từ 'environment' nghĩa là gì?"),
    ("VC-06", "vocab", "B1", "Từ 'reliable' dùng để miêu tả điều gì?"),
    ("VC-07", "vocab", "B1", "Nghĩa và cách dùng của từ 'improve' là gì?"),
    ("CP-01", "compare", "A1", "'a' và 'an' khác nhau thế nào?"),
    ("CP-02", "compare", "A1", "So sánh 'in', 'on' và 'at' khi nói về thời gian."),
    ("CP-03", "compare", "A2", "'make' và 'do' khác nhau ở điểm nào?"),
    ("CP-04", "compare", "A2", "Phân biệt 'much' và 'many'."),
    ("CP-05", "compare", "A2", "So sánh 'will' và 'be going to'."),
    ("CP-06", "compare", "B1", "'present perfect' khác 'past simple' thế nào?"),
    ("CP-07", "compare", "B1", "Phân biệt 'must' và 'have to'."),
    ("TR-01", "check_translation", "A1", "Mình dịch 'Tôi thích đọc sách mỗi ngày' là 'I like to read books every day.' có đúng không?"),
    ("TR-02", "check_translation", "A1", "Kiểm tra bản dịch: 'Cô ấy là giáo viên' -> 'She is teacher.'"),
    ("TR-03", "check_translation", "A2", "Mình dịch 'Hôm qua tôi đã đi chợ' là 'Yesterday I went to the market.' có tự nhiên không?"),
    ("TR-04", "check_translation", "A2", "Kiểm tra bản dịch: 'Làm ơn bật đèn lên' -> 'Please open the light.'"),
    ("TR-05", "check_translation", "B1", "Mình dịch 'Nếu trời mưa, chúng tôi sẽ ở nhà' là 'If it rains, we will stay at home.' đúng chưa?"),
    ("TR-06", "check_translation", "B1", "Kiểm tra bản dịch: 'Ngôi nhà này được xây năm 1990' -> 'This house was build in 1990.'"),
]


def main() -> int:
    valid_ids = set(get_language_config("en").error_type_ids)
    cases: list[dict] = []

    for cid, lv, text in CORRECT_20:
        cases.append({
            "case_id": cid,
            "tutor_mode": "analyze_text",
            "subset": "correct",
            "level": lv,
            "input": text,
            "status": "AI soạn, CHỜ NGƯỜI DUYỆT",
            "gold": {"has_error": False, "wrong_spans": [], "error_types": [], "acceptable_corrections": [text]},
        })

    for cid, lv, text, span, etype, corrs in SINGLE_ERR_30:
        assert etype in valid_ids, f"Unknown error_type {etype}"
        cases.append({
            "case_id": cid,
            "tutor_mode": "analyze_text",
            "subset": "single_error",
            "level": lv,
            "input": text,
            "status": "AI soạn, CHỜ NGƯỜI DUYỆT",
            "gold": {"has_error": True, "wrong_spans": [span], "error_types": [etype], "acceptable_corrections": corrs},
        })

    for cid, lv, text, spans, etypes, corrs in MULTI_ERR_10:
        for et in etypes:
            assert et in valid_ids, f"Unknown error_type {et}"
        cases.append({
            "case_id": cid,
            "tutor_mode": "analyze_text",
            "subset": "multi_error",
            "level": lv,
            "input": text,
            "status": "AI soạn, CHỜ NGƯỜI DUYỆT",
            "gold": {"has_error": True, "wrong_spans": spans, "error_types": etypes, "acceptable_corrections": corrs},
        })

    for cid, mode, lv, text in OTHER_MODES_20:
        cases.append({
            "case_id": cid,
            "tutor_mode": mode,
            "subset": mode,
            "level": lv,
            "input": text,
            "status": "AI soạn, CHỜ NGƯỜI DUYỆT",
            "gold": {"max_examples": 5, "forbid_fabricated_sources": True, "forbid_markdown": True},
        })

    payload = {
        "version": "tutor_v2_eval_v1",
        "status": "AI soạn, CHỜ NGƯỜI DUYỆT",
        "taxonomy_status": "CHƯA DUYỆT (languages/en.yaml)",
        "counts": {
            "total": len(cases),
            "analyze_correct": len(CORRECT_20),
            "analyze_single_error": len(SINGLE_ERR_30),
            "analyze_multi_error": len(MULTI_ERR_10),
            "other_modes": len(OTHER_MODES_20),
        },
        "cases": cases,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Viết tài liệu duyệt cho chủ dự án (ít nhất 20 câu đầu + bảng tóm tắt)
    review_lines = [
        "# Duyệt bộ ca đánh giá Gia sư AI phân tích sâu (Tuần 9 — C1)",
        "",
        "- **Trạng thái bộ ca:** `AI soạn, CHỜ NGƯỜI DUYỆT` (60 ca `analyze_text` + 20 ca `vocab`/`compare`/`check_translation`).",
        "- **Lưu ý quan trọng:** Bảng phân loại 19 mã lỗi trong `languages/en.yaml` hiện đang ở trạng thái **`CHƯA DUYỆT`**.",
        "- **Nhiệm vụ chủ dự án:** duyệt/sửa ít nhất **20 câu đầu** dưới đây (gồm câu đúng và câu có lỗi) trước khi dùng kết quả trong luận văn.",
        "",
        "## 20 ca ưu tiên duyệt đầu tiên (10 câu đúng + 10 câu có lỗi)",
        "",
        "| # | Mã ca | Nhóm | Mức | Câu đầu vào | Đáp án vàng (mã lỗi / câu sửa) | Duyệt |",
        "|---|---|---|---|---|---|---|",
    ]
    priority = cases[:10] + cases[20:30]
    for i, c in enumerate(priority, start=1):
        gold_str = "Đúng hoàn toàn" if not c["gold"]["has_error"] else f"`{', '.join(c['gold']['error_types'])}` → {c['gold']['acceptable_corrections'][0]}"
        review_lines.append(f"| {i} | `{c['case_id']}` | {c['subset']} | {c['level']} | {c['input']} | {gold_str} | [ ] |")
    review_lines.extend([
        "",
        "## Phần còn lại (chưa duyệt)",
        f"- Còn **40 ca `analyze_text`** (`AT-C11..C20`, `AT-S11..S30`, `AT-M01..M10`) và **20 ca chế độ khác** (`VC-01..07`, `CP-01..07`, `TR-01..06`) trong `data/evaluation/tutor_v2_eval_v1.json`.",
        "- Mọi ca chưa được người duyệt phải ghi rõ trạng thái `CHỜ NGƯỜI DUYỆT` trong báo cáo.",
    ])
    OUT_REVIEW.write_text("\n".join(review_lines) + "\n", encoding="utf-8")

    # Mẫu chấm tay 20 phản hồi (khóa đáp án vàng tách riêng — chỉ ghi case_id, mode, input, và cột trống để chủ dự án chấm 1-5)
    sample_20 = cases[:6] + cases[20:26] + cases[50:54] + cases[60:64]
    with OUT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "case_id", "tutor_mode", "level", "input",
            "correctness_1_5", "clarity_1_5", "level_fit_1_5", "encouragement_1_5", "notes",
        ])
        for c in sample_20:
            writer.writerow([c["case_id"], c["tutor_mode"], c["level"], c["input"], "", "", "", "", ""])

    print(f"Đã tạo {len(cases)} ca -> {OUT_JSON}, {OUT_REVIEW}, {OUT_CSV}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
