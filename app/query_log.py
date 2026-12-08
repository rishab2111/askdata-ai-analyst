"""
Every question the agent answers is logged to a separate SQLite file (logs/query_log.db).
This is the app's observability: what people ask, how long it takes, what it costs, what fails.
"""

from __future__ import annotations

import json
import sqlite3
import statistics
import time
from pathlib import Path

from app.agent import AgentResult

SCHEMA = """
CREATE TABLE IF NOT EXISTS interactions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    ts            TEXT NOT NULL,
    source        TEXT NOT NULL,       -- ui / api / cli
    model         TEXT,
    question      TEXT NOT NULL,
    answer        TEXT,
    sql           TEXT,
    ok            INTEGER NOT NULL,     -- 1 if the agent finished without error and ran a query
    tool_calls    INTEGER,
    sql_errors    INTEGER,
    latency_s     REAL,
    input_tokens  INTEGER,
    output_tokens INTEGER,
    cost_usd      REAL,
    error         TEXT,
    steps_json    TEXT
);
"""


def _connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    return con


def log_result(path: Path, r: AgentResult, source: str = "ui") -> None:
    steps = [{"tool": s.tool, "args": s.args, "error": s.is_error, "ms": round(s.ms, 1)} for s in r.steps]
    con = _connect(path)
    with con:
        con.execute(
            "INSERT INTO interactions (ts, source, model, question, answer, sql, ok, tool_calls, sql_errors, "
            "latency_s, input_tokens, output_tokens, cost_usd, error, steps_json) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (time.strftime("%Y-%m-%dT%H:%M:%S"), source, r.model, r.question, r.answer, r.sql,
             int(r.error is None and r.sql is not None), len(r.steps),
             sum(1 for q in r.queries if not q["ok"]), round(r.latency_s, 2), r.usage.input_tokens,
             r.usage.output_tokens, r.cost_usd, r.error, json.dumps(steps, default=str)))
    con.close()


def stats(path: Path) -> dict:
    if not Path(path).exists():
        return {"questions": 0}
    con = _connect(path)
    rows = con.execute("SELECT ok, latency_s, cost_usd, input_tokens + output_tokens FROM interactions").fetchall()
    recent_fail = con.execute("SELECT ts, question, error FROM interactions WHERE ok = 0 "
                              "ORDER BY id DESC LIMIT 5").fetchall()
    con.close()
    if not rows:
        return {"questions": 0}
    lat = [r[1] for r in rows]
    return {
        "questions": len(rows),
        "success_rate_pct": round(100 * sum(r[0] for r in rows) / len(rows), 1),
        "median_latency_s": round(statistics.median(lat), 2),
        "total_cost_usd": round(sum(r[2] for r in rows), 4),
        "avg_tokens": round(statistics.mean(r[3] for r in rows)),
        "recent_failures": [{"ts": t, "question": q, "error": e} for t, q, e in recent_fail],
    }
