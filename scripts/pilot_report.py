"""Tuần 13 – Bước 5: báo cáo dùng thử (pilot) — trả lời 4 câu hỏi còn mở bằng ngưỡng ĐẶT TRƯỚC (docs/tuan-07/PILOT_PLAN.md,
Phụ lục Tuần 13). CHỈ ĐỌC: mở transaction READ ONLY, 0 lời gọi LLM, không ghi DB, không tạo endpoint.

  python scripts/pilot_report.py --make-survey <file.csv>                  # phiếu nhập khảo sát trống P01..P10
  python scripts/pilot_report.py --demo                                    # xem thử báo cáo với dữ liệu GIẢ LẬP (0 DB)
  python scripts/pilot_report.py --emails-file <ds_email.txt> [--survey phieu.csv] [--log backend.log]
                                 [--since 2026-12-10] [--db ai_language_tutor] [--out bao_cao.md]

Quyền riêng tư:
- File email: mỗi dòng một email (dòng thứ i = P0i) hoặc "P03,email". Email chỉ dùng để chọn tài khoản, KHÔNG BAO GIỜ in ra.
- Báo cáo chỉ có số tổng hợp (không có dòng theo từng người từ DB), không có user_id, không có nội dung chat/câu trả lời.
- Câu trả lời mở trong phiếu (Y1–Y3) chỉ được ĐẾM, không in (có thể chứa thông tin cá nhân) — người phụ trách tự đọc.
"""
from __future__ import annotations

import argparse
import csv
import math
import re
import statistics
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

# ---------- ngưỡng quyết định ĐẶT TRƯỚC khi có dữ liệu (đổi ở đây = phải ghi lý do trong PILOT_PLAN.md) ----------
REGEN_RATE_MAX = 0.10        # (regen + fallback) / lượt GV > 10% → chỉnh prompt
FALLBACK_RATE_MAX = 0.05     # fallback / lượt GV > 5% → xem lại câu hỏi soạn sẵn
MIN_TURNS_FOR_DECISION = 20  # ít hơn → "chưa đủ dữ liệu"
WEAK_FIT_MIN = 3.0           # trung bình BC1 (điểm cần luyện đúng với tôi) < 3 → ngưỡng chưa sát
LETTER_USEFUL_MIN = 3.5      # trung bình THU1 >= 3.5 VÀ tỉ lệ đã đọc >= 50% → giữ thư tuần
LETTER_READ_MIN = 0.5
PLACEMENT_MISMATCH_MAX = 0.30  # tự đánh giá khác trình độ đề xuất >= 30% → đáng hiệu chuẩn (cần n >= 30 để làm thật)
ITEM_P_LOW, ITEM_P_HIGH, ITEM_MIN_N = 0.20, 0.95, 5
MIN_SURVEY_FOR_DECISION = 5
SENSITIVITY = ((2, 0.4), (2, 0.5), (2, 0.6), (3, 0.4), (3, 0.5), (3, 0.6))  # (lặp >= k trong 14 ngày, mastery < m)
CURRENT_RULE = (2, 0.5)

# ---------- phiếu khảo sát ----------
SUS_ITEMS = tuple(f"SUS{i}" for i in range(1, 11))
LIKERT_ITEMS = {
    "GV1": "Giáo viên ảo hỏi từng câu một, dễ trả lời.",
    "GV2": "Cách giáo viên ảo sửa lỗi dễ hiểu và nhẹ nhàng.",
    "GV3": "Tôi muốn tiếp tục nói chuyện với giáo viên ảo.",
    "BC1": "Phần 'Điểm cần luyện' đúng với những gì tôi thấy mình còn vấp.",
    "THU1": "Thư tuần hữu ích với tôi (bỏ trống nếu chưa đọc).",
    "PL1": "Bài kiểm tra đầu vào xếp đúng trình độ của tôi.",
}
CHOICE_ITEMS = {
    "TU_DANH_GIA": ("A1", "A2", "B1", "khong_ro"),
    "BC2_SO_LUONG": ("it", "vua", "nhieu"),
    "THU_DA_DOC": ("co", "khong"),
}
OPEN_ITEMS = ("Y1", "Y2", "Y3")
SURVEY_COLUMNS = ("MA", "TU_DANH_GIA", *SUS_ITEMS, "GV1", "GV2", "GV3", "BC1", "BC2_SO_LUONG", "THU_DA_DOC", "THU1", "PL1",
                  *OPEN_ITEMS)
LOG_TURN = re.compile(r"teacher turn session=(?P<session>[0-9a-f-]{36}) .*?structured=(?P<structured>\w+) .*?"
                      r"question_check=(?P<action>\w+) .*?llm_calls=(?P<calls>\d+)")
LOG_REGEN = re.compile(
    r"\bteacher_regen\s+session=(?P<short>[0-9a-f]{8})\s+reason=(?P<reason>question_check|json_broken|both)"
    r"(?:\s+detail=(?P<detail>[\w-]+))?(?:\s+outcome=(?P<outcome>\w+))?(?:\s+llm_calls=(?P<calls>\d+))?"
)


def _plain(value: str) -> str:
    """Bỏ dấu, chữ thường, khoảng trắng → '_' (nhận cả 'ít', 'Vừa', 'không rõ')."""
    s = unicodedata.normalize("NFD", (value or "").strip().lower()).replace("đ", "d")
    return re.sub(r"\s+", "_", "".join(ch for ch in s if unicodedata.category(ch) != "Mn"))


def sus_score(answers: list[int]) -> float:
    """SUS chuẩn: câu lẻ (điểm − 1), câu chẵn (5 − điểm), tổng × 2,5 → 0..100."""
    if len(answers) != 10 or any(a not in (1, 2, 3, 4, 5) for a in answers):
        raise ValueError("SUS cần đủ 10 câu, mỗi câu 1..5")
    return sum((a - 1) if i % 2 == 0 else (5 - a) for i, a in enumerate(answers)) * 2.5


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def pct(k: int, n: int) -> str:
    if n == 0:
        return "—"
    lo, hi = wilson(k, n)
    return f"{k}/{n} = {k / n:.0%} (KTC95% {lo:.0%}–{hi:.0%})"


# ---------- phiếu: tạo / đọc ----------

def write_survey_template(path: Path, n: int = 10) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(SURVEY_COLUMNS)
        for i in range(1, n + 1):
            w.writerow([f"P{i:02d}"] + [""] * (len(SURVEY_COLUMNS) - 1))


@dataclass
class SurveyRow:
    code: str
    self_level: str | None
    sus: float | None
    likert: dict[str, int]
    choices: dict[str, str]
    open_answers: int


def parse_survey(path: Path) -> tuple[list[SurveyRow], list[str]]:
    """Đọc phiếu đã nhập. Trả (các dòng có dữ liệu, lỗi theo ô). Dòng chỉ có mã (chưa nhập) bị bỏ qua."""
    rows: list[SurveyRow] = []
    errors: list[str] = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in SURVEY_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            return [], [f"thiếu cột: {', '.join(missing)}"]
        for line_no, raw in enumerate(reader, start=2):
            code = (raw.get("MA") or "").strip().upper()
            if not any((raw.get(c) or "").strip() for c in SURVEY_COLUMNS if c != "MA"):
                continue
            if not re.fullmatch(r"P\d{2}", code):
                errors.append(f"dòng {line_no}: mã '{code}' không đúng dạng P01")
                continue

            def num(col: str) -> int | None:
                v = (raw.get(col) or "").strip()
                if not v:
                    return None
                if v not in {"1", "2", "3", "4", "5"}:
                    errors.append(f"{code}/{col}: '{v}' không thuộc 1..5")
                    return None
                return int(v)

            sus_vals = [num(c) for c in SUS_ITEMS]
            sus = None
            if all(v is not None for v in sus_vals):
                sus = sus_score([int(v) for v in sus_vals])  # type: ignore[arg-type]
            elif any(v is not None for v in sus_vals):
                errors.append(f"{code}: SUS chưa đủ 10 câu → không tính điểm SUS")
            likert = {c: v for c in LIKERT_ITEMS if (v := num(c)) is not None}
            choices: dict[str, str] = {}
            for col, allowed in CHOICE_ITEMS.items():
                v = _plain(raw.get(col) or "")
                if not v:
                    continue
                v = v.upper() if col == "TU_DANH_GIA" and v.upper() in ("A1", "A2", "B1") else v
                if v not in allowed:
                    errors.append(f"{code}/{col}: '{raw.get(col)}' không thuộc {'/'.join(allowed)}")
                    continue
                choices[col] = v
            level = choices.get("TU_DANH_GIA")
            rows.append(SurveyRow(code, level if level in ("A1", "A2", "B1") else None, sus, likert, choices,
                                  sum(1 for c in OPEN_ITEMS if (raw.get(c) or "").strip())))
    codes = [r.code for r in rows]
    errors += [f"mã {c} bị nhập {codes.count(c)} lần" for c in sorted(set(codes)) if codes.count(c) > 1]
    return rows, errors


# ---------- log backend ----------

@dataclass
class LogSummary:
    turns: int = 0
    actions: Counter = field(default_factory=Counter)
    unstructured: int = 0
    llm_calls: Counter = field(default_factory=Counter)
    regen_events: int = 0
    regen_reasons: Counter = field(default_factory=Counter)


def parse_log(lines, session_ids: set[str] | None) -> LogSummary:
    """Đếm dòng 'teacher turn ...' và sự kiện có cấu trúc 'teacher_regen ...' (lọc theo phiên nhóm dùng thử nếu có)."""
    out = LogSummary()
    short_ids = {sid[:8] for sid in session_ids} if session_ids is not None else None
    for line in lines:
        mr = LOG_REGEN.search(line)
        if mr:
            if short_ids is None or mr["short"] in short_ids:
                out.regen_events += 1
                out.regen_reasons[mr["reason"]] += 1
            continue
        m = LOG_TURN.search(line)
        if not m or (session_ids is not None and m["session"] not in session_ids):
            continue
        out.turns += 1
        out.actions[m["action"]] += 1
        out.unstructured += m["structured"] != "True"
        out.llm_calls[int(m["calls"])] += 1
    return out


# ---------- dữ liệu nhóm dùng thử từ DB ----------

@dataclass
class CohortData:
    listed: int = 0
    found: int = 0
    synthetic: int = 0
    ages: Counter = field(default_factory=Counter)
    teacher_sessions: int = 0
    teacher_sessions_ended: int = 0
    teacher_turns_ok: int = 0
    teacher_turns_error: int = 0
    session_ids: set[str] = field(default_factory=set)
    usage: Counter = field(default_factory=Counter)  # purpose -> số lời gọi thật
    usage_errors: int = 0
    weak_items: list[int] = field(default_factory=list)
    weak_triggers: Counter = field(default_factory=Counter)
    sensitivity: dict[tuple[int, float], list[int]] = field(default_factory=dict)
    trend: Counter = field(default_factory=Counter)
    placement_done: int = 0
    placement_applied: int = 0
    placement_levels: Counter = field(default_factory=Counter)
    placement_by_code: dict[str, str] = field(default_factory=dict)  # P-code -> trình độ đề xuất (KHÔNG in theo người)
    items: dict[str, list[int]] = field(default_factory=dict)  # external_id -> [n, đúng]


def read_emails(path: Path) -> list[tuple[str, str]]:
    """[(P-code, email)] theo thứ tự file; bỏ dòng trống và dòng '#'."""
    out: list[tuple[str, str]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if "," in s:
            code, email = (x.strip() for x in s.split(",", 1))
        else:
            code, email = f"P{len(out) + 1:02d}", s
        out.append((code.upper(), email.lower()))
    return out


def collect(db, cohort: list[tuple[str, str]], since: datetime | None, now: datetime) -> CohortData:
    from unittest.mock import patch

    from sqlalchemy import func, select

    from app.learning import weakness_report as wr
    from app.models import ExerciseAttempt, LlmUsage, User  # noqa: F401  (ExerciseAttempt: bảo đảm mapper nạp đủ)
    from app.models.placement import PlacementResult, Question
    from app.models.teacher import TeacherSession, TeacherTurn
    from app.services import reports as reports_svc

    data = CohortData(listed=len(cohort))
    for code, email in cohort:
        user = db.scalar(select(User).where(func.lower(User.email) == email.strip().lower()))
        if user is None:
            continue
        data.found += 1
        data.synthetic += bool(user.is_synthetic)
        data.ages[getattr(user.profile, "age_group", None) or "adult"] += 1

        sess_q = select(TeacherSession).where(TeacherSession.user_id == user.user_id)
        if since:
            sess_q = sess_q.where(TeacherSession.created_at >= since)
        for s in db.scalars(sess_q):
            data.teacher_sessions += 1
            data.teacher_sessions_ended += s.status == "ended"
            data.session_ids.add(str(s.session_id))
            for status, n in db.execute(select(TeacherTurn.status, func.count()).where(
                    TeacherTurn.session_id == s.session_id, TeacherTurn.role == "teacher", TeacherTurn.turn_index > 0)
                    .group_by(TeacherTurn.status)):
                if status == "ok":
                    data.teacher_turns_ok += n
                else:
                    data.teacher_turns_error += n

        use_q = select(LlmUsage.purpose, LlmUsage.status, func.coalesce(func.sum(LlmUsage.calls), 0)).where(
            LlmUsage.user_id == user.user_id)
        if since:
            use_q = use_q.where(LlmUsage.ts >= since)
        for purpose, status, calls in db.execute(use_q.group_by(LlmUsage.purpose, LlmUsage.status)):
            data.usage[purpose] += int(calls)
            data.usage_errors += int(calls) if status == "error" else 0

        report = reports_svc._build_report_from_db(db, user, now)
        data.weak_items.append(len(report.weaknesses))
        data.trend[report.trend_14d.status] += 1
        for w in report.weaknesses:
            rep = w.count_14d >= CURRENT_RULE[0]
            mas = w.related_mastery is not None and w.related_mastery < CURRENT_RULE[1]
            data.weak_triggers["cả hai" if rep and mas else "lặp lỗi" if rep else "mức nắm bài"] += 1
        for k, m in SENSITIVITY:  # thử ngưỡng khác NGAY TRONG tiến trình này (không đổi app)
            with patch.object(wr, "MIN_REPEAT_COUNT_14D", k), patch.object(wr, "WEAK_LESSON_MASTERY", m):
                data.sensitivity.setdefault((k, m), []).append(len(reports_svc._build_report_from_db(db, user, now).weaknesses))

        pl_q = select(PlacementResult).where(PlacementResult.user_id == user.user_id, PlacementResult.status == "completed")
        if since:
            pl_q = pl_q.where(PlacementResult.completed_at >= since)
        latest = db.scalars(pl_q.order_by(PlacementResult.completed_at.desc()).limit(1)).first()
        if latest is not None:
            data.placement_done += 1
            data.placement_applied += latest.applied_at is not None
            data.placement_levels[latest.level_code] += 1
            data.placement_by_code[code] = latest.level_code
            answers = (latest.answer_summary or {}).get("answers", [])
            ext = dict(db.execute(select(Question.question_id, Question.external_id).where(
                Question.question_id.in_([a["question_id"] for a in answers if a.get("question_id")]))).all())
            for a in answers:
                key = ext.get(a.get("question_id")) or ext.get(_uuid(a.get("question_id")))
                if key:
                    st = data.items.setdefault(key, [0, 0])
                    st[0] += 1
                    st[1] += bool(a.get("is_correct"))
    return data


def _uuid(value):
    import uuid

    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError):
        return None


# ---------- báo cáo ----------

def _mean(values: list[float]) -> str:
    return f"{statistics.mean(values):.2f} (trung vị {statistics.median(values):g}, n={len(values)})" if values else "— (n=0)"


def _dist(values: list[int]) -> str:
    if not values:
        return "—"
    return f"trung vị {statistics.median(values):g}, thấp nhất {min(values)}, cao nhất {max(values)}"


def render_report(data: CohortData, survey: list[SurveyRow] | None, survey_errors: list[str], log: LogSummary | None,
                  *, generated: str, demo: bool = False) -> str:
    L: list[str] = []
    a = L.append
    a("# Báo cáo dùng thử Tuần 13" + (" — DỮ LIỆU GIẢ LẬP (--demo), KHÔNG PHẢI KẾT QUẢ THẬT" if demo else ""))
    a("")
    a(f"Tạo lúc {generated} bằng `scripts/pilot_report.py` (chỉ đọc, 0 lời gọi LLM). Ngưỡng quyết định đặt trước trong "
      "`docs/tuan-07/PILOT_PLAN.md` (Phụ lục Tuần 13). n nhỏ: mọi con số chỉ để phát hiện vấn đề lớn, không để kết luận.")
    a("")
    a("## 0. Nhóm dùng thử")
    a(f"- Trong danh sách: {data.listed} · tìm thấy tài khoản: {data.found} · tài khoản giả lập lẫn vào: {data.synthetic}")
    a(f"- Nhóm tuổi: {', '.join(f'{k}: {v}' for k, v in sorted(data.ages.items())) or '—'}")
    if data.ages.get("child") or data.ages.get("teen"):
        a("- ⚠ Có tài khoản child/teen: kế hoạch dùng thử CHỈ nhận người lớn (≥ 18 tuổi). Kiểm tra lại mẫu đồng ý.")
    if data.synthetic:
        a("- ⚠ Có tài khoản giả lập trong danh sách: số liệu bị lẫn, loại khỏi file email rồi chạy lại.")
    a(f"- Lời gọi LLM thật của nhóm: {dict(sorted(data.usage.items())) or '{}'} · lỗi: {data.usage_errors}")
    a("")

    # Q1 — tỉ lệ sinh lại
    a("## 1. Giáo viên ảo: tỉ lệ sinh lại / câu hỏi soạn sẵn")
    a(f"- Phiên: {data.teacher_sessions} (kết thúc đúng cách: {data.teacher_sessions_ended}) · lượt GV trả lời được: "
      f"{data.teacher_turns_ok} · lượt lỗi: {data.teacher_turns_error}")
    turns = data.teacher_turns_ok
    rewrite = data.usage.get("rewrite", 0)
    if log is not None and log.turns:
        regen, fb = log.actions.get("regen", 0), log.actions.get("fallback", 0)
        a(f"- Từ log ({log.turns} lượt khớp phiên của nhóm): " + ", ".join(f"{k}={v}" for k, v in sorted(log.actions.items()))
          + f" · JSON hỏng (structured=False): {log.unstructured} · số lời gọi/lượt: {dict(sorted(log.llm_calls.items()))}")
        if log.regen_events or log.regen_reasons:
            a(f"- Sự kiện `teacher_regen` từ log: {log.regen_events} lần · lý do: {dict(sorted(log.regen_reasons.items()))}")
        a(f"- Lưu ý chi phí DB: `llm_usage (purpose='rewrite')` = {rewrite} lời gọi chỉ là **cận trên** "
          "(dùng chung `rewrite` với viết lại câu hỏi RAG của gia sư chat; tỉ lệ sinh lại chính xác lấy từ log ở trên).")
        a(f"- regen + fallback: {pct(regen + fb, log.turns)} · fallback: {pct(fb, log.turns)}")
        if log.turns < MIN_TURNS_FOR_DECISION:
            a(f"- → **Chưa đủ dữ liệu** (< {MIN_TURNS_FOR_DECISION} lượt): chưa quyết định.")
        else:
            verdict = []
            if (regen + fb) / log.turns > REGEN_RATE_MAX:
                verdict.append(f"regen + fallback > {REGEN_RATE_MAX:.0%} → **chỉnh prompt giáo viên**")
            if fb / log.turns > FALLBACK_RATE_MAX:
                verdict.append(f"fallback > {FALLBACK_RATE_MAX:.0%} → **xem lại câu hỏi soạn sẵn**")
            a("- → " + ("; ".join(verdict) if verdict else f"trong ngưỡng (≤ {REGEN_RATE_MAX:.0%}): **giữ nguyên prompt**"))
    else:
        a("- Không có log `--log`: không tách được ok/trimmed/regen/fallback.")
        a(f"- Cận trên từ `llm_usage` (purpose `rewrite` gồm cả viết lại câu hỏi RAG của gia sư chat; số liệu DB chỉ là cận trên): {rewrite} lời gọi "
          f"/ {turns} lượt GV" + (f" = {rewrite / turns:.0%}" if turns else "") + " → **chưa quyết định** (cần log).")
    a("")

    # Q2 — ngưỡng báo cáo điểm cần luyện
    a("## 2. Báo cáo điểm cần luyện: ngưỡng có hợp lý không")
    a(f"- Số điểm cần luyện mỗi người (ngưỡng hiện tại: lặp ≥ {CURRENT_RULE[0]} lần/14 ngày HOẶC mức nắm bài < "
      f"{CURRENT_RULE[1]}): {_dist(data.weak_items)} · có ≥ 1 điểm: {pct(sum(1 for x in data.weak_items if x), len(data.weak_items))}")
    a(f"- Điểm được bật vì: {dict(data.weak_triggers) or '—'}")
    a("- Độ nhạy (cùng dữ liệu, đổi ngưỡng trong tiến trình báo cáo; hiển thị tối đa 5 điểm/người):")
    a("")
    a("| Lặp ≥ | Mức nắm bài < | Số điểm/người (trung vị) | Người có ≥ 1 điểm |")
    a("|---:|---:|---:|---:|")
    for (k, m), vals in sorted(data.sensitivity.items()):
        mark = " (hiện tại)" if (k, m) == CURRENT_RULE else ""
        a(f"| {k} | {m}{mark} | {statistics.median(vals) if vals else '—'} | {sum(1 for x in vals if x)}/{len(vals)} |")
    a("")
    fit = [r.likert["BC1"] for r in survey or [] if "BC1" in r.likert]
    amount = Counter(r.choices["BC2_SO_LUONG"] for r in survey or [] if "BC2_SO_LUONG" in r.choices)
    a(f"- Khảo sát BC1 (đúng với tôi, 1–5): {_mean(fit)} · BC2 (số lượng): {dict(amount) or '—'}")
    if len(fit) < MIN_SURVEY_FOR_DECISION:
        a(f"- → **Chưa đủ phiếu** (< {MIN_SURVEY_FOR_DECISION}): chưa quyết định.")
    else:
        verdict = []
        if statistics.mean(fit) < WEAK_FIT_MIN:
            verdict.append(f"BC1 < {WEAK_FIT_MIN} → **ngưỡng chưa sát**")
        top = amount.most_common(1)[0][0] if amount else None
        if top == "nhieu" and amount["nhieu"] > sum(amount.values()) / 2:
            verdict.append("đa số thấy **quá nhiều** → nâng ngưỡng (chọn theo bảng độ nhạy)")
        elif top == "it" and amount["it"] > sum(amount.values()) / 2:
            verdict.append("đa số thấy **quá ít** → hạ ngưỡng (chọn theo bảng độ nhạy)")
        a("- → " + ("; ".join(verdict) if verdict else "**giữ ngưỡng hiện tại**"))
    a("")

    # Q3 — thư tuần
    a("## 3. Thư tuần có hữu ích không")
    a(f"- Xu hướng 14 ngày của nhóm (quyết định mẫu thư): {dict(data.trend) or '—'}")
    read = Counter(r.choices["THU_DA_DOC"] for r in survey or [] if "THU_DA_DOC" in r.choices)
    useful = [r.likert["THU1"] for r in survey or [] if "THU1" in r.likert]
    n_read = sum(read.values())
    a(f"- Đã đọc thư: {pct(read.get('co', 0), n_read)} · THU1 (hữu ích, 1–5): {_mean(useful)}")
    if n_read < MIN_SURVEY_FOR_DECISION:
        a(f"- → **Chưa đủ phiếu** (< {MIN_SURVEY_FOR_DECISION}): chưa quyết định.")
    elif read.get("co", 0) / n_read >= LETTER_READ_MIN and useful and statistics.mean(useful) >= LETTER_USEFUL_MIN:
        a(f"- → đọc ≥ {LETTER_READ_MIN:.0%} và hữu ích ≥ {LETTER_USEFUL_MIN}: **giữ thư tuần**")
    else:
        a("- → **đơn giản hóa thư hoặc để tắt mặc định** (không đạt ngưỡng đọc/hữu ích)")
    a("")

    # Q4 — placement
    a("## 4. Bài kiểm tra đầu vào: có đáng hiệu chuẩn không")
    a(f"- Hoàn thành: {data.placement_done}/{data.found} · áp dụng trình độ đề xuất: {pct(data.placement_applied, data.placement_done)}"
      f" · trình độ đề xuất: {dict(sorted(data.placement_levels.items())) or '—'}")
    pairs = [(r.self_level, data.placement_by_code[r.code]) for r in survey or []
             if r.self_level and r.code in data.placement_by_code]
    mism = sum(1 for s, p in pairs if s != p)
    pl1 = [r.likert["PL1"] for r in survey or [] if "PL1" in r.likert]
    a(f"- Tự đánh giá khác trình độ đề xuất: {pct(mism, len(pairs))} · PL1 (xếp đúng, 1–5): {_mean(pl1)}")
    flagged = sorted((key, n, ok) for key, (n, ok) in data.items.items()
                     if n >= ITEM_MIN_N and not ITEM_P_LOW <= ok / n <= ITEM_P_HIGH)
    a(f"- Câu có ≥ {ITEM_MIN_N} lượt trả lời: {sum(1 for n, _ in data.items.values() if n >= ITEM_MIN_N)}/{len(data.items)}"
      f" · câu quá khó (< {ITEM_P_LOW:.0%} đúng) hoặc quá dễ (> {ITEM_P_HIGH:.0%}): "
      + (", ".join(f"{k} ({ok}/{n})" for k, n, ok in flagged) or "không có"))
    if len(pairs) < MIN_SURVEY_FOR_DECISION:
        a(f"- → **Chưa đủ dữ liệu** (< {MIN_SURVEY_FOR_DECISION} cặp tự đánh giá/đề xuất): chưa quyết định.")
    elif mism / len(pairs) >= PLACEMENT_MISMATCH_MAX:
        a(f"- → lệch ≥ {PLACEMENT_MISMATCH_MAX:.0%}: **đáng hiệu chuẩn** — nhưng hiệu chuẩn thật cần ≥ 30 người/câu; "
          "dùng thử chỉ chỉ ra hướng. Placement thích ứng vẫn TẮT (mô phỏng D2).")
    else:
        a(f"- → lệch < {PLACEMENT_MISMATCH_MAX:.0%}: **chưa cần hiệu chuẩn**, giữ đề cố định 30 câu.")
    a("")

    # SUS + phiếu
    a("## 5. Khảo sát")
    if survey is None:
        a("- Chưa có `--survey`.")
    else:
        sus = [r.sus for r in survey if r.sus is not None]
        a(f"- Phiếu có dữ liệu: {len(survey)} · SUS: {_mean(sus)} (n ≤ 10: không so ngưỡng 68 như kết luận)")
        for col, text in LIKERT_ITEMS.items():
            if col.startswith("GV"):
                a(f"- {col} ({text.rstrip('.')}): {_mean([r.likert[col] for r in survey if col in r.likert])}")
        a(f"- Câu hỏi mở: {sum(r.open_answers for r in survey)} câu trả lời (không in ở đây — người phụ trách tự đọc).")
        if survey_errors:
            a("- ⚠ Lỗi nhập phiếu (sửa rồi chạy lại): " + "; ".join(survey_errors))
    return "\n".join(L) + "\n"


def demo_data() -> tuple[CohortData, list[SurveyRow], LogSummary]:
    """Dữ liệu GIẢ LẬP cố định để xem thử bố cục báo cáo (0 DB)."""
    data = CohortData(listed=8, found=8, ages=Counter(adult=8), teacher_sessions=14, teacher_sessions_ended=11,
                      teacher_turns_ok=83, teacher_turns_error=2, usage=Counter(chat=120, rewrite=9, grading=40),
                      weak_items=[0, 1, 2, 2, 3, 4, 5, 5], weak_triggers=Counter({"lặp lỗi": 9, "mức nắm bài": 8, "cả hai": 5}),
                      sensitivity={(2, 0.4): [0, 1, 1, 2, 2, 3, 4, 5], (2, 0.5): [0, 1, 2, 2, 3, 4, 5, 5],
                                   (2, 0.6): [1, 2, 3, 3, 4, 5, 5, 5], (3, 0.4): [0, 0, 1, 1, 2, 2, 3, 4],
                                   (3, 0.5): [0, 1, 1, 2, 2, 3, 4, 5], (3, 0.6): [0, 1, 2, 3, 3, 4, 5, 5]},
                      trend=Counter(improving=3, steady=2, insufficient_data=3), placement_done=8, placement_applied=6,
                      placement_levels=Counter(A1=3, A2=4, B1=1),
                      placement_by_code={f"P{i:02d}": lv for i, lv in enumerate(["A1", "A2", "A2", "A1", "B1", "A2", "A1", "A2"], 1)},
                      items={"pl-a1-01": [8, 8], "pl-a2-07": [8, 1], "pl-b1-03": [8, 4]})
    survey = []
    self_levels = ["A1", "A2", "B1", "A1", "B1", "A1", "A1", "A2"]
    for i in range(8):
        survey.append(SurveyRow(f"P{i + 1:02d}", self_levels[i], sus_score([4, 2, 4, 2, 4, 2, 4, 2, 4, 2]) - i * 2.5,
                                {"GV1": 4, "GV2": 4 + (i % 2), "GV3": 3 + (i % 3), "BC1": 3 + (i % 2), "THU1": 3 + (i % 3), "PL1": 3},
                                {"BC2_SO_LUONG": "vua" if i % 3 else "nhieu", "THU_DA_DOC": "co" if i % 4 else "khong"}, 1))
    log = LogSummary(turns=83, actions=Counter(ok=70, trimmed=6, regen=5, fallback=2), unstructured=3,
                     llm_calls=Counter({1: 76, 2: 7}), regen_events=7,
                     regen_reasons=Counter(question_check=5, json_broken=1, both=1))
    return data, survey, log


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--make-survey", type=Path, help="ghi phiếu nhập trống (CSV, P01..P10) rồi thoát")
    parser.add_argument("--demo", action="store_true", help="báo cáo với dữ liệu GIẢ LẬP, 0 DB")
    parser.add_argument("--emails-file", type=Path)
    parser.add_argument("--survey", type=Path)
    parser.add_argument("--log", type=Path)
    parser.add_argument("--since", type=date.fromisoformat, help="chỉ tính dữ liệu từ ngày này (YYYY-MM-DD, UTC)")
    parser.add_argument("--db", help="tên DB (mặc định: DB trong cấu hình)")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    generated = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")

    if args.make_survey:
        write_survey_template(args.make_survey)
        print(f"Đã ghi phiếu trống: {args.make_survey}")
        return 0
    survey, survey_errors = (parse_survey(args.survey) if args.survey else (None, []))
    if args.demo:
        data, demo_survey, log = demo_data()
        text = render_report(data, survey if survey is not None else demo_survey, survey_errors, log, generated=generated, demo=True)
    else:
        if not args.emails_file:
            parser.error("cần --emails-file (hoặc --demo / --make-survey)")
        cohort = read_emails(args.emails_file)
        import os

        if args.db:
            os.environ["POSTGRES_DB"] = args.db
        from sqlalchemy import create_engine, text as sql_text
        from sqlalchemy.orm import Session

        from app.core.config import get_settings

        get_settings.cache_clear()
        engine = create_engine(get_settings().database_url(), connect_args={"connect_timeout": 5})
        since = datetime.combine(args.since, time.min, tzinfo=UTC) if args.since else None
        try:
            with Session(engine) as db:
                db.execute(sql_text("SET TRANSACTION READ ONLY"))  # chặn mọi ghi ở mức DB
                data = collect(db, cohort, since, datetime.now(UTC))
                db.rollback()
        finally:
            engine.dispose()
        log = None
        if args.log:
            with args.log.open(encoding="utf-8", errors="replace") as f:
                log = parse_log(f, data.session_ids)
        text = render_report(data, survey, survey_errors, log, generated=generated)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
        print(f"Đã ghi báo cáo: {args.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
