# AskData: an AI data analyst agent

Ask a business question in plain English and get the SQL, the answer, and a chart.

> 🚧 Built in public, phase by phase. See [docs/](docs/) for a write-up of every phase.

| Phase | What | Status |
|---|---|---|
| 1 | Data foundation: messy data → cleaned SQLite DB, 15 hand-written SQL analyses | ✅ |
| 2 | Basic text-to-SQL with an LLM (local Ollama or Claude) | ✅ |
| 3 | Tool-using agent + Streamlit chat UI | ✅ |
| 4 | Evaluation benchmark | ⏳ |
| 5 | Guardrails, REST API, tests, CI, Docker | ⏳ |
| 6 | Polish, demo, write-up | ⏳ |

## Demo

https://github.com/rishab2111/askdata-ai-analyst/raw/main/media/phase3/demo.mp4

![AskData answering a question](media/phase3/03_answer.png)

The agent looks up real values before filtering, fixes its own SQL errors, and shows its work (SQL + step-by-step trace):

![SQL and agent trace](media/phase3/02_sql_and_trace.png)

## Phase 1 highlights

![Late deliveries hurt ratings](media/phase1/late_vs_reviews.png)

- 6-table schema (customers, products, orders, order_items, payments, reviews), 22,000 orders over 2024-2025
- 10 kinds of data-quality problems fixed and logged → [reports/data_quality.md](reports/data_quality.md)
- 15 business questions answered in SQL → [reports/phase1_insights.md](reports/phase1_insights.md)

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m data.build              # generate + clean + load the database
python -m scripts.run_analysis    # run the 15 analyses and draw charts
ollama pull qwen3-coder           # free local model (or set LLM_PROVIDER=anthropic in .env)
streamlit run ui/app.py           # chat UI at http://localhost:8501
```
