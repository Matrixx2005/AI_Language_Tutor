"""Tuần 13 – Lượt 2 (D3 — CLI chỉ đọc, KHÔNG mở endpoint):
Thống kê phân bố trình độ (band A1/A2/B1), phân bố mastery, tỷ lệ lên mức theo tuần và tách theo nhóm tuổi.

Bảo vệ quyền riêng tư:
- k-ẩn danh (k = 5): mọi ô đếm < 5 người in "<5"; không lộ tử số nhỏ qua tỷ lệ phần trăm.
- KHÔNG BAO GIỜ đọc/in user_id hay email ra đầu ra.
- Mặc định loại tài khoản giả lập (`users.is_synthetic = true`); dùng `--include-synthetic` chỉ khi thử nghiệm.
- Mọi tỷ lệ kèm khoảng tin cậy Wilson 95% và cảnh báo `"n < 30: chỉ mang tính tham khảo"` khi cỡ mẫu < 30.
- Hỗ trợ `--csv` và `--demo-sim <N>` (chạy thử trên tập bản ghi giả lập trong bộ nhớ, 0 ghi DB).
"""
from __future__ import annotations

import argparse
import csv
import io
import math
import os
import random
import re
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

LEVELS = ("A1", "A2", "B1")
LEVEL_RANK = {"A1": 1, "A2": 2, "B1": 3}
AGE_GROUPS = ("child", "teen", "adult")
MASTERY_BUCKETS = (
    ("<0.30", 0.0, 0.30),
    ("0.30-0.49", 0.30, 0.50),
    ("0.50-0.74", 0.50, 0.75),
    (">=0.75", 0.75, 1.01),
)
K_ANON = 5
SMALL_SAMPLE_N = 30
Z_95 = 1.959963984540054
_EMAIL_OR_UUID_RE = re.compile(
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class LearnerStatRow:
    """Bản ghi ẩn danh trong bộ nhớ (KHÔNG chứa user_id hay email)."""

    is_synthetic: bool
    age_group: str
    current_level: str
    placement_level: str | None
    weeks_since_join: float
    mean_mastery: float | None


def wilson_ci_95(k: int, n: int, z: float = Z_95) -> tuple[float, float]:
    """Khoảng tin cậy Wilson 95% cho tỷ lệ nhị phân k/n. Trả (low, high) làm tròn 4 chữ số."""
    if n <= 0:
        return (0.0, 0.0)
    k = max(0, min(k, n))
    p = k / n
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * n)) / n)) / denom
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


def mask_count(count: int, k: int = K_ANON) -> str:
    """k-ẩn danh: mọi ô đếm < 5 (kể cả 0..4) đều in '<5' để không lộ nhóm ít người."""
    return f"<{k}" if count < k else str(count)


def format_rate_row(section: str, group: str, label: str, count: int, total: int, k: int = K_ANON) -> dict[str, str]:
    """Định dạng 1 dòng thống kê có k-ẩn danh + Wilson 95% CI + cảnh báo cỡ mẫu nhỏ."""
    masked_n = mask_count(total, k)
    masked_k = mask_count(count, k)
    note = "n < 30: chỉ mang tính tham khảo" if total < SMALL_SAMPLE_N else ""

    # Nếu tổng < k hoặc tử số bị che (0 < count < k) hoặc phần bù (0 < total - count < k) làm lộ ô nhỏ -> che tỷ lệ chính xác
    complement = total - count
    can_show_exact_rate = total >= k and (count >= k) and (complement >= k or complement == 0)
    if not can_show_exact_rate:
        rate_str = "ẩn (k<5)"
        ci_str = "ẩn (k<5)"
    else:
        lo, hi = wilson_ci_95(count, total)
        rate_str = f"{(count / total) * 100:.1f}%"
        ci_str = f"[{lo * 100:.1f}%, {hi * 100:.1f}%]"

    return {
        "section": section,
        "segment": group,
        "metric": label,
        "count": masked_k,
        "total": masked_n,
        "rate": rate_str,
        "wilson_95": ci_str,
        "note": note,
    }


def compute_band_stats(
    rows: list[LearnerStatRow],
    *,
    include_synthetic: bool = False,
    k: int = K_ANON,
) -> list[dict[str, str]]:
    """Hàm thuần tổng hợp thống kê band có lọc is_synthetic và k-ẩn danh."""
    filtered = [r for r in rows if (include_synthetic or not r.is_synthetic)]
    n_all = len(filtered)
    out: list[dict[str, str]] = []

    # 1. Trình độ hiện tại (tất cả người học đã lọc)
    cur_counts = Counter(r.current_level for r in filtered)
    for lv in LEVELS:
        out.append(format_rate_row("current_level", "all", lv, cur_counts.get(lv, 0), n_all, k=k))

    # 2. Kết quả placement gần nhất (chỉ những người đã hoàn thành placement)
    placed = [r for r in filtered if r.placement_level in LEVEL_RANK]
    pl_counts = Counter(r.placement_level for r in placed)
    for lv in LEVELS:
        out.append(format_rate_row("placement_level", "placed_only", lv, pl_counts.get(lv, 0), len(placed), k=k))

    # 3. Phân bố mastery trung bình mỗi người học
    with_m = [r for r in filtered if r.mean_mastery is not None]
    for b_label, lo, hi in MASTERY_BUCKETS:
        c = sum(1 for r in with_m if r.mean_mastery is not None and lo <= r.mean_mastery < hi)
        out.append(format_rate_row("mastery_dist", "with_mastery", b_label, c, len(with_m), k=k))

    # 4. Tỷ lệ đã lên mức so với placement / mức đầu theo tuần hoạt động (chỉ tính người tham gia >= 1 tuần)
    active_1w = [r for r in filtered if r.weeks_since_join >= 1.0]
    leveled_up = sum(
        1
        for r in active_1w
        if LEVEL_RANK.get(r.current_level, 1) > LEVEL_RANK.get(r.placement_level or "A1", 1)
    )
    out.append(format_rate_row("weekly_level_up", "tenure>=1w", "leveled_up", leveled_up, len(active_1w), k=k))

    # 5. Tách trình độ hiện tại theo nhóm tuổi (child / teen / adult)
    for age in AGE_GROUPS:
        sub = [r for r in filtered if r.age_group == age]
        sub_counts = Counter(r.current_level for r in sub)
        for lv in LEVELS:
            out.append(format_rate_row("by_age_group", age, lv, sub_counts.get(lv, 0), len(sub), k=k))

    return out


def fetch_rows_from_db(db_name: str | None = None) -> list[LearnerStatRow]:
    if db_name:
        os.environ["POSTGRES_DB"] = db_name
    from sqlalchemy import create_engine, func, select
    from sqlalchemy.orm import Session

    from app.core import limits as limits_module
    from app.core.config import get_settings
    from app.models import LearnerProfile, PlacementResult, TopicMastery, User

    get_settings.cache_clear()
    settings = get_settings()
    engine = create_engine(settings.database_url(test=False), connect_args={"connect_timeout": 5})
    now = limits_module.utcnow()
    try:
        with Session(engine) as db:
            # Không select email ra ngoài cấu trúc thống kê; chỉ ghép bảng theo khóa nội bộ trong phiên đọc
            user_rows = db.execute(
                select(
                    User.user_id,
                    User.is_synthetic,
                    User.created_at,
                    LearnerProfile.age_group,
                    LearnerProfile.current_level_code,
                ).outerjoin(LearnerProfile, LearnerProfile.user_id == User.user_id)
            ).all()

            mastery_avg = dict(
                db.execute(
                    select(TopicMastery.user_id, func.avg(TopicMastery.mastery)).group_by(TopicMastery.user_id)
                ).all()
            )

            latest_placement: dict[object, str] = {}
            for uid, lvl in db.execute(
                select(PlacementResult.user_id, PlacementResult.level_code)
                .where(PlacementResult.status == "completed")
                .order_by(PlacementResult.completed_at.desc(), PlacementResult.started_at.desc())
            ).all():
                if uid not in latest_placement and lvl:
                    latest_placement[uid] = str(lvl)

            stat_rows: list[LearnerStatRow] = []
            for uid, is_syn, created_at, age, cur_lvl in user_rows:
                weeks = max(0.0, (now - (created_at or now)).total_seconds() / (86400.0 * 7.0))
                avg_m = mastery_avg.get(uid)
                stat_rows.append(
                    LearnerStatRow(
                        is_synthetic=bool(is_syn),
                        age_group=str(age or "adult"),
                        current_level=str(cur_lvl or "A1"),
                        placement_level=latest_placement.get(uid),
                        weeks_since_join=weeks,
                        mean_mastery=float(avg_m) if avg_m is not None else None,
                    )
                )
            return stat_rows
    finally:
        engine.dispose()


def generate_simulated_cohort(n: int = 90, seed: int = 20261205) -> list[LearnerStatRow]:
    """Sinh tập bản ghi giả lập trong bộ nhớ (để minh họa báo cáo mẫu, KHÔNG phải dữ liệu người thật)."""
    rng = random.Random(seed)
    rows: list[LearnerStatRow] = []
    for _ in range(n):
        age = rng.choices(AGE_GROUPS, weights=(0.30, 0.30, 0.40), k=1)[0]
        pl = rng.choices(LEVELS, weights=(0.45, 0.38, 0.17), k=1)[0]
        weeks = rng.uniform(0.5, 6.0)
        up = weeks >= 2.0 and pl != "B1" and rng.random() < 0.28
        cur = LEVELS[min(2, LEVELS.index(pl) + (1 if up else 0))]
        m = min(1.0, max(0.05, rng.gauss(0.54, 0.22)))
        rows.append(
            LearnerStatRow(
                is_synthetic=False,
                age_group=age,
                current_level=cur,
                placement_level=pl if rng.random() < 0.85 else None,
                weeks_since_join=weeks,
                mean_mastery=m,
            )
        )
    return rows


def render_output(table_rows: list[dict[str, str]], *, as_csv: bool = False, header_note: str = "") -> str:
    cols = ("section", "segment", "metric", "count", "total", "rate", "wilson_95", "note")
    if as_csv:
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
        writer.writeheader()
        writer.writerows(table_rows)
        text = buf.getvalue()
    else:
        lines = []
        if header_note:
            lines.append(header_note)
            lines.append("-" * 98)
        lines.append(
            f"{'Mục':<17} {'Nhóm':<13} {'Nhãn':<11} {'Số người':>8} {'Tổng':>8} {'Tỷ lệ':>11} {'Wilson 95%':<18} Ghi chú"
        )
        lines.append("-" * 98)
        for r in table_rows:
            lines.append(
                f"{r['section']:<17} {r['segment']:<13} {r['metric']:<11} "
                f"{r['count']:>8} {r['total']:>8} {r['rate']:>11} {r['wilson_95']:<18} {r['note']}"
            )
        text = "\n".join(lines) + "\n"

    # Chốt chặn cuối: đảm bảo đầu ra không bao giờ lọt email hay UUID
    assert not _EMAIL_OR_UUID_RE.search(text), "Phát hiện định danh cá nhân trong đầu ra band_stats!"
    return text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", help="tên DB PostgreSQL cần đọc (chỉ đọc)")
    parser.add_argument("--include-synthetic", action="store_true", help="gộp cả tài khoản is_synthetic=true (chỉ để thử)")
    parser.add_argument("--demo-sim", type=int, default=0, help="chạy trên N người học giả lập trong bộ nhớ (không đọc người thật)")
    parser.add_argument("--seed", type=int, default=20261205)
    parser.add_argument("--csv", action="store_true", help="xuất định dạng CSV")
    args = parser.parse_args(argv)

    if args.demo_sim > 0:
        raw_rows = generate_simulated_cohort(n=args.demo_sim, seed=args.seed)
        note = (
            f"[MÔ PHỎNG TRÊN NGƯỜI HỌC GIẢ LẬP: N={args.demo_sim}, seed={args.seed} — KHÔNG PHẢI DỮ LIỆU NGƯỜI THẬT] "
            f"k-ẩn danh (k={K_ANON})"
        )
    else:
        raw_rows = fetch_rows_from_db(args.db)
        mode = "gồm cả synthetic (CHỈ ĐỂ THỬ)" if args.include_synthetic else "đã loại is_synthetic=true"
        note = f"[THỐNG KÊ DB CHỈ ĐỌC ({args.db or 'mặc định'}) · {mode} · k-ẩn danh (k={K_ANON})]"

    stats = compute_band_stats(raw_rows, include_synthetic=args.include_synthetic)
    sys.stdout.write(render_output(stats, as_csv=args.csv, header_note=note))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
