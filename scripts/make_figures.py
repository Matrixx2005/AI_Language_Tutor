"""Tuần 7B — sinh hình SVG cho luận văn từ các file kết quả (không cần thư viện vẽ). Ghi vào docs/figures/.

Mỗi hình: cột = giá trị trung bình, vạch = CI 95% bootstrap; nhãn số in trên cột (không chỉ dựa vào màu).
"""
from __future__ import annotations

import json
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
EXP = ROOT / "experiments"
OUT = ROOT / "docs" / "figures"
COLORS = ["#2f6b4f", "#1d5fa8", "#b4530a", "#6b4f3a"]


def bar_chart(title: str, groups: list[str], series: list[tuple[str, list[tuple[float, float, float] | None]]], ymax: float = 1.0,
              unit: str = "", fmt: str = "{:.2f}") -> str:
    """groups: nhãn trục x; series: (tên, [(mean, lo, hi) | None theo từng group])."""
    W, H, L, B, T = 720, 380, 60, 70, 50
    plot_w, plot_h = W - L - 20, H - B - T
    n_g, n_s = len(groups), len(series)
    gw = plot_w / n_g
    bw = gw * 0.7 / n_s
    y = lambda v: T + plot_h * (1 - v / ymax)  # noqa: E731
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Arial, sans-serif" font-size="12">',
           f'<title>{escape(title)}</title><rect width="100%" height="100%" fill="#ffffff"/>',
           f'<text x="{W / 2}" y="24" text-anchor="middle" font-size="15" font-weight="bold">{escape(title)}</text>']
    for i in range(6):
        v = ymax * i / 5
        out.append(f'<line x1="{L}" x2="{W - 20}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="#e5e5e5"/>'
                   f'<text x="{L - 6}" y="{y(v) + 4:.1f}" text-anchor="end" fill="#444">{fmt.format(v)}{unit}</text>')
    for gi, g in enumerate(groups):
        out.append(f'<text x="{L + gi * gw + gw / 2:.1f}" y="{H - B + 18}" text-anchor="middle" fill="#222">{escape(g)}</text>')
        for si, (_, values) in enumerate(series):
            val = values[gi]
            if val is None:
                continue
            m, lo, hi = val
            x = L + gi * gw + gw * 0.15 + si * bw
            out.append(f'<rect x="{x:.1f}" y="{y(m):.1f}" width="{bw - 3:.1f}" height="{y(0) - y(m):.1f}" fill="{COLORS[si % 4]}"/>')
            cx = x + (bw - 3) / 2
            out.append(f'<line x1="{cx:.1f}" x2="{cx:.1f}" y1="{y(hi):.1f}" y2="{y(lo):.1f}" stroke="#111" stroke-width="1.5"/>'
                       f'<line x1="{cx - 5:.1f}" x2="{cx + 5:.1f}" y1="{y(hi):.1f}" y2="{y(hi):.1f}" stroke="#111"/>'
                       f'<line x1="{cx - 5:.1f}" x2="{cx + 5:.1f}" y1="{y(lo):.1f}" y2="{y(lo):.1f}" stroke="#111"/>'
                       f'<text x="{cx:.1f}" y="{y(hi) - 5:.1f}" text-anchor="middle" font-size="11">{fmt.format(m)}</text>')
    for si, (name, _) in enumerate(series):
        lx = L + si * 170
        out.append(f'<rect x="{lx}" y="{H - 28}" width="12" height="12" fill="{COLORS[si % 4]}"/>'
                   f'<text x="{lx + 18}" y="{H - 18}">{escape(name)}</text>')
    out.append(f'<line x1="{L}" x2="{W - 20}" y1="{y(0):.1f}" y2="{y(0):.1f}" stroke="#333"/></svg>')
    return "\n".join(out)


def ci(d: dict) -> tuple[float, float, float]:
    return (d["mean"], d["ci95"][0], d["ci95"][1])


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    b1 = json.loads((EXP / "b1_test_decision.json").read_text(encoding="utf-8"))["per_method"]
    methods = ["bm25", "dense", "hybrid"]
    (OUT / "fig1_retrieval_test.svg").write_text(bar_chart(
        "Hình 1. Truy xuất trên test split (n = 28 truy vấn có đáp án)", ["BM25", "Dense (BGE-M3)", "Hybrid (RRF)"],
        [(k.upper().replace("RECALL", "Recall"), [ci(b1[m][k]) for m in methods]) for k in ("recall@1", "recall@3", "mrr@10")]), encoding="utf-8")

    b2 = json.loads(sorted(EXP.glob("answers_test_*.json"))[0].read_text(encoding="utf-8"))["analysis"]["by_mode"]
    modes = ["llm_only", "dense", "hybrid"]
    (OUT / "fig2_answers_test.svg").write_text(bar_chart(
        "Hình 2. Câu trả lời gia sư trên test split (Gemini, 31 truy vấn × 3 chế độ)", ["LLM-only", "Dense", "Hybrid"],
        [("Trích dẫn đúng bài vàng", [ci(b2[m]["gold_cited"]) for m in modes]),
         ("Có trích dẫn hợp lệ", [ci(b2[m]["has_valid_citation"]) for m in modes]),
         ("Từ chối nhầm (có đáp án)", [ci(b2[m]["false_refusal_on_answerable"]) for m in modes])]), encoding="utf-8")

    load = json.loads(sorted(EXP.glob("load_2*.json"))[-1].read_text(encoding="utf-8"))
    levels = load["levels"]
    chat = "POST chat (hybrid, fake)"
    p = lambda lv, key: lv["by_endpoint"][chat][key] / 1000  # noqa: E731
    top = max(p(lv, "p99_ms") for lv in levels) * 1.15
    (OUT / "fig3_load_chat_latency.svg").write_text(bar_chart(
        "Hình 3. Độ trễ chat (LLM giả, hybrid) theo số người dùng đồng thời — máy cá nhân CPU",
        [f"{lv['users']} người" for lv in levels],
        [("p50", [(p(lv, "p50_ms"), p(lv, "p50_ms"), p(lv, "p50_ms")) for lv in levels]),
         ("p95", [(p(lv, "p95_ms"), p(lv, "p95_ms"), p(lv, "p95_ms")) for lv in levels]),
         ("p99", [(p(lv, "p99_ms"), p(lv, "p99_ms"), p(lv, "p99_ms")) for lv in levels])], ymax=top, unit=" s", fmt="{:.1f}"), encoding="utf-8")
    print("Đã ghi", sorted(f.name for f in OUT.glob("*.svg")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
