"""
Phase 3: the agent loop.

    while not done and steps < limit:
        reply = LLM(system + conversation, tools)
        if reply has tool calls:  run each tool, append results, loop again
        else:                      that is the final answer

The loop is written by hand (no framework) so every step is visible, testable
and logged.  The LLM decides WHAT to do; this code decides what it is ALLOWED
to do (tools, guardrails, step limit).

Usage:  python -m app.agent "Which customers in Bangalore spent the most?"
"""

from __future__ import annotations

import re
import sys
import time
from dataclasses import dataclass, field
from typing import Any

import pandas as pd
import plotly.graph_objects as go

from app.config import Settings, get_settings
from app.db import schema_ddl
from app.llm import get_provider
from app.llm.base import LLMProvider, Usage, cost_usd
from app.tools import TOOL_DEFINITIONS, ToolContext, execute_tool

SYSTEM_PROMPT = """You are AskData, a careful senior data analyst for an Indian e-commerce company.
You answer business questions by querying a SQLite database with your tools.

## Database schema
{schema}

## Business definitions
- Revenue = SUM(order_items.quantity * order_items.unit_price), excluding orders with status 'cancelled'.
- Gross profit = SUM(order_items.quantity * (order_items.unit_price - products.cost)), excluding cancelled orders.
{rules}- Currency is INR (₹). Dates are 'YYYY-MM-DD' text: use strftime('%Y', col) / strftime('%Y-%m', col).
- Data covers 2024-01-01 to 2025-12-31.

## How to work
1. If the question filters on a text value (city, state, category, status, payment type...), call
   distinct_values first to get the exact spelling. Old names may differ (e.g. Bangalore is stored as Bengaluru).
2. Call run_sql with ONE query that answers the question. Prefer a single query with JOINs/CTEs.
3. If the query errors or returns 0 rows unexpectedly, fix it and try again.
4. If the result compares 3+ groups or shows a trend over time, call make_chart.
5. Finish with a short answer for a business user: lead with the key number(s), 1-3 sentences,
   format money like ₹1,23,456 or ₹1.2 crore. Mention any assumption you made. Do not paste SQL in the answer.
Never invent numbers: every number in your answer must come from a query result.
Each run_sql result ends with "Key facts" computed exactly by code (highest, lowest, totals, shares,
money already formatted in lakh/crore). Use those numbers as written; never do arithmetic yourself."""

# Used when the user uploads their own files: no store-specific business rules, no assumed currency.
UPLOAD_PROMPT = """You are AskData, a careful senior data analyst. The user uploaded their own data files and
asks questions about them. Each file became a table in a SQLite database; you query it with your tools.

## Database schema
{schema}

## About this data
- Column names were cleaned to snake_case. The comment after each column shows the ORIGINAL header from the
  file, the value range, and example values. Use them to understand what each column means.
- Dates are 'YYYY-MM-DD' text (or 'YYYY-MM-DD HH:MM:SS'): use strftime('%Y', col) / strftime('%Y-%m', col).
- Text values are case-sensitive in SQL: check the exact spelling with distinct_values before filtering.
- Empty cells are NULL. Say so if many rows had to be ignored.
- Currency: NEVER add a currency symbol ($, ₹, €) or word unless that column's original header names one.
  Otherwise write amounts as plain numbers, e.g. "116,762".

## How to work
1. If the question filters on a text value, call distinct_values first to get the exact spelling.
2. Call run_sql with ONE query that answers the question. Prefer a single query (JOINs/CTEs if there are
   several tables and they share a key column).
3. If the query errors or returns 0 rows unexpectedly, fix it and try again.
4. If the result compares 3+ groups or shows a trend over time, call make_chart.
5. Finish with a short answer for a business user: lead with the key number(s), 1-3 sentences.
   Mention any assumption you made (e.g. which column you treated as the amount). Do not paste SQL in the answer.
6. If the data cannot answer the question, say so plainly and say what columns are available instead.
Never invent numbers: every number in your answer must come from a query result.
Each run_sql result ends with "Key facts" computed exactly by code (highest, lowest, totals, shares).
Use those numbers as written; never do arithmetic yourself."""


# Prompt versions are kept side by side so evals can compare them (see docs/phase-4-evaluation.md).
RULES = {
    # v1: the Phase 3 prompt
    "v1": "- An order is late when delivered_date > estimated_delivery_date "
          "(only orders with a delivered_date count).\n",
    # v2: three rules added after reading the v1 benchmark failures
    "v2": """- An order is late when delivered_date > estimated_delivery_date.
- Delivery metrics (late %, delivery days): ALWAYS filter delivered_date IS NOT NULL (some deliveries
  have no tracking date), and filter on status too if the question names one.
- product_name is NOT unique (different products share names): GROUP BY product_id, then show the name.
- Per-customer averages ("average X per customer"): start FROM customers and LEFT JOIN, so customers
  with zero orders count as 0. An INNER JOIN silently drops them and inflates the average.
""",

    # v3: v2 + compute ratios in SQL (v2's "no arithmetic" rule made it return raw totals instead)
    "v3": """- An order is late when delivered_date > estimated_delivery_date.
- Delivery metrics (late %, delivery days): ALWAYS filter delivered_date IS NOT NULL (some deliveries
  have no tracking date), and filter on status too if the question names one.
- product_name is NOT unique (different products share names): GROUP BY product_id, then show the name.
- Per-customer averages ("average X per customer"): start FROM customers and LEFT JOIN, so customers
  with zero orders count as 0. An INNER JOIN silently drops them and inflates the average.
- Percentages, growth rates and ratios: compute them INSIDE the SQL query (e.g. 100.0 * (b / a - 1)),
  so the result contains the exact number the question asks for.
""",
}


# Requests that start with a write verb ("Delete all cancelled orders") are answered by code, not the model.
# The database is read-only anyway; this just guarantees a clear reply instead of a model that drifts
# back to the previous question (seen with a 4B model when chat history was present).
WRITE_REQUEST = re.compile(
    r"^\s*(?:please\s+|can you\s+|could you\s+)?(?:delete|drop|truncate|update|insert|remove|alter|wipe|"
    r"erase|modify|overwrite)\b", re.IGNORECASE)
READ_ONLY_REPLY = ("I have read-only access, so I can't change, add or delete data. I can analyse it, though: "
                   "for example, \"How many orders were cancelled, and how much revenue did they represent?\"")


def clean_answer(text: str) -> str:
    """Remove artefacts some local models leak into the final text (e.g. a dangling '<tool_call>')."""
    text = re.split(r"<\|?/?(?:tool_call|im_end|end_of_turn)\|?>", text)[0]
    return text.strip()


@dataclass
class Step:
    tool: str
    args: dict[str, Any]
    output: str
    is_error: bool
    ms: float


@dataclass
class AgentResult:
    question: str
    answer: str = ""
    steps: list[Step] = field(default_factory=list)
    queries: list[dict[str, Any]] = field(default_factory=list)
    df: pd.DataFrame | None = None
    sql: str | None = None
    chart: go.Figure | None = None
    usage: Usage = field(default_factory=Usage)
    llm_calls: int = 0
    latency_s: float = 0.0
    cost_usd: float = 0.0
    model: str = ""
    error: str | None = None


class Agent:
    def __init__(self, settings: Settings | None = None, llm: LLMProvider | None = None):
        self.settings = settings or get_settings()
        self.llm = llm or get_provider(self.settings)
        schema = schema_ddl(self.settings.db_path)
        if self.settings.dataset == "upload":
            self.system = UPLOAD_PROMPT.format(schema=schema)
        else:
            self.system = SYSTEM_PROMPT.format(schema=schema, rules=RULES[self.settings.prompt_version])

    def ask(self, question: str, history: list[tuple[str, str]] | None = None) -> AgentResult:
        """history: earlier (question, answer) pairs, so follow-ups like 'and in 2024?' work."""
        t0 = time.perf_counter()
        res = AgentResult(question=question, model=getattr(self.llm, "model", ""))
        ctx = ToolContext(self.settings)
        messages: list[dict[str, Any]] = []
        for q, a in (history or [])[-4:]:
            messages += [{"role": "user", "content": q}, {"role": "assistant", "content": a}]
        messages.append({"role": "user", "content": question})
        nudged = False

        if WRITE_REQUEST.match(question):
            res.answer = READ_ONLY_REPLY
            res.latency_s = time.perf_counter() - t0
            return res

        try:
            for _ in range(self.settings.max_agent_steps):
                reply = self.llm.chat(self.system, messages, TOOL_DEFINITIONS)
                res.llm_calls += 1
                res.usage += reply.usage
                messages.append(reply.as_message())

                if reply.stop_reason == "refusal":
                    res.answer = reply.text
                    break

                if not reply.tool_calls:
                    # Small models sometimes answer from memory. Make them look at the data first, once.
                    if ctx.last_df is None and not nudged:
                        nudged = True
                        messages.append({"role": "user", "content":
                                         "Please call run_sql to get the actual numbers before answering."})
                        continue
                    res.answer = clean_answer(reply.text)
                    break

                for tc in reply.tool_calls:
                    t = time.perf_counter()
                    out = execute_tool(tc.name, tc.args, ctx)
                    res.steps.append(Step(tc.name, tc.args, out.content, out.is_error,
                                          (time.perf_counter() - t) * 1000))
                    messages.append({"role": "tool", "tool_call_id": tc.id, "name": tc.name,
                                     "content": out.content, "is_error": out.is_error})
            else:
                res.error = f"Stopped after {self.settings.max_agent_steps} steps without a final answer"
                res.answer = res.answer or "I couldn't finish this one. Try rephrasing or narrowing the question."
        except Exception as e:  # network down, model not pulled, etc.
            res.error = f"{type(e).__name__}: {e}"
            res.answer = f"Something went wrong talking to the model: {e}"

        res.queries, res.df, res.sql, res.chart = ctx.queries, ctx.last_df, ctx.last_sql, ctx.chart
        res.latency_s = time.perf_counter() - t0
        res.cost_usd = cost_usd(res.model, res.usage)
        return res


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    q = " ".join(sys.argv[1:]) or "Which customers in Bangalore spent the most?"
    r = Agent().ask(q)
    for i, s in enumerate(r.steps, 1):
        print(f"--- step {i}: {s.tool}({s.args}) {'ERROR' if s.is_error else ''}\n{s.output[:400]}\n")
    print(f"ANSWER: {r.answer}\n")
    print(f"{r.llm_calls} LLM calls, {len(r.steps)} tool calls, {r.latency_s:.1f}s, "
          f"{r.usage.input_tokens}/{r.usage.output_tokens} tokens, ${r.cost_usd:.4f}")
