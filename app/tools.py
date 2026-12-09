"""
The agent's tools.  Each tool is (1) a JSON-schema definition the LLM sees and
(2) a Python function we run when the LLM calls it.

Tool results are plain text, because that is what goes back into the LLM's context.
Errors are returned as text too (not raised) so the LLM can read them and recover.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

import pandas as pd
import plotly.graph_objects as go

from app.charts import CHART_TYPES, ChartError, make_chart
from app.config import Settings
from app.db import QueryError, describe_table, list_tables, run_query

PREVIEW_ROWS = 25

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "describe_table",
        "description": "Show a table's columns, row count and 3 sample rows. Use it when unsure what a column contains.",
        "parameters": {"type": "object", "properties": {
            "table": {"type": "string", "description": "Table name"}}, "required": ["table"]},
    },
    {
        "name": "distinct_values",
        "description": ("List the distinct values of a text column (with counts). Use it BEFORE filtering on a "
                        "text value such as a city, state, category or status, to get the exact spelling."),
        "parameters": {"type": "object", "properties": {
            "table": {"type": "string"}, "column": {"type": "string"}}, "required": ["table", "column"]},
    },
    {
        "name": "run_sql",
        "description": ("Run ONE read-only SQLite query (SELECT or WITH). Returns up to 25 rows as a preview plus "
                        "the total row count. If it fails, read the error, fix the SQL and call again."),
        "parameters": {"type": "object", "properties": {
            "sql": {"type": "string", "description": "A single SQLite SELECT statement"}}, "required": ["sql"]},
    },
    {
        "name": "make_chart",
        "description": ("Draw a chart from the result of the LAST successful run_sql. Use it when the answer is a "
                        "comparison across 3+ groups or a trend over time. x and y must be column names of that result."),
        "parameters": {"type": "object", "properties": {
            "chart_type": {"type": "string", "enum": list(CHART_TYPES)},
            "x": {"type": "string", "description": "Column for categories / time"},
            "y": {"type": "string", "description": "Numeric column"},
            "title": {"type": "string", "description": "Short chart title that states the insight"},
        }, "required": ["chart_type", "x", "y", "title"]},
    },
]

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


@dataclass
class ToolContext:
    settings: Settings
    queries: list[dict[str, Any]] = field(default_factory=list)  # every SQL attempt, ok or not
    last_df: pd.DataFrame | None = None
    last_sql: str | None = None
    chart: go.Figure | None = None


@dataclass
class ToolOutput:
    content: str
    is_error: bool = False


_MONEY = re.compile(r"revenue|spend|spent|amount|profit|sales|price|value|inr|cost|total", re.I)


def format_inr(x: float) -> str:
    """Indian-style money: ₹1.23 crore / ₹45.6 lakh / ₹7,890."""
    sign = "-" if x < 0 else ""
    x = abs(x)
    if x >= 1e7:
        return f"{sign}₹{x / 1e7:.2f} crore"
    if x >= 1e5:
        return f"{sign}₹{x / 1e5:.2f} lakh"
    return f"{sign}₹{x:,.0f}"


def _fmt(col: str, v: float, inr: bool = True) -> str:
    if inr and _MONEY.search(col) and abs(v) >= 1000:
        return format_inr(v)
    return f"{v:,.2f}".rstrip("0").rstrip(".") if isinstance(v, float) else f"{v:,}"


def key_facts(df: pd.DataFrame, inr: bool = True) -> list[str]:
    """Exact facts computed in Python, so the LLM never has to do arithmetic or find a max by eye."""
    nums = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c]) and not c.lower().endswith("_id")]
    labels = [c for c in df.columns if c not in nums]
    facts: list[str] = []
    if len(df) == 1:
        return [f"{c} = {_fmt(c, df[c].iloc[0], inr)}" for c in nums]
    lab = labels[0] if labels else None

    def name(idx) -> str:
        return f"{df[lab].loc[idx]} " if lab else f"row {df.index.get_loc(idx) + 1} "

    for c in nums:
        s = df[c].dropna()
        if s.empty:
            continue
        hi, lo = s.idxmax(), s.idxmin()  # index labels, so look up with .loc
        line = (f"{c}: highest = {name(hi)}({_fmt(c, s[hi], inr)}), lowest = {name(lo)}({_fmt(c, s[lo], inr)})")
        if (s >= 0).all() and s.sum() > 0 and not re.search(r"pct|percent|avg|average|rate|score|days|share", c, re.I):
            line += (f", sum of these {len(s)} rows = {_fmt(c, s.sum(), inr)}, "
                     f"the highest row is {100 * s[hi] / s.sum():.1f}% of that sum")
        facts.append(line)
    return facts


def _df_preview(df: pd.DataFrame, truncated: bool, inr: bool = True) -> str:
    total = f"{len(df)}{'+' if truncated else ''}"
    shown = df.head(PREVIEW_ROWS).round(2)
    for c in shown.columns:  # show money pre-formatted, so the model never converts units itself
        if inr and pd.api.types.is_numeric_dtype(shown[c]) and _MONEY.search(c) and shown[c].abs().max() >= 1000:
            shown[c] = shown[c].map(format_inr)
    head = shown.to_csv(index=False)
    more = f"\n... showing first {PREVIEW_ROWS} of {total} rows" if len(df) > PREVIEW_ROWS else ""
    facts = key_facts(df, inr)
    facts_txt = ("\nKey facts (computed exactly - copy these numbers, do not recalculate):\n- "
                 + "\n- ".join(facts)) if facts and not truncated else ""
    return f"{total} rows.\n{head}{more}{facts_txt}"


def execute_tool(name: str, args: dict[str, Any], ctx: ToolContext) -> ToolOutput:
    db = ctx.settings.db_path
    inr = ctx.settings.currency == "INR"  # the demo store is in rupees; uploaded files may be anything
    try:
        if name == "describe_table":
            return ToolOutput(describe_table(db, str(args.get("table", ""))))

        if name == "distinct_values":
            table, column = str(args.get("table", "")), str(args.get("column", ""))
            if table not in list_tables(db) or not _IDENT.match(column):
                return ToolOutput(f"Unknown table or bad column name. Tables: {list_tables(db)}", True)
            r = run_query(db, f'SELECT "{column}" AS value, COUNT(*) AS n FROM "{table}" '
                              f'GROUP BY 1 ORDER BY n DESC LIMIT 50', 50, ctx.settings.query_timeout_s)
            return ToolOutput(_df_preview(r.df, r.truncated, inr))

        if name == "run_sql":
            sql = str(args.get("sql", "")).strip().rstrip(";")
            from app.guardrails import check_sql  # imported here so Phase 3 works before Phase 5 existed
            problem = check_sql(sql, allowed_tables=set(list_tables(db)))
            if problem:
                ctx.queries.append({"sql": sql, "ok": False, "error": problem})
                return ToolOutput(f"Query blocked by guardrails: {problem}", True)
            r = run_query(db, sql, ctx.settings.max_rows, ctx.settings.query_timeout_s)
            ctx.queries.append({"sql": sql, "ok": True, "rows": len(r.df), "ms": round(r.elapsed_ms, 1)})
            ctx.last_df, ctx.last_sql = r.df, sql
            if r.df.empty:
                return ToolOutput("0 rows. If you filtered on a text value, check its exact spelling with "
                                  "distinct_values.")
            return ToolOutput(_df_preview(r.df, r.truncated, inr))

        if name == "make_chart":
            ctx.chart = make_chart(ctx.last_df, str(args.get("chart_type")), str(args.get("x")),
                                   str(args.get("y")), str(args.get("title", "")), inr=inr)
            return ToolOutput("Chart created and shown to the user.")

        return ToolOutput(f"Unknown tool '{name}'", True)
    except QueryError as e:
        if name == "run_sql":
            ctx.queries.append({"sql": str(args.get("sql", "")), "ok": False, "error": str(e)})
        return ToolOutput(f"SQL error: {e}", True)
    except ChartError as e:
        return ToolOutput(f"Chart error: {e}", True)
