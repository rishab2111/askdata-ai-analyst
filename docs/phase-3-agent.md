# Phase 3: From pipeline to agent, plus a chat UI

**Goal:** fix Phase 2's failures by letting the LLM *act*: explore the data, run SQL, read errors, retry, and draw charts. Then put it behind a chat interface.

## Pipeline vs agent

```
Phase 2 (pipeline):   question → LLM → SQL → result                       (fixed path, 1 call)

Phase 3 (agent):      question → LLM ─┬─► distinct_values ─┐
                                      ├─► describe_table  ─┤
                                      ├─► run_sql ─────────┤  results / errors go back to the LLM
                                      └─► make_chart ──────┘
                                ◄─────────── loop until it answers (max 8 steps)
```

The LLM decides **what** to do; our code decides what it is **allowed** to do.

## What you built

| File | What it does |
|---|---|
| `app/tools.py` | 4 tools: JSON-schema definitions (what the LLM sees) + Python implementations (what runs) |
| `app/agent.py` | The agent loop, written by hand: ~60 lines you can explain line by line |
| `app/guardrails.py` | First version of SQL guardrails (keyword check; upgraded in Phase 5) |
| `app/charts.py` | Plotly charts from query results, plus an automatic fallback chart |
| `ui/app.py` | Streamlit chat UI: answer, chart, data table, SQL, step-by-step agent trace, time/tokens/cost |
| `scripts/capture_demo.py` | Drives the UI with Playwright to record the demo video and screenshots automatically |
| `tests/test_agent.py` | 8 tests: exploration, error recovery, blocked writes, step limit, charts, memory |

## Key concepts

1. **Tool calling.** The LLM doesn't run code. It returns a structured request ("call `run_sql` with this SQL"), we run it, and we send the result back. The JSON schema in `TOOL_DEFINITIONS` is the contract.
2. **Errors are information, not crashes.** A SQL error is returned to the LLM as text (`is_error=True`), so it can fix the query. That one design choice fixes the Phase 2 syntax-error failure.
3. **Grounding.** `distinct_values` lets the agent see that "Bangalore" is stored as "Bengaluru". The prompt says *never invent numbers*, and if the model tries to answer before querying, the loop nudges it once to look at the data.
4. **Bounded autonomy.** A max-step limit, a query timeout, a row limit and a read-only connection. An agent without limits is a liability.
5. **Conversation memory.** The last 4 question/answer pairs are sent along, so "and what about 2024?" works.
6. **Don't make the LLM do math.** The SQL was often right, but the model then *misread* the numbers: it said "December was the peak" when the peak was November, and wrote "₹132.6 crore" for ₹1.33 crore. The fix was in code, not in the prompt: `run_sql` now attaches **key facts** computed exactly in Python (highest, lowest, sum, share) and shows money already formatted in lakh/crore, so the model only has to copy them. See `key_facts()` in `app/tools.py`.
7. **Observability.** Every step (tool, arguments, output, time) is recorded and shown in the UI's *Agent trace*. You can't improve what you can't see.

## Before vs after (same local model)

| Question | Phase 2 | Phase 3 |
|---|---|---|
| Customers in **Bangalore** who spent most | empty result | ✅ checked `distinct_values`, used "Bengaluru" |
| % of **Assam** orders delivered late | syntax error | ✅ 37.7% (recovered from its own chart error too) |

**Honest caveat:** the agent's answers are not always right. For example, it sometimes forgets to exclude cancelled orders even when its answer *says* it did. Phase 4 measures how often this happens instead of guessing.

## Run it

```bash
pip install -r requirements.txt
streamlit run ui/app.py
```

## Interview questions you can now answer

- "What's the difference between a chain and an agent?" → a chain has a fixed path; an agent picks its next step from what it observed.
- "How do you stop an agent from looping forever?" → step limit, timeouts, and returning errors as observations so it can converge.
- "Why write the loop yourself instead of using LangChain/LangGraph?" → it's ~60 lines, fully testable with a fake LLM, provider-agnostic, and I can explain every line. Frameworks are worth it when you need their extras (persistence, graphs, many agents).
