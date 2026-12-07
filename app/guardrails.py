"""
SQL guardrails.  Phase 3 starts with a simple keyword check; Phase 5 upgrades
this module to a real SQL parser.  Returns None if the SQL is allowed, otherwise
a message explaining why it was blocked (the LLM reads this message).
"""

from __future__ import annotations

import re

_BLOCKED = re.compile(r"\b(insert|update|delete|drop|alter|create|replace|attach|detach|pragma|vacuum)\b", re.I)


def check_sql(sql: str) -> str | None:
    if not re.match(r"^\s*(select|with)\b", sql, re.I):
        return "Only SELECT queries are allowed"
    if _BLOCKED.search(sql):
        return "Statement contains a blocked keyword"
    return None
