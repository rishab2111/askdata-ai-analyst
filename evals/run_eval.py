"""
Phase 4: run the agent on the 40-question benchmark and score it.

    python -m evals.run_eval --label baseline
    python -m evals.run_eval --provider anthropic --model claude-opus-5-5 --label claude
    python -m evals.run_eval --ids h01 h02 --label debug

Writes evals/results/<label>.json (every answer, SQL, timing) and <label>.md (summary).
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

import yaml

from app.agent import Agent
from app.config import get_settings
from app.db import run_query
from evals.compare import results_match

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"


def load_questions(path: Path = ROOT / "questions.yaml") -> list[dict]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def evaluate(agent: Agent, questions: list[dict], verbose: bool = True) -> list[dict]:
    rows = []
    for i, q in enumerate(questions, 1):
        gold = run_query(agent.settings.db_path, q["sql"], max_rows=1000).df
        r = agent.ask(q["question"])
        correct = results_match(gold, r.df, ordered=q.get("ordered", False))
        rows.append({
            "id": q["id"], "difficulty": q["difficulty"], "question": q["question"], "correct": correct,
            "answer": r.answer, "sql": r.sql, "gold_sql": q["sql"].strip(),
            "pred_rows": None if r.df is None else r.df.head(200).to_dict("records"),
            "gold_rows": gold.head(10).to_dict("records"),
            "tool_calls": len(r.steps), "sql_errors": sum(1 for s in r.queries if not s["ok"]),
            "llm_calls": r.llm_calls, "latency_s": round(r.latency_s, 2),
            "input_tokens": r.usage.input_tokens, "output_tokens": r.usage.output_tokens,
            "cost_usd": r.cost_usd, "error": r.error,
        })
        if len(rows) >= 3 and all(x["error"] and x["error"].startswith("ConnectionError") for x in rows[-3:]):
            raise SystemExit(f"Aborting: model unreachable ({r.error}). Is Ollama running?")
        if verbose:
            mark = "PASS" if correct else "FAIL"
            print(f"[{i:2d}/{len(questions)}] {mark} {q['id']} {r.latency_s:5.1f}s {len(r.steps)} tools | {q['question'][:70]}",
                  flush=True)
    return rows


def summarize(rows: list[dict]) -> dict:
    def acc(rs):
        return round(100 * sum(r["correct"] for r in rs) / len(rs), 1) if rs else None
    by_diff = {d: acc([r for r in rows if r["difficulty"] == d]) for d in ("easy", "medium", "hard")}
    lat = [r["latency_s"] for r in rows]
    return {
        "n": len(rows), "accuracy_pct": acc(rows), "by_difficulty": by_diff,
        "median_latency_s": round(statistics.median(lat), 1),
        "p90_latency_s": round(sorted(lat)[int(0.9 * (len(lat) - 1))], 1),
        "avg_tool_calls": round(statistics.mean(r["tool_calls"] for r in rows), 2),
        "recovered_from_sql_error": sum(1 for r in rows if r["sql_errors"] and r["correct"]),
        "avg_tokens": round(statistics.mean(r["input_tokens"] + r["output_tokens"] for r in rows)),
        "total_cost_usd": round(sum(r["cost_usd"] for r in rows), 4),
        "agent_errors": sum(1 for r in rows if r["error"]),
    }


def write_report(label: str, model: str, rows: list[dict], summary: dict) -> Path:
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"{label}.json").write_text(json.dumps({"label": label, "model": model, "summary": summary,
                                                        "results": rows}, indent=2, default=str), encoding="utf-8")
    s = summary
    lines = [f"# Eval: {label}", "", f"Model: `{model}` · {time.strftime('%Y-%m-%d')}", "",
             "| Metric | Value |", "|---|---|",
             f"| **Execution accuracy** | **{s['accuracy_pct']}%** ({sum(r['correct'] for r in rows)}/{s['n']}) |",
             f"| Easy / Medium / Hard | {s['by_difficulty']['easy']}% / {s['by_difficulty']['medium']}% / "
             f"{s['by_difficulty']['hard']}% |",
             f"| Median latency (p90) | {s['median_latency_s']}s ({s['p90_latency_s']}s) |",
             f"| Avg tool calls | {s['avg_tool_calls']} |",
             f"| Correct after fixing a SQL error | {s['recovered_from_sql_error']} |",
             f"| Avg tokens / question | {s['avg_tokens']:,} |",
             f"| Total cost | ${s['total_cost_usd']} |", "",
             "## Failures", ""]
    for r in rows:
        if not r["correct"]:
            lines += [f"### {r['id']} ({r['difficulty']}): {r['question']}", "",
                      f"**Agent answer:** {r['answer'][:300]}", "",
                      "Agent SQL:", "```sql", r["sql"] or "-- none", "```", "Gold SQL:", "```sql", r["gold_sql"], "```", ""]
    path = RESULTS / f"{label}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider")
    ap.add_argument("--model")
    ap.add_argument("--label", default="run")
    ap.add_argument("--prompt", choices=["v1", "v2", "v3"], help="agent prompt version")
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--set", default="questions", choices=["questions", "holdout"],
                    help="questions = main 40 (used for tuning); holdout = 10 never used for tuning")
    args = ap.parse_args()
    settings = get_settings(provider=args.provider, model=args.model, prompt_version=args.prompt)
    qs = load_questions(ROOT / f"{args.set}.yaml")
    if args.ids:
        qs = [q for q in qs if q["id"] in args.ids]
    agent = Agent(settings)
    print(f"Evaluating {settings.provider}/{settings.model} (prompt {settings.prompt_version}) on {len(qs)} questions")
    rows = evaluate(agent, qs)
    summary = summarize(rows)
    path = write_report(args.label, f"{settings.provider}/{settings.model} · prompt {settings.prompt_version}", rows, summary)
    print(json.dumps(summary, indent=2))
    print(f"Report: {path}")


if __name__ == "__main__":
    main()
