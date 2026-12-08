"""
Re-grade a saved run against the CURRENT questions.yaml without calling the model again.
Used after fixing bugs in the benchmark itself (see docs/phase-4-evaluation.md).

    python -m evals.rescore qwen3-coder --out qwen3-coder-v2
"""

from __future__ import annotations

import argparse
import json

import pandas as pd

from app.config import get_settings
from app.db import run_query
from evals.compare import results_match
from evals.run_eval import RESULTS, ROOT, load_questions, summarize, write_report


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("label")
    ap.add_argument("--out", help="new label (default: overwrite the run)")
    args = ap.parse_args()
    run = json.loads((RESULTS / f"{args.label}.json").read_text(encoding="utf-8"))
    qs = {q["id"]: q for f in ("questions", "holdout") for q in load_questions(ROOT / f"{f}.yaml")}
    db = get_settings().db_path
    rows = []
    for r in run["results"]:
        q = qs[r["id"]]
        if True:  # re-grade every answer: the questions OR the grader may have changed
            gold = run_query(db, q["sql"], max_rows=1000).df
            pred = None if r["pred_rows"] is None else pd.DataFrame(r["pred_rows"])
            new = results_match(gold, pred, q.get("ordered", False))
            if pred is not None and len(pred) == 10 and len(gold) > 10:
                new = r["correct"]  # early runs saved only 10 rows: keep the live grade
            if new != r["correct"]:
                print(f"{r['id']}: {r['correct']} -> {new}")
            r = {**r, "correct": new, "gold_sql": q["sql"].strip(), "question": q["question"],
                 "rescored": True}
        rows.append(r)
    summary = summarize(rows)
    print(f"{args.label}: {summary['accuracy_pct']}%")
    model = run["model"].split(" (re-graded")[0]
    write_report(args.out or args.label, model + " (re-graded)", rows, summary)


if __name__ == "__main__":
    main()
