"""Ngân sách Gemini Tuần 7: ≤ 150 lời gọi THẬT, đếm bằng bảng llm_usage (cả DB chính lẫn DB test).

  python scripts/week7_budget.py --init    # ghi mốc đầu tuần (một lần; từ chối ghi đè)
  python scripts/week7_budget.py           # đã dùng / còn lại

Đã dùng = tổng `calls` hiện tại − mốc (mỗi DB). Script đánh giá gọi `remaining()` và từ chối chạy nếu kế hoạch vượt phần còn lại.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

BUDGET = 150
LEDGER = ROOT / "experiments" / "week7_llm_budget.json"


def totals() -> dict[str, int]:
    from sqlalchemy import create_engine, func, select

    from app.core.config import get_settings
    from app.models import LlmUsage

    out = {}
    for name, test in (("main", False), ("test", True)):
        engine = create_engine(get_settings().database_url(test=test))
        with engine.connect() as conn:
            out[name] = int(conn.execute(select(func.coalesce(func.sum(LlmUsage.calls), 0))).scalar() or 0)
        engine.dispose()
    return out


def used() -> int:
    if not LEDGER.exists():
        raise SystemExit("Chưa có mốc ngân sách — chạy: python scripts/week7_budget.py --init")
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    base, now = ledger["baseline"], totals()
    # "adjustments": lời gọi thật đã xảy ra nhưng dòng llm_usage bị xóa nhầm (lỗi dọn dẹp, đã sửa) — ghi kèm bằng chứng.
    return sum(max(0, now[k] - base.get(k, 0)) for k in now) + sum(a["calls"] for a in ledger.get("adjustments", []))


def remaining() -> int:
    return BUDGET - used()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--init", action="store_true")
    args = parser.parse_args()
    if args.init:
        if LEDGER.exists():
            print("TỪ CHỐI: đã có mốc ngân sách.", file=sys.stderr)
            return 2
        from datetime import datetime, timezone

        LEDGER.write_text(json.dumps({"budget": BUDGET, "baseline": totals(), "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
                                     indent=2) + "\n", encoding="utf-8")
    print(f"Tuần 7: đã dùng {used()}/{BUDGET} lời gọi Gemini thật (llm_usage), còn {remaining()}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
