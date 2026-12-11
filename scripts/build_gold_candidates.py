"""Tuần 13 – Lượt 6 (D2): chọn câu Tatoeba làm ỨNG VIÊN bộ vàng → data/review/gold_candidates_v1.json.

  python scripts/build_gold_candidates.py            # ghi file, in bảng qua từng bước lọc
  python scripts/build_gold_candidates.py --no-write

Sau đăng ký – sản phẩm, không thuộc thí nghiệm. 0 LLM, tất định theo seed. KHÔNG có câu nào là "đã duyệt".
Cấp của câu = cấp của bài ngữ pháp khớp (quy tắc regex, XẤP XỈ — người duyệt phải xác nhận), KHÔNG lấy từ độ phổ biến từ vựng.
"""
from __future__ import annotations

import argparse
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import review_common as rc

DEFAULT_OUT = rc.REVIEW_DIR / "gold_candidates_v1.json"
MIN_WORDS, MAX_WORDS = 4, 9
MIN_NGSL = 0.90
MAX_VI_EN_RATIO = 2.2
MAX_PER_LESSON = 8
QUOTA = {"A1": 50, "A2": 50, "B1": 50}

# ---------- từ vựng ----------

_DAYS_MONTHS = """monday tuesday wednesday thursday friday saturday sunday january february march april may june july august
september october november december""".split()
_NUMBERS = """one two three four five six seven eight nine ten eleven twelve thirteen fifteen twenty thirty forty fifty hundred
thousand first second third""".split()
# Từ ngoài NGSL vẫn chấp nhận: ngày/tháng, số đếm (NGSL để riêng ở danh sách bổ sung).
SUPPLEMENT = frozenset([*_DAYS_MONTHS, *_NUMBERS, "english", "vietnamese", "o'clock", "ok", "okay", "cannot"])
_IRREGULAR = """be:am,is,are,was,were,been,being have:has,had,having do:does,did,done go:went,gone see:saw,seen come:came take:took,taken
get:got,gotten make:made give:gave,given find:found think:thought tell:told become:became,become leave:left feel:felt bring:brought
begin:began,begun keep:kept hold:held write:wrote,written stand:stood hear:heard mean:meant meet:met pay:paid sit:sat speak:spoke,spoken
lead:led grow:grew,grown lose:lost fall:fell,fallen send:sent build:built understand:understood draw:drew,drawn break:broke,broken
spend:spent rise:rose,risen drive:drove,driven buy:bought wear:wore,worn choose:chose,chosen eat:ate,eaten drink:drank,drunk
sing:sang,sung swim:swam,swum sleep:slept teach:taught catch:caught fly:flew,flown forget:forgot,forgotten know:knew,known
run:ran say:said sell:sold show:shown steal:stole,stolen throw:threw,thrown wake:woke,woken win:won ring:rang,rung hide:hid,hidden
child:children man:men woman:women person:people foot:feet tooth:teeth life:lives wife:wives good:better,best bad:worse,worst
lie:lay ride:rode,ridden shine:shone blow:blew,blown i:me,my,mine,myself you:your,yours,yourself he:him,his,himself
she:her,hers,herself it:its,itself we:us,our,ours,ourselves they:them,their,theirs,themselves this:these that:those a:an"""
LEMMA = {form: base for part in _IRREGULAR.split() for base, forms in [part.split(":")] for form in forms.split(",")}
_CONTRACTIONS = {"can't": "can not", "won't": "will not", "shan't": "shall not", "let's": "let us", "i'm": "i am"}
_SUFFIXES = (("n't", " not"), ("'re", " are"), ("'ve", " have"), ("'ll", " will"), ("'d", " would"), ("'m", " am"), ("'s", ""))


def base_words(en: str) -> list[str]:
    """Từ chữ thường, đã tách dạng rút gọn (don't → do not)."""
    out: list[str] = []
    for w in (x.lower() for x in rc.en_words(en)):
        w = _CONTRACTIONS.get(w, w)
        for suffix, full in _SUFFIXES:
            if w.endswith(suffix) and w not in SUPPLEMENT:
                w = w[: -len(suffix)] + full
                break
        out += w.split()
    return out


def in_ngsl(word: str, ranks: dict[str, int]) -> bool:
    """Xấp xỉ, CHƯA lemmatize: bỏ -s/-es/-ed/-ing + bảng dạng bất quy tắc; không phân biệt từ loại."""
    if word in ranks or word in SUPPLEMENT or LEMMA.get(word) in ranks:
        return True
    forms = []
    for suffix, adds in (("ies", ("y",)), ("es", ("",)), ("s", ("",)), ("ied", ("y",)), ("ed", ("", "e")), ("ing", ("", "e"))):
        if word.endswith(suffix) and len(word) > len(suffix) + 1:
            stem = word[: -len(suffix)]
            forms += [stem + a for a in adds]
            if suffix in ("ed", "ing") and len(stem) > 2 and stem[-1] == stem[-2]:
                forms.append(stem[:-1])
    return any(f in ranks for f in forms)


def ngsl_coverage(en: str, ranks: dict[str, int]) -> float:
    ws = base_words(en)
    return sum(in_ngsl(w, ranks) for w in ws) / len(ws) if ws else 0.0


# ---------- lọc ----------

_ODD = re.compile(r"…|\.\.|[()\[\]{}\"“”«»<>/*_;:]|--|—|–")
_VI_AWKWARD = re.compile(r"có nghĩ rằng.*có thể sẽ|có thể sẽ có thể|rằng là|đã đang|sẽ đang|thì là mà|bị được")


def f_words(p, ranks):
    return MIN_WORDS <= len(rc.en_words(p["en"])) <= MAX_WORDS


def f_digit(p, ranks):
    return not (rc.has_digit(p["en"]) or rc.has_digit(p["vi"]))


def f_name(p, ranks):
    return not rc.proper_names(p["en"])


def f_kids(p, ranks):
    return not rc.kids_blocked(p["en"], p["vi"])


def f_vi(p, ranks):
    return rc.has_vi_diacritics(p["vi"])


def f_end(p, ranks):
    """Đúng MỘT câu, kết thúc bằng . ! ? — và cùng loại hỏi/không hỏi ở hai ngôn ngữ."""
    en, vi = p["en"].strip(), p["vi"].strip()
    one = all(re.fullmatch(r"[^.!?]*[.!?]", x) is not None for x in (en, vi))
    return one and en.endswith("?") == vi.endswith("?")


def f_ngsl(p, ranks):
    return ngsl_coverage(p["en"], ranks) >= MIN_NGSL


def f_natural(p, ranks):
    if _ODD.search(p["en"]) or _ODD.search(p["vi"]) or _VI_AWKWARD.search(p["vi"].casefold()):
        return False
    return len(rc.vi_words(p["vi"])) <= MAX_VI_EN_RATIO * len(rc.en_words(p["en"]))


# Thứ tự cố định; bảng thực tế đếm số câu CÒN LẠI sau từng bước.
FILTERS = (("4_9_tu", f_words), ("khong_chu_so", f_digit), ("khong_ten_rieng", f_name), ("phu_hop_tre_em", f_kids),
           ("vi_co_dau", f_vi), ("mot_cau_du_dau_ket_thuc", f_end), ("ngsl_90", f_ngsl), ("khong_guong", f_natural))

# ---------- quy tắc ngữ pháp → bài ----------

_PP_IRR = """been|gone|seen|done|taken|given|made|found|thought|told|left|felt|brought|begun|kept|held|written|heard|met|paid|spoken|grown
|lost|fallen|sent|built|understood|drawn|broken|spent|risen|driven|bought|worn|chosen|eaten|drunk|sung|swum|slept|taught|caught|flown
|forgotten|known|run|said|sold|shown|stolen|thrown|woken|won|become|come|had|got|read|put|cut|hurt|hidden|ridden""".replace("\n", "")
_NOT_ED = r"(?!need\b|bed\b|red\b|hundred\b|indeed\b|speed\b|feed\b|seed\b|succeed\b|united\b|wicked\b|naked\b)"
PP = rf"(?:{_PP_IRR}|{_NOT_ED}[a-z]{{2,}}ed)"
PAST_IRR = """was|were|went|saw|came|took|got|made|gave|found|thought|told|became|left|felt|brought|began|kept|held|wrote|stood|heard|met
|paid|sat|spoke|grew|lost|fell|sent|built|understood|drew|broke|spent|drove|bought|wore|chose|ate|drank|sang|swam|slept|taught|caught
|flew|forgot|knew|ran|said|sold|threw|woke|won|had|did|didn't|wasn't|weren't""".replace("\n", "")
PRON = r"(?:i|you|he|she|it|we|they)"
ADV = r"(?:not|never|ever|already|just|always|also|often|only|finally|recently|really)"
BE = r"(?:am|is|are|isn't|aren't|i'm|you're|we're|they're|he's|she's|it's|that's|what's|who's|where's)"
ING = (r"(?!(?:morning|evening|interesting|boring|something|nothing|anything|everything|king|thing|during|amazing|willing|charming"
       r"|string|spring|exciting|surprising|meaning|building|feeling|wedding|missing|outstanding|embarrassing|annoying|frightening"
       r"|being)\b)[a-z]{2,}ing\b")
_NUM = r"(?:two|three|four|five|six|seven|eight|nine|ten|twelve|twenty)"
_DAY = r"(?:" + "|".join(d for d in _DAYS_MONTHS[:7]) + r")s?"
_MONTH = r"(?:" + "|".join(_DAYS_MONTHS[7:]) + ")"
_PLACE = (r"(?:table|box|room|kitchen|house|desk|wall|floor|door|school|home|bed|park|city|car|chair|garden|office|street|hospital|station"
          r"|airport|bus|tree|bag|river|country|village|library|hotel|bathroom|bedroom|bridge|shelf|work)")
_STATE = r"(?:like|love|want|need|know|live|have|work|think|believe|hope|agree|understand|speak|play|eat|drink|get|go|feel|remember|prefer)"
_ADJ_PP = (r"(?!(?:tired|interested|married|worried|excited|bored|surprised|scared|closed|gone|lost|used|located|pleased|disappointed"
           r"|confused|satisfied|supposed|finished|done|drunk|crowded|retired|relaxed|had|got|read|run|come|been|become|ashamed|frightened"
           r"|shocked|embarrassed|divorced|dressed|allowed|experienced|gifted|talented|limited|complicated|put|cut|hurt|afraid|delighted"
           r"|related|concerned|determined|prepared|tried|won)\b)")
_FINITE_PAST = rf"\b(?:{PAST_IRR})\b"


@dataclass(frozen=True)
class Rule:
    rule_id: str
    document_id: str
    pattern: str
    exclude: str = ""

    def match(self, s: str) -> bool:
        return re.search(self.pattern, s) is not None and not (self.exclude and re.search(self.exclude, s))


# Thứ tự = ưu tiên trong CÙNG một cấp (cụ thể trước, chung sau). Giữa các cấp: cấp cao nhất thắng.
RULES: tuple[Rule, ...] = (
    # B1
    Rule("second_conditional", "gram-en-b1-second-conditional-027", r"\bif\b.*\b(?:would|wouldn't)\b|\bwould(?:n't)?\b.*\bif\b", rf"\bhave {PP}\b|\bif only\b"),
    Rule("first_conditional", "gram-en-b1-first-conditional-014", r"^if\b.*(?:\bwill\b|\bwon't\b|'ll\b)|(?:\bwill\b|\bwon't\b|'ll\b).*\bif\b",
         r"\b(?:know|wonder|ask|see|sure|doubt) if\b"),
    Rule("reported_speech", "gram-en-b1-reported-speech-029",
         rf"\b(?:said|told (?:me|us|him|her|them))(?: that)? {PRON} (?:was|were|had|would|could|didn't|wasn't|{_NOT_ED}[a-z]{{2,}}ed)\b"),
    Rule("past_perfect", "gram-en-b1-past-perfect-031", rf"\b(?:had|hadn't) (?:{ADV} )?{PP}\b", r"\bhad better\b|\bhad (?:got|put|cut|read) "),
    Rule("used_to", "gram-en-b1-used-to-030", r"\b[a-z']+ used to [a-z]+",
         r"\b(?:am|is|are|was|were|be|been|get|getting|got|not|becoming|grown|i'm|you're|he's|she's|it's|we're|they're) (?:[a-z]+ )?used to\b"),
    Rule("relative_clause", "gram-en-b1-relative-clauses-015",
         r"\b(?:the|a|an|only|someone|anyone|everyone) ?(?:[a-z]+ )?(?:man|woman|boy|girl|people|person|book|thing|house|one|student|teacher|friend"
         r"|place|word|car|letter|dog|child|children|movie|job|someone|anyone|everyone) (?:who|which|that) [a-z]+|"
         r"\b(?:everything|something|nothing|anything|someone|anyone|people|those) (?:who|that) [a-z]+"),
    Rule("passive", "gram-en-b1-passive-voice-028",
         rf"\b(?:is|are|was|were|isn't|aren't|wasn't|weren't) (?:{ADV} )?{_ADJ_PP}{PP}\b|^(?:is|are|was|were) (?:this|that|the|it) (?:[a-z]+ )?{_ADJ_PP}{PP}\b"),
    Rule("modals", "gram-en-b1-modals-013",
         rf"\b(?:must|mustn't|should|shouldn't)\b|\b(?:have|has|had) to [a-z]+|\b(?:do|does|did)(?:n't)? (?:{PRON} )?have to\b", r"\bhave " + PP),
    Rule("too_enough", "gram-en-b1-too-enough-032",
         r"\b(?:is|are|was|were|am|i'm|it's|you're|he's|she's|they're|we're|that's|ate|drive|speak|work)(?: [a-z]+)? too (?!much\b|many\b|and\b)[a-z]+"
         r"|\b(?:isn't|not|is|are|old|big|tall|good|strong|warm|fast|well|rich|brave|smart|large) enough\b|\benough (?:time|money|food|water|sleep|chairs|space|room)\b"),
    Rule("present_perfect_time", "gram-en-b1-present-perfect-past-012",
         rf"(?:\b(?:have|has|haven't|hasn't)|'ve) (?:{PRON} )?(?:{ADV} )?{PP}\b.*\b(?:since|yet|for (?:[a-z]+ ){{0,2}}(?:hours?|days?|weeks?|months?|years?|minutes|ages|time))\b|(?:\b(?:have|has)|'ve) (?:{PRON} )?(?:already|just) {PP}\b",
         r"\bhave got\b|'ve got\b"),
    Rule("zero_conditional", "gram-en-b1-zero-conditional-033", r"^(?:if|when) [^?]+, [^?]+\.$",
         rf"\b(?:will|won't|would|could|should|must|if only|if i were|going)\b|'ll\b|'d\b|{_FINITE_PAST}|[a-z]{{3,}}ed\b|, (?:please|don't|let)\b"),
    # A2
    Rule("comparative", "gram-en-a2-comparatives-009", r"\b(?:[a-z]{2,}er|more [a-z]+|less [a-z]+|worse|better) than\b", r"\b(?:rather|other|more) than\b"),
    Rule("superlative", "gram-en-a2-superlatives-022",
         r"\b(?:the|my|his|her|our) (?:most [a-z]+|best|worst|(?!(?:forest|west|rest|test|guest|interest|contest|request|chest|nest|honest|latest)\b)[a-z]{2,}est)\b"),
    Rule("going_to", "gram-en-a2-going-to-010", rf"\b{BE} (?:{PRON} )?(?:not )?going to (?!the\b|a\b|my\b|your\b|his\b|her\b|school\b|bed\b|church\b|that\b|this\b|work\b)[a-z]+"),
    Rule("past_continuous", "gram-en-a2-past-continuous-023", rf"\b(?:was|were|wasn't|weren't) (?:{PRON} )?(?:not |{ADV} )?(?!going to\b|printing\b){ING}"),
    Rule("present_perfect", "gram-en-a2-present-perfect-011",
         rf"(?:\b(?:have|has|haven't|hasn't)|'ve) (?:{PRON} )?(?:{ADV} )?{PP}\b", r"\bhave got\b|\bhas got\b|'ve got\b|\bto have\b|\b(?:would|should|could|must|might|may|can't)(?:n't)? have\b"),
    Rule("adverb_manner", "gram-en-a2-adverbs-manner-026",
         r"\b(?:slowly|quickly|carefully|quietly|loudly|happily|easily|badly|clearly|politely|fluently|calmly|perfectly|correctly|angrily|properly|silently|kindly|patiently|safely)\b"
         r"|\b(?:run|runs|ran|drive|drives|drove|work|works|worked|study|studies|studied|speak|speaks|sing|sings|play|plays|swim|swims|cook|cooks|dance|dances)(?: english)?(?: very| so)? (?:fast|hard|well)\b"),
    Rule("verb_pattern", "gram-en-a2-verb-patterns-025",
         rf"\b(?:enjoy|enjoys|enjoyed|finish|finished|mind|avoid|practice|stop|stopped|keep|keeps|kept|hate|love|loves|like|likes|start|started) {ING}"
         r"|\b(?:want|wants|wanted|decide|decided|hope|hopes|plan|plans|agree|agreed|promise|promised|learn|learned|try|tries|tried|refuse|refused|offer|offered) (?:not )?to (?!the\b|a\b|my\b|me\b|you\b|him\b|her\b)[a-z]+"),
    Rule("will_future", "gram-en-a2-will-future-024", r"\b(?:will|won't)\b|'ll\b", r"\bwill have " + PP),
    Rule("present_continuous", "gram-en-a2-present-continuous-007", rf"\b{BE} (?:{PRON} )?(?:not )?(?:{ADV} )?(?!going to\b){ING}|\b(?:am|is|are) (?:the|your|my|his|her) [a-z]+ {ING}"),
    Rule("count_noncount", "gram-en-a2-count-noncount-008",
         r"\bhow (?:much|many) [a-z]+|\b(?:a few|lots of|a lot of|too much|too many|so much|so many|much|many) (?!too\b|more\b|better\b|of\b|for\b|i\b|you\b)[a-z]+|\ba little (?:water|milk|money|time|sugar|salt|english|tea|coffee|bread)\b|\b(?:some|any) (?:water|milk|money|time|sugar|salt|tea|coffee|bread|food|information|advice|rice|books|friends|questions|brothers|sisters|children|apples|eggs)\b"),
    Rule("past_simple", "gram-en-a2-past-simple-006",
         rf"\bdid(?:n't)?\b|(?<!not )(?<!\bam )(?<!\bis )(?<!\bare )(?<!'m )(?<!'s )(?<!'re )(?<!have )(?<!has )(?<!'ve )(?<!get )(?<!be )(?<!to )(?<!so )(?<!very )\b(?:{PAST_IRR}|{_NOT_ED}[a-z]{{2,}}ed)\b"),
    # A1
    Rule("there_be", "gram-en-a1-there-be-005", r"\bthere(?:'s| is| are| isn't| aren't)\b|\b(?:is|are) there\b"),
    Rule("can_ability", "gram-en-a1-can-ability-019", rf"\b(?:{PRON}|[a-z]+) (?:can|can't|cannot) [a-z]+", r"\bcan (?:i|you|we)\b|\bthere can"),
    Rule("frequency", "gram-en-a1-frequency-adverbs-021", r"\b(?:always|usually|often|sometimes|rarely|never)\b"),
    Rule("prep_time", "gram-en-a1-prepositions-time-016",
         rf"\bat (?:noon|night|midnight|{_NUM}|one|eleven)\b|\bon {_DAY}\b|\bin (?:the (?:morning|afternoon|evening)|{_MONTH}|spring|summer|autumn|winter)\b"),
    Rule("prep_place", "gram-en-a1-prepositions-place-017", rf"\b(?:in|on|under|at|next to) (?:the|a|my|your|his|her|our|their|this) (?:[a-z]+ )?{_PLACE}\b|\bat (?:home|school|work)\b|\bin bed\b"),
    Rule("demonstrative", "gram-en-a1-demonstratives-020", r"^(?:this|that|these|those)(?: [a-z]+)? (?:is|are|isn't|aren't)\b|^that's\b|^(?:is|are|what is|what are|who is|who are) (?:this|that|these|those)\b|\b(?:these|those) [a-z]+s\b"),
    Rule("plural", "gram-en-a1-plurals-004", rf"\b{_NUM} [a-z]+(?:s|children|men|women|people)\b"),
    Rule("possessive", "gram-en-a1-possessives-018", r"\b(?:my|your|his|our|their) [a-z]+|\b(?:father|mother|brother|sister|friend|teacher|dog|cat|boss|uncle|aunt)'s [a-z]+"),
    Rule("present_simple", "gram-en-a1-present-simple-002",
         rf"\b(?:do|does|don't|doesn't) {PRON} [a-z]+|\b{PRON} (?:don't|doesn't) [a-z]+|^(?:i|you|we|they) {_STATE}\b|^(?:he|she|it) (?!is\b|was\b|has been\b)[a-z]{{2,}}s\b|^(?:my|the|his|her) [a-z]+ (?:likes|loves|wants|needs|knows|lives|works|speaks|plays|goes|has|looks|comes)\b"),
    Rule("article", "gram-en-a1-articles-003", rf"^(?:{PRON}|[a-z]+) (?:am|is|are|have|has|want|need)\b.*\b(?:a|an)\b|^(?:i'm|you're|he's|she's|it's|that's|they're|we're) (?:not )?(?:a|an)\b"),
    Rule("be", "gram-en-a1-be-001", rf"\b{BE}\b"),
)

# Cấu trúc không có bài trong 33 bài → loại câu thay vì gán bừa cấp.
UNMAPPED = re.compile(rf"\b(?:could|couldn't|may|might|shall|would|wouldn't|wish|whom|whose|let's|ought|unless|although|though|whether|had better)\b|'d\b"
                      rf"|\b(?:will|must|should|can't)(?: have|'ve) {PP}\b|\b(?:know|wonder|see|sure|doubt|ask) if\b|\bas [a-z]+ as\b|\bhave (?:{PRON}|my|your) [a-z]+ {PP}\b")
_WOULD_OK = frozenset({"second_conditional", "reported_speech"})


def normalize_en(en: str) -> str:
    return " ".join(en.replace("’", "'").lower().split())


def matched_rules(en: str, lessons: dict[str, dict]) -> list[Rule]:
    s = normalize_en(en)
    hits = [r for r in RULES if r.match(s)]
    if UNMAPPED.search(s) and not any(r.rule_id in _WOULD_OK for r in hits):
        return []
    for r in hits:
        if r.document_id not in lessons:
            raise ValueError(f"Quy tắc {r.rule_id} trỏ tới bài không có trong corpus: {r.document_id}")
    return hits


def assign(en: str, lessons: dict[str, dict]) -> dict | None:
    """Bài đề xuất = quy tắc khớp có CẤP BÀI cao nhất; cùng cấp thì theo thứ tự RULES. None = không ghép được."""
    hits = matched_rules(en, lessons)
    if not hits:
        return None
    best = max(hits, key=lambda r: rc.LEVELS.index(lessons[r.document_id]["level"]))  # max giữ phần tử đầu khi hòa
    return {"proposed_document_id": best.document_id, "proposed_level": lessons[best.document_id]["level"],
            "rule_ids": [r.rule_id for r in hits]}


# ---------- chạy ----------


def stratified_sample(cands: list[dict], seed: int = rc.SEED, quota: dict[str, int] = QUOTA, cap: int = MAX_PER_LESSON) -> list[dict]:
    """Mỗi cấp: quay vòng qua các bài (mỗi vòng lấy 1 câu/bài), câu trong bài xếp theo khóa băm của seed."""
    out: list[dict] = []
    for level, want in quota.items():
        by_doc: dict[str, list[dict]] = defaultdict(list)
        for c in cands:
            if c["proposed_level"] == level:
                by_doc[c["proposed_document_id"]].append(c)
        for doc in by_doc:
            by_doc[doc].sort(key=lambda c: rc.rank_key(seed, c["source_pair_id"]))
        picked: list[dict] = []
        for i in range(cap):
            for doc in sorted(by_doc):
                if i < len(by_doc[doc]) and len(picked) < want:
                    picked.append(by_doc[doc][i])
        out += picked
    return out


def build(pairs: list[dict], lessons_list: list[dict], ranks: dict[str, int], seed: int = rc.SEED) -> dict:
    lessons = {x["document_id"]: x for x in lessons_list}
    unknown = sorted({r.document_id for r in RULES} - set(lessons))
    if unknown:
        raise ValueError(f"document_id không có trong corpus: {unknown}")
    steps = [{"buoc": "nguon", "con_lai": len(pairs)}]
    left = pairs
    for name, fn in FILTERS:
        left = [p for p in left if fn(p, ranks)]
        steps.append({"buoc": name, "con_lai": len(left)})
    # Cùng câu Việt có nhiều câu Anh → giữ một (theo khóa băm), các câu Anh còn lại thành bản dịch khác.
    by_vi: dict[str, list[dict]] = defaultdict(list)
    for p in pairs:
        by_vi[rc.squash(p["vi"])].append(p)
    seen: set[str] = set()
    unique = []
    for p in sorted(left, key=lambda p: rc.rank_key(seed, p["id"])):
        if rc.squash(p["vi"]) not in seen:
            seen.add(rc.squash(p["vi"]))
            unique.append(p)
    steps.append({"buoc": "bo_trung_cau_viet", "con_lai": len(unique)})
    cands = []
    for p in unique:
        got = assign(p["en"], lessons)
        if got:
            alts = sorted({q["en"] for q in by_vi[rc.squash(p["vi"])]} - {p["en"]})
            cands.append({"candidate_id": f"gold-{p['id']}", "source_pair_id": p["id"], "en": p["en"], "vi": p["vi"], **got,
                          "ngsl_coverage": round(ngsl_coverage(p["en"], ranks), 3), "other_translations": alts,
                          "review_status": "unreviewed"})
    steps.append({"buoc": "ghep_duoc_bai_ngu_phap", "con_lai": len(cands)})
    sample = stratified_sample(cands, seed)
    sample.sort(key=lambda c: (rc.LEVELS.index(c["proposed_level"]), c["proposed_document_id"], c["source_pair_id"]))
    steps.append({"buoc": "mau_phan_tang", "con_lai": len(sample)})
    return {
        "name": "gold_candidates_v1", "label": rc.LABEL, "review_status": "unreviewed", "license": "CC BY 2.0 FR (Tatoeba)",
        "note": "Bài/cấp gán bằng regex nên XẤP XỈ; NGSL chưa lemmatize. Không câu nào đã được người duyệt.",
        "config": {"seed": seed, "min_words": MIN_WORDS, "max_words": MAX_WORDS, "min_ngsl_coverage": MIN_NGSL,
                   "max_vi_en_word_ratio": MAX_VI_EN_RATIO, "max_per_lesson": MAX_PER_LESSON, "quota": QUOTA,
                   "not_for_kids_list_status": "CHƯA DUYỆT"},
        "source_sha256": {"tatoeba": rc.sha256_text(rc.TATOEBA), "corpus": rc.sha256_text(rc.CORPUS), "ngsl": rc.sha256_text(rc.NGSL)},
        "filter_steps": steps,
        "pool_by_document": {d: sum(c["proposed_document_id"] == d for c in cands) for d in lessons},
        "sample_by_level": {lv: sum(c["proposed_level"] == lv for c in sample) for lv in rc.LEVELS},
        "sample_by_document": {d: sum(c["proposed_document_id"] == d for c in sample) for d in lessons},
        "items": sample,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--no-write", action="store_true")
    args = parser.parse_args(argv)
    result = build(rc.read_json(rc.TATOEBA)["items"], rc.load_corpus(), rc.read_json(rc.NGSL)["ranks"])
    for s in result["filter_steps"]:
        print(f"{s['buoc']:28}{s['con_lai']:>6}")
    print("Mẫu theo cấp:", result["sample_by_level"])
    print(f"{'bài':44}{'ứng viên':>9}{'mẫu':>5}")
    for d, n in result["pool_by_document"].items():
        print(f"{d:44}{n:>9}{result['sample_by_document'][d]:>5}" + ("  ← ít ứng viên" if n < MAX_PER_LESSON else ""))
    print("Quy tắc khớp:", dict(Counter(r for c in result["items"] for r in c["rule_ids"]).most_common()))
    if not args.no_write:
        print(f"Đã ghi {args.out}  sha256={rc.write_json(args.out, result)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
