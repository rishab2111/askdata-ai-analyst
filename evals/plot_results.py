"""Compare eval runs in one chart:  python -m evals.plot_results gemma4-e4b qwen3-coder --out media/phase4"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
COLORS = ["#4F46E5", "#E11D48", "#0EA5E9", "#F59E0B"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("labels", nargs="+")
    ap.add_argument("--names", nargs="*", help="display names, same order as labels")
    ap.add_argument("--out", default="media/phase4")
    ap.add_argument("--title", default="How often does the agent get the right answer?")
    args = ap.parse_args()
    runs = [json.loads((ROOT / "evals" / "results" / f"{lb}.json").read_text(encoding="utf-8")) for lb in args.labels]
    names = args.names or [r["model"].split("/")[-1] for r in runs]
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "figure.dpi": 150})

    groups = ["Overall", "Easy", "Medium", "Hard"]
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(12, 5), gridspec_kw={"width_ratios": [3, 1.3]})
    w = 0.8 / len(runs)
    for i, (r, n) in enumerate(zip(runs, names)):
        s = r["summary"]
        vals = [s["accuracy_pct"]] + [s["by_difficulty"][d] for d in ("easy", "medium", "hard")]
        xs = [g + (i - (len(runs) - 1) / 2) * w for g in range(len(groups))]
        bars = ax.bar(xs, vals, w * 0.92, color=COLORS[i % 4], label=n)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 1.2, f"{v:.0f}", ha="center", fontsize=8.5)
    ax.set_xticks(range(len(groups)), groups)
    ax.set_ylim(0, 110)
    ax.set_ylabel("Execution accuracy (%)")
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=min(len(runs), 4), fontsize=9)
    ax.set_title(args.title, loc="left", fontsize=14, fontweight="bold", pad=22)
    ax.text(0, 1.02, f"{runs[0]['summary']['n']} business questions with hand-verified answers · local GPU (RTX 5060)",
            transform=ax.transAxes, fontsize=10, color="#555")

    lat = [r["summary"]["median_latency_s"] for r in runs]
    bars = ax2.barh(names, lat, color=[COLORS[i % 4] for i in range(len(runs))])
    for b, v in zip(bars, lat):
        ax2.text(b.get_width() + 0.5, b.get_y() + b.get_height() / 2, f"{v:.0f}s", va="center")
    ax2.set_title("Median time per question", loc="left", fontsize=12, fontweight="bold")
    ax2.invert_yaxis()
    for a in (ax, ax2):
        for s in ("top", "right"):
            a.spines[s].set_visible(False)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(out / "eval_results.png")
    print(f"saved {out / 'eval_results.png'}")


if __name__ == "__main__":
    main()
