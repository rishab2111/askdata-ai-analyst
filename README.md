# AskData: an AI data analyst agent

[![CI](https://github.com/rishab2111/askdata-ai-analyst/actions/workflows/ci.yml/badge.svg)](https://github.com/rishab2111/askdata-ai-analyst/actions/workflows/ci.yml)

Ask a business question in plain English, about the built-in demo store **or your own files** (spreadsheets, PDFs, databases, JSON and 20+ more formats). AskData explores the data, writes and runs the SQL, fixes its own mistakes, and answers with numbers and a chart. It runs on a **free local LLM on a laptop GPU**, or on Claude with one setting.

**90% execution accuracy** on a 40-question benchmark · **~10 s per question** · **upload your own data** · **read-only by design** · **66 automated tests in CI**

https://github.com/rishab2111/askdata-ai-analyst/raw/main/media/final/demo.mp4

![AskData answering a question](media/final/02_answer.png)

## How it works

![Architecture](media/architecture.png)

1. The **agent loop** (`app/agent.py`, hand-written, no framework) sends the question and the schema to the LLM.
2. The LLM calls **tools**: look up real values (`Bangalore` is stored as `Bengaluru`), inspect a table, run SQL, draw a chart.
3. Every query passes **guardrails**: parsed with sqlglot, one read-only `SELECT`, allow-listed tables only, 5-second timeout, row limit.
4. **Key facts** (max, min, totals, shares) are computed in Python, so the model never does arithmetic itself.
5. The answer, SQL, chart and a step-by-step trace are shown in the **Streamlit UI** or returned by the **REST API**, and every interaction is logged.

![SQL and agent trace](media/final/02_sql_and_trace.png)

## Bring your own data

Switch the sidebar to **My files** and upload any file that holds a table: CSV, Excel (every sheet becomes a table), OpenDocument, JSON, XML, HTML, Markdown, Parquet, Feather, SQLite, Stata, SAS, SPSS, tables inside PDF, Word and PowerPoint files, or a ZIP of them. The format is detected from the contents. AskData cleans them on the way in (₹/%/comma numbers, any date format, messy headers), shows you what it built, suggests questions, and then answers with SQL, numbers and charts. Files stay on your computer. Details: [docs/phase-7-your-own-data.md](docs/phase-7-your-own-data.md).

| Upload | Your data is ready | Ask anything |
|---|---|---|
| ![Upload](media/upload/01_upload.png) | ![Ready](media/upload/02_data_ready.png) | ![Answer](media/upload/04_excel_two_sheets.png) |

## How accurate is it?

![Eval results](media/phase4/eval_results.png)

- 40 business questions (easy / medium / hard) with hand-checked gold SQL, graded on the **results**, plus a 10-question **holdout** set never used for tuning.
- gemma4:e4b scores **90%** (80% on hard questions) at about 10 s per question; qwen3-coder scores 75% at 32 s.
- Adding more rules to the prompt made the small model *worse* (90% → 82.5%), so the simplest prompt stayed. Full write-up: [docs/phase-4-evaluation.md](docs/phase-4-evaluation.md).

## Built in 7 phases

Each phase is a git tag with its own write-up, so you can follow how the project grew.

| Phase | What | Write-up |
|---|---|---|
| 1 | Synthetic messy e-commerce data → cleaned SQLite DB (6 tables, 22,000 orders), 15 SQL analyses | [phase-1](docs/phase-1-data-foundation.md) |
| 2 | Single-shot text-to-SQL with pluggable LLM providers (Ollama / Claude) | [phase-2](docs/phase-2-text-to-sql.md) |
| 3 | Tool-using agent, self-correction, charts, Streamlit chat UI | [phase-3](docs/phase-3-agent.md) |
| 4 | Evaluation benchmark, model and prompt comparison | [phase-4](docs/phase-4-evaluation.md) |
| 5 | Parser-based SQL guardrails, FastAPI, query logging, CI, Docker | [phase-5](docs/phase-5-production.md) |
| 6 | Final demo, polish, write-up | [phase-6](docs/phase-6-final.md) |
| 7 | Upload your own files (CSV, Excel, JSON, Parquet), redesigned UI | [phase-7](docs/phase-7-your-own-data.md) |

## Business insights from the data (Phase 1)

![Late deliveries hurt ratings](media/phase1/late_vs_reviews.png)

- Late orders average **3.3★** vs **4.3★** for on-time orders; the North-East has the most late deliveries.
- Referral customers place about **3× more orders** than paid-ads customers.
- October-November (festive season) revenue is about **1.9×** a normal month.
- 10 kinds of data-quality problems fixed and logged → [reports/data_quality.md](reports/data_quality.md)

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate                  # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m data.build                    # generate + clean + load the database
ollama pull gemma4:e4b                  # free local model (or set LLM_PROVIDER=anthropic in .env)
streamlit run ui/app.py                 # chat UI at http://localhost:8501
```

More:

```bash
uvicorn app.api:app                     # REST API, docs at http://localhost:8000/docs
python -m evals.run_eval --label mine   # score the agent on the benchmark (~7 min on a laptop GPU)
pytest -q                               # 66 tests, no GPU or API key needed (scripted fake LLM)
docker compose up --build               # API + UI in containers
```

## Tech stack

Python · SQLite · SQL · pandas + pdfplumber (CSV, Excel, PDF, Word, SQLite, JSON… loading) · Ollama (gemma4, qwen3-coder) · Anthropic Claude API · sqlglot · pandas · Plotly · Streamlit · FastAPI · pytest · GitHub Actions · Docker · Playwright (demo recording)

## Project layout

```
app/        agent loop, tools, guardrails, LLM providers, API, query log, file uploads
data/       data generator + cleaning pipeline
evals/      benchmark questions, grader, runner, saved results
ui/         Streamlit chat app
sql/        the 15 hand-written analysis queries
docs/       one write-up per phase (+ LinkedIn post drafts)
media/      charts, screenshots, demo videos
tests/      66 tests (agent, guardrails, API, grader, uploads, data)
```
