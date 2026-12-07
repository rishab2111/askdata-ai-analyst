"""
Phase 2: the simplest possible text-to-SQL.

    question + schema  --(1 LLM call)-->  SQL  --(run read-only)-->  table

No tools, no retries, no memory.  It works surprisingly often, and the cases
where it fails (see reports/phase2_samples.md) are exactly why Phase 3 turns it
into an agent.

Usage:  python -m app.text2sql "Which category has the highest revenue?"
"""

from __future__ import annotations

import re
import sys
import time
from dataclasses import dataclass, field

import pandas as pd

from app.config import Settings, get_settings
from app.db import QueryError, run_query, schema_ddl
from app.llm import get_provider
from app.llm.base import LLMProvider, Usage

SYSTEM_PROMPT = """You are an expert data analyst who writes SQLite SQL.

Database schema:
{schema}

Rules:
- Write ONE read-only SQLite query (SELECT or WITH ... SELECT) that answers the question.
- Revenue = SUM(order_items.quantity * order_items.unit_price). Exclude cancelled orders from revenue.
- Dates are stored as 'YYYY-MM-DD' text; use strftime() for years and months.
- Return only the SQL inside a ```sql code block, with no explanation."""


@dataclass
class Text2SQLResult:
    question: str
    sql: str = ""
    df: pd.DataFrame | None = None
    error: str | None = None
    latency_s: float = 0.0
    usage: Usage = field(default_factory=Usage)


def extract_sql(text: str) -> str:
    m = re.search(r"```(?:sql)?\s*(.+?)```", text, flags=re.S | re.I)
    sql = (m.group(1) if m else text).strip().rstrip(";").strip()
    return sql


def is_select(sql: str) -> bool:
    # Phase 2 keeps it simple. Phase 5 replaces this with a real SQL parser (sqlglot).
    return bool(re.match(r"^\s*(select|with)\b", sql, flags=re.I))


def ask(question: str, settings: Settings | None = None, llm: LLMProvider | None = None) -> Text2SQLResult:
    settings = settings or get_settings()
    llm = llm or get_provider(settings)
    res = Text2SQLResult(question=question)
    t0 = time.perf_counter()
    system = SYSTEM_PROMPT.format(schema=schema_ddl(settings.db_path))
    reply = llm.chat(system, [{"role": "user", "content": question}])
    res.usage = reply.usage
    res.sql = extract_sql(reply.text)
    if not is_select(res.sql):
        res.error = "Model did not return a SELECT query"
    else:
        try:
            res.df = run_query(settings.db_path, res.sql, settings.max_rows, settings.query_timeout_s).df
        except QueryError as e:
            res.error = str(e)
    res.latency_s = time.perf_counter() - t0
    return res


if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) or "What is total revenue per year?"
    r = ask(q)
    print(f"SQL:\n{r.sql}\n")
    print(r.error or r.df.to_string(index=False))
    print(f"\n({r.latency_s:.1f}s, {r.usage.input_tokens} in / {r.usage.output_tokens} out tokens)")
