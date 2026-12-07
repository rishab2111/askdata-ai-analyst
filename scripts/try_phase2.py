"""Run the Phase 2 text-to-SQL on sample questions and save reports/phase2_samples.md."""

from __future__ import annotations

import sys
from pathlib import Path

from app.config import get_settings
from app.llm import get_provider
from app.text2sql import ask

QUESTIONS = [
    "What is total revenue per year?",
    "Which product category has the highest revenue?",
    "How many customers do we have in each region?",
    "What is the average review score for each payment type?",
    "Which 5 cities have the slowest average delivery time in days?",
    "What percentage of orders in Assam were delivered late?",
    "Which customers in Bangalore spent the most?",
    "Compare revenue in the festive months (October and November) of 2025 with the same months in 2024.",
]

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252
    s = get_settings()
    llm = get_provider(s)
    lines = ["# Phase 2 - single-shot text-to-SQL samples", "",
             f"Model: `{s.provider}/{s.model}`. One LLM call per question, no retries.", ""]
    ok = 0
    for q in QUESTIONS:
        r = ask(q, s, llm)
        status = "❌ " + r.error if r.error else ("⚠️ empty result" if r.df is None or r.df.empty else "✅ ran")
        ok += status.startswith("✅")
        print(f"[{r.latency_s:5.1f}s] {status[:60]:60} | {q}")
        lines += [f"## {q}", "", f"**Status:** {status}  ·  {r.latency_s:.1f}s", "", "```sql", r.sql, "```", ""]
        if r.df is not None and not r.df.empty:
            lines += [r.df.head(10).to_markdown(index=False), ""]
    lines.insert(4, f"**{ok}/{len(QUESTIONS)} queries ran and returned rows.** "
                    "\"Ran\" is not the same as \"correct\": Phase 4 measures correctness.\n")
    (ROOT / "reports" / "phase2_samples.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"{ok}/{len(QUESTIONS)} ran")


if __name__ == "__main__":
    main()
