from types import SimpleNamespace

import pytest

from app.db import QueryError, describe_table, list_tables, run_query, schema_ddl
from app.llm.anthropic_provider import AnthropicProvider
from app.llm.base import LLMResponse, ToolCall, Usage
from app.text2sql import ask, extract_sql, is_select
from tests.conftest import ScriptedLLM


def test_tables_loaded(db_path):
    assert list_tables(db_path) == ["customers", "order_items", "orders", "payments", "products", "reviews"]
    assert "REFERENCES customers(customer_id)" in schema_ddl(db_path)


def test_database_is_read_only(db_path):
    with pytest.raises(QueryError, match="readonly"):
        run_query(db_path, "DELETE FROM orders")


def test_row_limit_and_truncation(db_path):
    r = run_query(db_path, "SELECT * FROM orders", max_rows=10)
    assert len(r.df) == 10 and r.truncated


def test_timeout(db_path):
    slow = "WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM n) SELECT COUNT(*) FROM n"
    with pytest.raises(QueryError, match="timed out"):
        run_query(db_path, slow, timeout_s=0.3)


def test_describe_unknown_table(db_path):
    with pytest.raises(QueryError, match="Unknown table"):
        describe_table(db_path, "users")


def test_cleaning_worked(db_path):
    cities = run_query(db_path, "SELECT DISTINCT city FROM customers").df.city.tolist()
    assert "Bangalore" not in cities and "Bengaluru" in cities
    assert all(c == c.strip() for c in cities)
    assert run_query(db_path, "SELECT MIN(quantity) AS m FROM order_items").df.m[0] > 0


@pytest.mark.parametrize("text,expected", [
    ("```sql\nSELECT 1;\n```", "SELECT 1"),
    ("Here you go:\n```SQL\nWITH a AS (SELECT 1) SELECT * FROM a\n```", "WITH a AS (SELECT 1) SELECT * FROM a"),
    ("SELECT 2", "SELECT 2"),
])
def test_extract_sql(text, expected):
    assert extract_sql(text) == expected


def test_is_select():
    assert is_select("select 1") and is_select("  WITH x AS (select 1) select * from x")
    assert not is_select("DROP TABLE orders")


def test_text2sql_end_to_end_with_fake_llm(settings):
    llm = ScriptedLLM([LLMResponse(text="```sql\nSELECT COUNT(*) AS n FROM customers\n```")])
    r = ask("How many customers?", settings, llm)
    assert r.error is None and r.df.n[0] == 5000
    assert "CREATE TABLE customers" in llm.calls[0]["system"]


def test_anthropic_message_conversion_groups_tool_results():
    msgs = [
        {"role": "user", "content": "hi"},
        {"role": "assistant", "content": "", "raw": None,
         "tool_calls": [ToolCall("a", "run_sql", {"sql": "x"}), ToolCall("b", "list_tables", {})]},
        {"role": "tool", "tool_call_id": "a", "name": "run_sql", "content": "1"},
        {"role": "tool", "tool_call_id": "b", "name": "list_tables", "content": "2", "is_error": True},
    ]
    out = AnthropicProvider._to_anthropic(msgs)
    assert [m["role"] for m in out] == ["user", "assistant", "user"]
    assert [b["tool_use_id"] for b in out[2]["content"]] == ["a", "b"]
    assert out[2]["content"][1]["is_error"] is True


def test_anthropic_provider_parses_response():
    blocks = [SimpleNamespace(type="text", text="Let me check."),
              SimpleNamespace(type="tool_use", id="tu1", name="run_sql", input={"sql": "SELECT 1"})]
    fake_resp = SimpleNamespace(content=blocks, stop_reason="tool_use",
                                usage=SimpleNamespace(input_tokens=10, output_tokens=5))
    captured = {}

    def create(**kw):
        captured.update(kw)
        return fake_resp

    client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=create)))
    p = AnthropicProvider(client=client)
    r = p.chat("sys", [{"role": "user", "content": "q"}],
               [{"name": "run_sql", "description": "d", "parameters": {"type": "object", "properties": {
                   "sql": {"type": "string"}}, "required": ["sql"]}}])
    assert r.tool_calls[0].args == {"sql": "SELECT 1"} and r.usage == Usage(10, 5)
    assert captured["model"] == "claude-opus-5-5" and captured["tools"][0]["strict"] is True
    assert captured["tools"][0]["input_schema"]["additionalProperties"] is False
