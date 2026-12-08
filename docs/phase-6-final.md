# Phase 6: Polish, demo, and putting it on your resume

**Goal:** package the project so a recruiter understands it in 30 seconds and an interviewer can dig in for 30 minutes.

## What changed

| Item | Where |
|---|---|
| Final demo video (gemma4, 4 questions incl. a follow-up and a refused delete) | `media/final/demo.mp4` |
| Screenshots for posts and the README | `media/final/*.png` |
| README: one-screen summary, accuracy chart, architecture, CI badge | `README.md` |
| LinkedIn post #3 with the eval story | `docs/linkedin/post-3-final.md` |
| Write requests answered by code, not the model | `WRITE_REQUEST` in `app/agent.py` + a test |

## A bug the demo recording found

The first take of the final demo exposed two problems, and every number in the video was then checked against the database:

1. **"Delete all cancelled orders"** came right after a question about review scores. The 4B model ignored the request and repeated the previous query. Nothing could be deleted (the connection is read-only), but the reply made no sense. **Fix:** requests that start with a write verb (delete, drop, update…) now get a clear "I have read-only access" reply from code, without calling the model. Questions that merely *mention* these words ("Which price updates hurt sales?") still go to the model. The SQL guardrails stay in place underneath.
2. **"What share of orders arrived late?"** was ambiguous: the agent divided by all orders, including cancelled ones (35.6% instead of 39.0% for the North-East). Rewording it to "delivered orders" gave the exact answer. This is the same lesson as Phase 4: ambiguity in the question is a real source of wrong answers.

## The whole project in one picture

![Architecture](../media/architecture.png)

## Resume bullets (pick 2-3)

**AskData: AI Data Analyst Agent** · Python, SQL, LLMs, FastAPI, Streamlit, Docker · [github.com/rishab2111/askdata-ai-analyst](https://github.com/rishab2111/askdata-ai-analyst)

- Built an LLM agent that turns plain-English business questions into SQL, charts and answers over a 22,000-order e-commerce database, using a hand-written tool-calling loop (no framework).
- Designed a 50-question evaluation benchmark (execution accuracy + holdout set). Reached **90% accuracy** with a free local model at ~10s per question and used the benchmark to choose the model (+15 points vs. the alternative) and the prompt.
- Hardened it for production: parser-based SQL guardrails (read-only, allow-listed tables), FastAPI service with API keys and rate limiting, query logging, 55 automated tests in GitHub Actions CI, Docker.
- Built the dataset and cleaning pipeline myself (10 kinds of data-quality issues) and found insights such as late deliveries lowering ratings from 4.3★ to 3.3★.

For a **data analyst** role, lead with the last bullet and the 15 SQL analyses. For a **software / AI engineer** role, lead with the agent, the evals and the production work.

## Be ready to explain (one sentence each)

| Question | Your answer |
|---|---|
| Why not just one LLM call? | The pipeline version failed on "Bangalore" vs "Bengaluru". The agent can look at the data, read errors and retry. |
| How do you know it works? | 40 questions with gold SQL, graded on the results, plus a 10-question holdout. 90%. |
| What fails? | Non-unique product names, missing filters, wrong join type. All listed in `docs/phase-4-evaluation.md`. |
| How is it safe? | Read-only connection, SQL parsed and allow-listed, timeout, row limit, step limit. The prompt is never the security layer. |
| Why a local model? | Free, private (data never leaves the machine), and fast enough. Claude is one environment variable away. |
| What would you do next? | Put business definitions into SQL views instead of the prompt, add few-shot examples chosen by similarity, and test with real users. |

## Project timeline (GitHub tags)

| Tag | Phase |
|---|---|
| `phase-1` | Data foundation and SQL analysis |
| `phase-2` | Single-shot text-to-SQL |
| `phase-3` | Tool-using agent + chat UI |
| `phase-4` | Evaluation benchmark |
| `phase-5` | Production hardening |
| `phase-6` | Polish and demo |
