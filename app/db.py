"""Database access.  The app only ever opens the database READ-ONLY."""

from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

import pandas as pd


class QueryError(Exception):
    """Raised when SQL fails; the message is shown to the LLM so it can fix its query."""


@dataclass
class QueryResult:
    df: pd.DataFrame
    truncated: bool
    elapsed_ms: float


def connect_readonly(db_path: Path) -> sqlite3.Connection:
    # mode=ro makes SQLite itself refuse INSERT/UPDATE/DELETE/DROP - a safety net
    # that works even if every other check fails.
    if not Path(db_path).exists():
        raise FileNotFoundError(f"{db_path} not found - run `python -m data.build` first")
    uri = f"file:{Path(db_path).as_posix()}?mode=ro"
    return sqlite3.connect(uri, uri=True, check_same_thread=False)


def run_query(db_path: Path, sql: str, max_rows: int = 200, timeout_s: float = 5.0) -> QueryResult:
    con = connect_readonly(db_path)
    deadline = time.monotonic() + timeout_s
    # SQLite calls this every N instructions; returning non-zero aborts the query.
    con.set_progress_handler(lambda: int(time.monotonic() > deadline), 10_000)
    start = time.perf_counter()
    try:
        cur = con.execute(sql)
        cols = [d[0] for d in cur.description] if cur.description else []
        rows = cur.fetchmany(max_rows + 1)
    except sqlite3.OperationalError as e:
        if "interrupted" in str(e):
            raise QueryError(f"Query timed out after {timeout_s}s - add filters or aggregate more") from e
        raise QueryError(str(e)) from e
    except sqlite3.Error as e:
        raise QueryError(str(e)) from e
    finally:
        con.close()
    truncated = len(rows) > max_rows
    df = pd.DataFrame(rows[:max_rows], columns=cols)
    return QueryResult(df=df, truncated=truncated, elapsed_ms=(time.perf_counter() - start) * 1000)


def list_tables(db_path: Path) -> list[str]:
    con = connect_readonly(db_path)
    try:
        return [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    finally:
        con.close()


def schema_ddl(db_path: Path) -> str:
    """CREATE TABLE statements, including the column comments, which help the LLM a lot."""
    con = connect_readonly(db_path)
    try:
        rows = con.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
    finally:
        con.close()
    return "\n\n".join(r[0].strip() + ";" for r in rows)


def describe_table(db_path: Path, table: str, sample_rows: int = 3) -> str:
    if table not in list_tables(db_path):
        raise QueryError(f"Unknown table '{table}'. Tables: {', '.join(list_tables(db_path))}")
    con = connect_readonly(db_path)
    try:
        ddl = con.execute("SELECT sql FROM sqlite_master WHERE name=?", (table,)).fetchone()[0]
        n = con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
        sample = pd.read_sql_query(f'SELECT * FROM "{table}" LIMIT {int(sample_rows)}', con)
    finally:
        con.close()
    return f"{ddl};\n\n-- {n:,} rows. Sample:\n{sample.to_string(index=False)}"
