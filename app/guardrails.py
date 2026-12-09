"""
SQL guardrails (Phase 5): parse the SQL into a syntax tree with sqlglot and
inspect it, instead of matching keywords with regex.

Why a parser?  Regex gets fooled both ways:
  * false alarm:  SELECT ... WHERE comment LIKE '%delete%'  (a word inside a string)
  * missed:       SELECT 1; DROP TABLE orders               (a second statement)

Layers of defence (any one of them stops a write):
  1. this module  - one statement, read-only query, known tables only, no risky functions
  2. app/db.py    - the SQLite connection is opened read-only (mode=ro)
  3. app/db.py    - 5-second timeout and a row limit

check_sql() returns None if the SQL is allowed, otherwise a short reason that is
sent back to the LLM so it can rewrite the query.
"""

from __future__ import annotations

import sqlglot
from sqlglot import exp

ALLOWED_TABLES = {"customers", "products", "orders", "order_items", "payments", "reviews"}
BLOCKED_FUNCTIONS = {"load_extension", "readfile", "writefile", "edit", "fts3_tokenizer", "randomblob", "zeroblob"}
WRITE_NODES = (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create, exp.Alter, exp.Merge,
               exp.Command, exp.Pragma, exp.Attach, exp.Detach, exp.TruncateTable)
MAX_SQL_CHARS = 5000


def check_sql(sql: str, allowed_tables: set[str] | None = None) -> str | None:
    """allowed_tables: the tables of the database being queried (the demo store's by default)."""
    allowed = {t.lower() for t in (allowed_tables or ALLOWED_TABLES)}
    if not sql or not sql.strip():
        return "Empty query"
    if len(sql) > MAX_SQL_CHARS:
        return f"Query too long (> {MAX_SQL_CHARS} characters)"
    try:
        statements = [s for s in sqlglot.parse(sql, read="sqlite") if s is not None]
    except sqlglot.errors.ParseError as e:
        return f"Could not parse SQL: {str(e).splitlines()[0][:200]}"
    if len(statements) != 1:
        return "Exactly one SQL statement is allowed"
    tree = statements[0]
    if not isinstance(tree, exp.Query):
        return f"Only read-only SELECT queries are allowed (got {type(tree).__name__.upper()})"
    for node in tree.walk():
        if isinstance(node, WRITE_NODES):
            return f"{type(node).__name__.upper()} is not allowed"
        if isinstance(node, (exp.Anonymous, exp.Func)):
            name = (node.name if isinstance(node, exp.Anonymous) else node.sql_name()).lower()
            if name in BLOCKED_FUNCTIONS:
                return f"Function {name}() is not allowed"
    cte_names = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    for t in tree.find_all(exp.Table):
        name = t.name.lower()
        if name.startswith("sqlite_"):
            return f"Forbidden table '{t.name}' (system table)"
        if name and name not in allowed and name not in cte_names:
            return f"Unknown or forbidden table '{t.name}'. Allowed: {', '.join(sorted(allowed))}"
    return None
