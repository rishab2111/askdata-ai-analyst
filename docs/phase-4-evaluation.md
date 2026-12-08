# Phase 4: Measuring the agent (evals)

**Goal:** replace "the demo looked good" with a number. Build a benchmark, score the agent automatically, and use the score to make decisions: which model, which prompt.

![Eval results](../media/phase4/eval_results.png)

## Result in one line

**gemma4:e4b on a laptop GPU answers 90% of 40 business questions exactly right (80% of the hard ones), in about 10 seconds each, for free.** It beats qwen3-coder (75%, 32s), so gemma4 is now the default.

## What you built

| File | What it does |
|---|---|
| `evals/questions.yaml` | 40 questions (10 easy, 15 medium, 15 hard), each with a hand-checked **gold SQL** query |
| `evals/holdout.yaml` | 10 more questions **never used while tuning**: the overfitting check |
| `evals/compare.py` | Grader: does the agent's result table contain the gold answer? |
| `evals/run_eval.py` | Runs the agent on every question, writes `evals/results/<label>.json` and `.md` |
| `evals/rescore.py` | Re-grades a saved run after a question or grader fix, without calling the model again |
| `evals/plot_results.py` | The chart above |
| `tests/test_compare.py` | Tests for the grader itself (a buggy grader gives meaningless scores) |

```bash
python -m evals.run_eval --model gemma4:e4b --label my-run              # 40 main questions (~7 min)
python -m evals.run_eval --model gemma4:e4b --set holdout --label my-ho  # 10 holdout questions
python -m evals.run_eval --prompt v3 --ids h05 h11 --label debug         # a few questions, other prompt
```

## Key concepts

1. **Execution accuracy.** We don't compare SQL text (there are many correct ways to write a query). We run both queries and compare the **results**. Column names and order don't matter, numbers match within 0.5%, extra columns are allowed, and rows must line up, so swapping two labels still fails.
2. **Gold answers can be wrong too.** Reading the first failures showed that 6 of them were *our* mistakes: an ambiguous question ("cost" is also a column name), a gold query that demanded an ID column, and a grader that rejected `2.5` (percent) when the gold was `0.025` (fraction). Every fix is recorded in a comment in the YAML. **Always read failures before trusting a score.**
3. **Holdout set = overfitting guard.** If you tune the prompt until the 40 known questions pass, you may only be teaching to the test. The 10 holdout questions were written before any tuning and only used to check.
4. **Run it twice.** Two runs of the same setup gave the *same* failures, so the local model is deterministic here and the differences below are real, not noise.
5. **Change one thing at a time.** Prompt versions live side by side in `RULES` in `app/agent.py`, so any of them can be re-run with `--prompt v1|v2|v3`.

## The experiment: does a longer prompt help?

After reading the v1 failures, I added rules to the prompt for each mistake type:

| Prompt | Rules added | Main 40 | Hard 15 | Holdout 10 |
|---|---|---|---|---|
| **v1** | Phase 3 prompt | **90%** (run twice: 90%, 90%) | **80%** | 80% |
| v2 | + delivered-date filter, `product_name` is not unique, `LEFT JOIN` for per-customer averages | 87.5% | 67% | 90% |
| v3 | v2 + "compute ratios inside SQL" | 82.5% (run twice: 82.5%, 82.5%) | 60% | 70% |

Over all 50 questions, v1 and v2 tie (44/50) and v3 is worst (38/50).

**Why did more rules make it worse?** Reading the v3 failures showed the same mistake again and again: the agent **forgot to exclude cancelled orders** from revenue (h01, h11, h14, x02). That rule was already in the prompt. With a 4-billion-parameter model, every extra rule dilutes attention on the core business definitions. Each new rule fixed the question it targeted and broke others.

**Decision:** keep **v1** as the default. It is shorter, cheaper and best on the main set. v2 and v3 stay in the code as evidence.

**What would work better than more prompt text** (future work): put the definition in the data, not the prompt. For example, a `revenue_lines` SQL view that already excludes cancelled orders, so the model can't forget it.

## Model comparison (prompt v1)

| Model | Accuracy | Hard | Median time | Notes |
|---|---|---|---|---|
| **gemma4:e4b** | **90%** | **80%** | **10s** | fits fully in 8 GB VRAM |
| qwen3-coder | 75% | 47% | 32s | partly offloaded to CPU; once hit the 8-step limit |

Easy questions are solved by both models (100%). The difference is all in multi-step questions: joins across 3+ tables, date logic and ratios.

## What still fails (gemma4, v1)

| ID | Question | What went wrong |
|---|---|---|
| m03 | Top 5 products by revenue | Grouped by `product_name`, merging different products that share a name |
| h02 | % of delivered orders in Assam that arrived late | Counted orders with no delivery date in the denominator (38.1% vs 38.4%) |
| h04 | Average delivery days per region, delivered orders | Forgot the `status = 'delivered'` filter |
| h06 | Average orders per customer, per channel | `INNER JOIN` dropped customers with zero orders (5.3 vs 3.9) |
| x06 | Holdout: average spend per customer, per segment | Got the `LEFT JOIN` right but forgot to exclude cancelled orders |
| x09 | Holdout: state with the highest growth | Right answer (Manipur, +67%), but returned every state instead of one row. The grader is strict about this |

These are the classic text-to-SQL mistakes: non-unique keys, missing filters, wrong join type. They are documented here because **knowing exactly where your system fails is worth more than a bigger number.**

## Interview talking points

- "I built a 40-question benchmark with gold SQL and a 10-question holdout, and scored on execution accuracy rather than SQL text."
- "My first score was partly wrong: 6 failures were bugs in my benchmark and grader. I fixed them and documented each one."
- "I tested three prompt versions. Adding rules made a small model *worse*: from 90% to 82.5%. I kept the simplest prompt and wrote down why."
- "I picked the model with data: gemma4 is 15 points more accurate and 3× faster than qwen3-coder on the same GPU."
