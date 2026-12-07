# Phase 2: Basic text-to-SQL

**Goal:** get an LLM to turn a plain-English question into SQL that runs, using the simplest design that could work. Then look honestly at where it breaks.

## How it works

```
question ─┐
          ├─► LLM (1 call) ─► ```sql ...``` ─► extract SQL ─► run READ-ONLY ─► table
schema  ──┘
```

## What you built

| File | What it does |
|---|---|
| `app/config.py` | All settings from environment variables / `.env` (12-factor style) |
| `app/db.py` | Read-only SQLite access with row limit and query timeout; schema helpers |
| `app/llm/base.py` | A provider-neutral interface: `chat(system, messages, tools) -> LLMResponse` |
| `app/llm/ollama_provider.py` | Free local models on your own GPU via Ollama |
| `app/llm/anthropic_provider.py` | Claude via the official Anthropic SDK |
| `app/text2sql.py` | The single-shot pipeline. Try `python -m app.text2sql "your question"` |
| `scripts/try_phase2.py` | Runs 8 sample questions → `reports/phase2_samples.md` |
| `tests/` | 13 unit tests, using a fake "scripted" LLM so they need no GPU or API key |

## Key concepts

1. **Why put the schema in the prompt?** The LLM has never seen your database. The `CREATE TABLE` statements, including the column comments written in Phase 1, tell it what exists.
2. **Defence in depth.** The SQL is checked to start with `SELECT`/`WITH`, *and* the database is opened with `mode=ro` so SQLite itself refuses writes. Even if the check is fooled, nothing can be deleted. (`test_database_is_read_only` proves it.)
3. **Timeouts and row limits.** An LLM can write a query that runs forever or returns a million rows. `set_progress_handler` aborts after 5 seconds, and `fetchmany` caps the rows.
4. **Provider abstraction.** The app never imports `ollama` or `anthropic` directly. Swapping models is one line in `.env`. This is the *Strategy pattern*.
5. **Testing LLM code without an LLM.** `ScriptedLLM` in `tests/conftest.py` replays fixed responses, so tests are fast, free and deterministic.

## Results (local `qwen3-coder` on an RTX 5060 laptop GPU)

6 of 8 sample questions produced a query that ran. The two failures show why we need an agent:

| Question | What went wrong | What an agent could do |
|---|---|---|
| "% of orders in Assam delivered late" | SQL syntax error | Read the error and fix the query |
| "Customers in Bangalore who spent most" | Empty result: the data says **Bengaluru** | Look at the real city values, then retry |

Also, "ran" does not mean "correct". Phase 4 measures correctness properly.

## Run it

```bash
pip install -r requirements.txt
copy .env.example .env                 # macOS/Linux: cp .env.example .env
ollama pull qwen3-coder                # once, if you use Ollama
python -m app.text2sql "Which category has the highest revenue?"
python -m pytest -q
```

## Interview questions you can now answer

- "How do you stop an LLM from deleting your data?" → read-only connection + statement check + timeout + row limit (defence in depth).
- "How do you unit-test code that calls an LLM?" → inject a fake provider (dependency injection), test parsing and plumbing deterministically.
- "Why not just use LangChain?" → for learning and control. The whole pipeline is about 80 lines, and every step is visible and testable.
