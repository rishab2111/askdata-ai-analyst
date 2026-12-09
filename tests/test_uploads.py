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


# ---------------- every supported format ----------------
SAMPLE = pd.DataFrame({"City": ["Pune", "Goa", "Delhi"], "Visits": [3, 5, 8]})


def _bytes(write) -> bytes:
    buf = io.BytesIO()
    write(buf)
    return buf.getvalue()


def _sqlite_bytes(tmp_path) -> bytes:
    p = tmp_path / "src.db"
    con = sqlite3.connect(p)
    SAMPLE.to_sql("trips", con, index=False)
    con.close()
    return p.read_bytes()


def _docx_bytes() -> bytes:
    import docx
    d = docx.Document()
    d.add_paragraph("Quarterly visits")
    t = d.add_table(rows=1, cols=2)
    t.rows[0].cells[0].text, t.rows[0].cells[1].text = "City", "Visits"
    for c, v in SAMPLE.values:
        r = t.add_row().cells
        r[0].text, r[1].text = c, str(v)
    return _bytes(d.save)


def _pptx_bytes() -> bytes:
    from pptx import Presentation
    from pptx.util import Inches
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[5])
    table = slide.shapes.add_table(4, 2, Inches(1), Inches(1.5), Inches(6), Inches(2)).table
    for i, row in enumerate([["City", "Visits"], *[[c, str(v)] for c, v in SAMPLE.values]]):
        for j, val in enumerate(row):
            table.cell(i, j).text = val
    return _bytes(prs.save)


def _pdf_bytes() -> bytes:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(4, 2))
    ax.axis("off")
    ax.table(cellText=SAMPLE.astype(str).values.tolist(), colLabels=list(SAMPLE.columns), loc="center")
    data = _bytes(lambda b: fig.savefig(b, format="pdf"))
    plt.close(fig)
    return data


def _zip_bytes(members: dict[str, bytes]) -> bytes:
    import zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n, b in members.items():
            z.writestr(n, b)
    return buf.getvalue()


def _sav_bytes(tmp_path) -> bytes:
    import pyreadstat
    p = tmp_path / "s.sav"
    pyreadstat.write_sav(SAMPLE, str(p))
    return p.read_bytes()


def _formats(tmp_path) -> dict[str, bytes]:
    import gzip
    csv = SAMPLE.to_csv(index=False).encode()
    return {
        "visits.csv": csv,
        "visits.tsv": SAMPLE.to_csv(index=False, sep="\t").encode(),
        "visits.txt": SAMPLE.to_csv(index=False, sep=";").encode(),
        "visits.psv": SAMPLE.to_csv(index=False, sep="|").encode(),
        "visits.xlsx": _bytes(lambda b: SAMPLE.to_excel(b, index=False)),
        "visits.ods": _bytes(lambda b: SAMPLE.to_excel(b, index=False, engine="odf")),
        "visits.json": SAMPLE.to_json(orient="records").encode(),
        "visits.jsonl": SAMPLE.to_json(orient="records", lines=True).encode(),
        "visits.geojson": json.dumps({"type": "FeatureCollection", "features": [
            {"type": "Feature", "geometry": {"type": "Point", "coordinates": [0, 0]},
             "properties": {"City": c, "Visits": int(v)}} for c, v in SAMPLE.values]}).encode(),
        "visits.xml": SAMPLE.to_xml(index=False).encode(),
        "visits.html": f"<html><body><h1>Report</h1>{SAMPLE.to_html(index=False)}</body></html>".encode(),
        "visits.md": ("# Visits\n\n| City | Visits |\n|---|---:|\n" +
                      "".join(f"| {c} | {v} |\n" for c, v in SAMPLE.values)).encode(),
        "visits.parquet": _bytes(lambda b: SAMPLE.to_parquet(b)),
        "visits.feather": _bytes(lambda b: SAMPLE.to_feather(b)),
        "visits.db": _sqlite_bytes(tmp_path),
        "visits.dta": _bytes(lambda b: SAMPLE.to_stata(b, write_index=False)),
        "visits.docx": _docx_bytes(),
        "visits.pptx": _pptx_bytes(),
        "visits.pdf": _pdf_bytes(),
        "visits.csv.gz": gzip.compress(csv),
        "visits_bundle.zip": _zip_bytes({"inner/visits.csv": csv, "__MACOSX/._visits.csv": b"junk"}),
        "export_no_extension": csv,                                     # sniffed as CSV
        "report.dat.bin": _bytes(lambda b: SAMPLE.to_excel(b, index=False)),  # sniffed as Excel
    } | _optional(tmp_path)


def _optional(tmp_path) -> dict[str, bytes]:
    """SPSS needs a compiled library that some machines can't load (e.g. Windows long paths)."""
    try:
        return {"visits.sav": _sav_bytes(tmp_path)}
    except ImportError:
        return {}


def test_every_format_becomes_a_table(tmp_path):
    for name, raw in _formats(tmp_path).items():
        db = tmp_path / f"{name}.db"
        [t] = load_files([(name, raw)], db)
        cols = [c for c, _, _ in t.columns]
        assert "city" in cols and "visits" in cols, (name, cols)
        df = run_query(db, f'SELECT city, visits FROM "{t.name}" ORDER BY visits').df
        assert df.city.tolist() == ["Pune", "Goa", "Delhi"], name
        assert df.visits.astype(int).tolist() == [3, 5, 8], name


def test_many_tables_in_one_file(tmp_path):
    html_page = f"<table><tr><th>a</th></tr><tr><td>1</td></tr></table>{SAMPLE.to_html(index=False)}".encode()
    zipped = _zip_bytes({"a.csv": b"x,y\n1,2\n", "b.json": b'[{"k": 1}]'})
    assert len(load_files([("page.html", html_page)], tmp_path / "h.db")) == 2
    assert {t.source for t in load_files([("all.zip", zipped)], tmp_path / "z.db")} == {"all.zip › a", "all.zip › b"}


def test_non_table_files_get_a_clear_message(tmp_path):
    for name, raw, msg in [("photo.png", b"\x89PNG....", "is an image"), ("song.mp3", b"ID3", "is audio"),
                           ("model.pkl", b"\x80\x04", "unsafe"), ("notes.pdf", _bytes(_blank_pdf), "no tables")]:
        with pytest.raises(UploadError, match=msg):
            load_files([(name, raw)], tmp_path / "x.db")


def _blank_pdf(buf):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig = plt.figure()
    fig.text(.5, .5, "Just some text, no table")
    fig.savefig(buf, format="pdf")
    plt.close(fig)
