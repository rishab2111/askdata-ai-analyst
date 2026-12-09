"""Bring-your-own-data: file loading, cleaning, guardrails and the agent on uploaded tables."""

import io
import json
import sqlite3

import pandas as pd
import pytest

from app.agent import Agent
from app.config import get_settings
from app.db import run_query, schema_ddl
from app.guardrails import check_sql
from app.uploads import UploadError, load_files, snake, suggest_questions
from tests.conftest import ScriptedLLM, final, tool

MESSY_CSV = (
    "Order ID,Order Date,Store Name,Amount (₹),Discount %,Rating\n"
    "A-1,03/01/2025,Koramangala,\"₹1,250\",10%,5\n"
    "A-2,15/01/2025,Whitefield,₹480,0%,\n"
    "A-3,28/02/2025,Koramangala,\"₹2,000\",5%,3\n"
    "A-3,28/02/2025,Koramangala,\"₹2,000\",5%,3\n"  # exact duplicate
).encode()


def _excel_bytes() -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        pd.DataFrame({"Employee": ["Asha", "Ravi"], "Dept": ["Sales", "Ops"]}).to_excel(xw, sheet_name="Staff", index=False)
        pd.DataFrame({"Employee": ["Asha", "Ravi"], "Salary": [52000, 61000]}).to_excel(xw, sheet_name="Payroll", index=False)
    return buf.getvalue()


def test_messy_csv_is_cleaned(tmp_path):
    db = tmp_path / "u.db"
    [t] = load_files([("Store Sales.csv", MESSY_CSV)], db)
    assert t.name == "store_sales" and t.rows == 3  # duplicate dropped
    kinds = {c: k for c, _, k in t.columns}
    assert kinds == {"order_id": "text", "order_date": "date", "store_name": "text", "amount": "number",
                     "discount": "number", "rating": "number"}
    df = run_query(db, "SELECT * FROM store_sales ORDER BY order_id").df
    assert df.amount.tolist() == [1250, 480, 2000]
    assert df.order_date.tolist() == ["2025-01-03", "2025-01-15", "2025-02-28"]  # dd/mm understood
    assert df.rating.isna().sum() == 1
    ddl = schema_ddl(db)
    assert 'original header "Amount (₹)"' in ddl and "'Koramangala'" in ddl
    assert any("duplicate" in f for f in t.fixes)


def test_excel_sheets_become_tables(tmp_path):
    tables = load_files([("hr.xlsx", _excel_bytes())], tmp_path / "u.db")
    assert sorted(t.name for t in tables) == ["hr_payroll", "hr_staff"]
    df = run_query(tmp_path / "u.db", "SELECT s.dept, p.salary FROM hr_staff s JOIN hr_payroll p USING (employee) "
                                      "ORDER BY p.salary").df
    assert df.values.tolist() == [["Sales", 52000], ["Ops", 61000]]


def test_json_and_bad_files(tmp_path):
    data = json.dumps({"rows": [{"city": "Pune", "visits": 3}, {"city": "Goa", "visits": 5}]}).encode()
    [t] = load_files([("traffic.json", data)], tmp_path / "u.db")
    assert t.rows == 2 and {c for c, _, _ in t.columns} == {"city", "visits"}
    with pytest.raises(UploadError):
        load_files([("virus.exe", b"MZ...")], tmp_path / "x.db")
    with pytest.raises(UploadError):
        load_files([("empty.csv", b"")], tmp_path / "y.db")


def test_names_are_sql_safe():
    assert snake("Amount (₹) incl. GST") == "amount_incl_gst"
    assert snake("2024 Sales") == "col_2024_sales"
    assert snake("select") == "select_"
    assert snake("!!!", "column_3") == "column_3"


def test_guardrails_use_the_uploaded_tables(tmp_path):
    db = tmp_path / "u.db"
    load_files([("Store Sales.csv", MESSY_CSV)], db)
    allowed = {r[0] for r in sqlite3.connect(db).execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert check_sql("SELECT SUM(amount) FROM store_sales", allowed) is None
    assert "forbidden" in check_sql("SELECT * FROM orders", allowed).lower()  # demo tables are not there
    assert "forbidden" in check_sql("SELECT * FROM sqlite_master", allowed).lower()
    assert check_sql("DELETE FROM store_sales", allowed) is not None


def test_agent_on_uploaded_data(tmp_path):
    db = tmp_path / "u.db"
    load_files([("Store Sales.csv", MESSY_CSV)], db)
    llm = ScriptedLLM([
        tool("run_sql", sql="SELECT store_name, SUM(amount) AS total_amount FROM store_sales GROUP BY 1"),
        final("Koramangala sold the most."),
    ])
    agent = Agent(get_settings(db_path=db, dataset="upload", currency=""), llm)
    assert "uploaded their own data" in agent.system and "Bengaluru" not in agent.system
    r = agent.ask("Which store sold the most?")
    assert r.df.total_amount.max() == 3250
    assert "₹" not in r.steps[0].output  # no rupee formatting assumed for someone else's data
    assert "Koramangala" in r.steps[0].output


def test_suggested_questions(tmp_path):
    db = tmp_path / "u.db"
    tables = load_files([("Store Sales.csv", MESSY_CSV)], db)
    qs = suggest_questions(db, tables)
    assert qs and any("amount" in q for q in qs) and len(qs) == len(set(qs))


def test_us_style_dates_are_detected(tmp_path):
    csv = b"day,visits\n01/15/2025,3\n02/03/2025,4\n"
    load_files([("us.csv", csv)], tmp_path / "u.db")
    df = run_query(tmp_path / "u.db", "SELECT day FROM us ORDER BY day").df
    assert df.day.tolist() == ["2025-01-15", "2025-02-03"]
