"""
AskData chat UI.

Run:  streamlit run ui/app.py
"""

from __future__ import annotations

import hashlib
import html
import sqlite3
import sys
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from app.agent import Agent, AgentResult  # noqa: E402
from app.charts import PALETTE, auto_chart, nice_label  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.query_log import log_result  # noqa: E402
from app.uploads import UploadError, load_files, suggest_questions  # noqa: E402

st.set_page_config(page_title="AskData · AI data analyst", page_icon="📊", layout="wide",
                   initial_sidebar_state="expanded")

ROOT = Path(__file__).resolve().parent.parent

# (icon, question, what it shows off)
EXAMPLES = [
    ("💰", "Which product categories bring the most revenue?", "Revenue by category"),
    ("📈", "Show the monthly revenue trend for 2025", "Trend over time"),
    ("🚚", "What percentage of delivered orders arrived late in each region?", "Delivery performance"),
    ("⭐", "Do late deliveries get worse review scores?", "Cause and effect"),
    ("🏙️", "Which customers in Bangalore spent the most? Show the top 5.", "Finds 'Bengaluru' by itself"),
    ("🤝", "Which acquisition channel brings the most loyal customers?", "Customer loyalty"),
]

CSS = (Path(__file__).with_name("style.css")).read_text(encoding="utf-8")
st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)

DEMO, FILES = "🛒 Demo", "📁 My files"
UPLOAD_DIR = ROOT / "data" / "uploads"
SAMPLE = ROOT / "data" / "samples" / "cafe_sales.csv"


# ---------------- helpers ----------------
@st.cache_resource(show_spinner=False)
def get_agent(provider: str, model: str, db_path: str, dataset: str) -> Agent:
    return Agent(get_settings(provider=provider, model=model, db_path=Path(db_path), dataset=dataset,
                              currency="INR" if dataset == "demo" else ""))


@st.cache_data(ttl=15, show_spinner=False)
def model_status(provider: str, host: str) -> bool:
    if provider != "ollama":
        import os
        return bool(os.getenv("ANTHROPIC_API_KEY"))
    try:
        urllib.request.urlopen(f"{host}/api/tags", timeout=1.5)
        return True
    except Exception:
        return False


@st.cache_data(show_spinner=False)
def table_sizes(db_path: str) -> list[tuple[str, int]]:
    con = sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True)
    try:
        names = [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        return [(n, con.execute(f'SELECT COUNT(*) FROM "{n}"').fetchone()[0]) for n in names]
    finally:
        con.close()


def load_upload(files: list[tuple[str, bytes]]) -> None:
    """Build a private SQLite database from the user's files and switch the chat to it."""
    digest = hashlib.sha1(b"".join(n.encode() + b[:1_000_000] for n, b in files)).hexdigest()[:10]
    db = UPLOAD_DIR / f"{st.session_state.sid}_{digest}.db"
    with st.spinner("Reading your files, cleaning columns and building tables…"):
        tables = load_files(files, db)
        questions = suggest_questions(db, tables)
    st.session_state.upload = {"db": str(db), "tables": tables, "questions": questions,
                               "files": [n for n, _ in files]}
    st.session_state.histories[FILES] = []


TOOL_TEXT = {
    "distinct_values": "Looked up the real values stored in a column",
    "describe_table": "Inspected a table's columns",
    "run_sql": "Ran a SQL query",
    "make_chart": "Drew a chart",
}
KIND_ICON = {"number": "#", "date": "📅", "text": "Aa"}


def meta_pills(r: AgentResult) -> str:
    tokens = r.usage.input_tokens + r.usage.output_tokens
    n_sql = sum(1 for q in r.queries if q.get("ok"))
    pills = [f'<span class="pill">⏱ {r.latency_s:.1f}s</span>',
             f'<span class="pill">🛠 {len(r.steps)} step{"s" if len(r.steps) != 1 else ""}</span>']
    if n_sql:
        pills.append(f'<span class="pill ok">✓ Backed by {n_sql} SQL quer{"ies" if n_sql > 1 else "y"}</span>')
    if tokens:
        pills.append(f'<span class="pill">{tokens:,} tokens</span>')
    pills.append(f'<span class="pill">${r.cost_usd:.4f}</span>' if r.cost_usd
                 else '<span class="pill free">Free · local GPU</span>')
    return f'<div class="meta answer-meta">{"".join(pills)}</div>'


def render_trace(r: AgentResult) -> None:
    if not r.steps:
        st.caption("Answered directly by AskData's safety rules, without running any query.")
        return
    for i, s in enumerate(r.steps, 1):
        st.markdown(
            f'<div class="step"><div class="dot {"err" if s.is_error else ""}">{i}</div><div>'
            f'<div class="what"><code>{s.tool}</code><span class="ms">{s.ms:.0f} ms</span></div>'
            f'<div class="desc">{"Failed, so the agent read the error and tried again" if s.is_error else TOOL_TEXT.get(s.tool, "")}'
            f'</div></div></div>', unsafe_allow_html=True)
        if "sql" in s.args:
            st.code(s.args["sql"], language="sql", wrap_lines=True)
        else:
            st.code(", ".join(f"{k} = {v}" for k, v in s.args.items()), language=None, wrap_lines=True)
        with st.expander("Output", expanded=False):
            st.text(s.output[:1500])


def render_result(r: AgentResult, key: str, inr: bool) -> None:
    st.markdown(r.answer)
    st.markdown(meta_pills(r), unsafe_allow_html=True)
    if r.error:
        st.warning(r.error, icon="⚠️")
    fig = r.chart or auto_chart(r.df, inr=inr)
    has_data = r.df is not None and not r.df.empty
    tabs = (["📈 Chart"] if fig is not None else []) + (["📋 Data"] if has_data else []) + \
           (["🧾 SQL"] if r.sql else []) + ["🧠 How I worked it out"]
    for name, tab in zip(tabs, st.tabs(tabs)):
        with tab:
            if name.endswith("Chart"):
                st.plotly_chart(dark_chart(fig), use_container_width=True, key=f"chart_{key}",
                                config={"displayModeBar": False})
            elif name.endswith("Data"):
                df = r.df.round(2).rename(columns=nice_label)
                cfg = {c: st.column_config.NumberColumn(format="localized")
                       for c in df.columns if pd.api.types.is_numeric_dtype(df[c])}
                st.dataframe(df, use_container_width=True, hide_index=True, column_config=cfg,
                             height=min(38 * (len(df) + 1) + 4, 420))
                st.download_button("Download CSV", r.df.to_csv(index=False).encode(), f"askdata_{key}.csv",
                                   "text/csv", key=f"dl_{key}", icon="⬇️")
            elif name.endswith("SQL"):
                st.code(r.sql, language="sql", wrap_lines=True)
                st.caption("Checked by the SQL guardrails and run on a read-only connection.")
            else:
                render_trace(r)


# Charts are built light (for the API and exported images); the UI re-steps them for the dark canvas.
# Same slot order as app.charts.PALETTE; validated on the card colour #111729 (lightness, CVD, contrast).
DARK_PALETTE = ["#9887EF", "#E76624", "#00A888", "#D28E05", "#E24D8B", "#0AAC23", "#338CED", "#EB6263"]
DARK_MAP = {c.lower(): d for c, d in zip(PALETTE, DARK_PALETTE)}
CARD, INK_D, MUTED_D, GRID_D = "#111729", "#EEF0FA", "#8D96B2", "rgba(148,163,255,.10)"


def dark_chart(fig):
    fig = go.Figure(fig)  # copy: the result is cached in history
    for t in fig.data:
        m = getattr(t, "marker", None)
        if m is not None:
            if isinstance(m.color, str):
                m.color = DARK_MAP.get(m.color.lower(), m.color)
            elif t.type == "pie" and m.colors is not None:
                m.colors = [DARK_MAP.get(str(c).lower(), c) for c in m.colors]
            if m.line is not None and m.line.color in ("white", "#FFFFFF", "#ffffff"):
                m.line.color = CARD
        if t.type == "pie" and (m is None or m.colors is None):
            t.marker.colors = DARK_PALETTE
            t.marker.line.color = CARD
        line = getattr(t, "line", None)
        if line is not None and isinstance(line.color, str):
            line.color = DARK_MAP.get(line.color.lower(), line.color)
    fig.update_layout(colorway=DARK_PALETTE, font_color=MUTED_D, title_font_color=INK_D, barcornerradius=4,
                      legend_font_color=INK_D,
                      hoverlabel=dict(bgcolor=CARD, bordercolor="rgba(148,163,255,.35)", font_color=INK_D))
    fig.update_xaxes(gridcolor=GRID_D, linecolor="rgba(148,163,255,.25)", tickfont_color=MUTED_D)
    fig.update_yaxes(gridcolor=GRID_D, tickfont_color=MUTED_D)
    return fig


def chat_markdown(history: list[tuple[str, AgentResult]], title: str) -> str:
    out = [f"# AskData conversation: {title}", ""]
    for q, r in history:
        out += [f"## {q}", "", r.answer, ""]
        if r.sql:
            out += ["```sql", r.sql, "```", ""]
    return "\n".join(out)


def suggestion_grid(items: list[tuple[str, str, str]], prefix: str) -> None:
    cols = st.columns(3, gap="small")
    for i, (icon, q, hint) in enumerate(items):
        with cols[i % 3]:
            label = f"{icon}  {q}" + (f"  \n:gray[{hint}]" if hint else "")
            if st.button(label, key=f"sugg_{prefix}_{i}", use_container_width=True):
                st.session_state.pending = q


def ask(question: str, history: list, provider: str, model: str, db_path: str, dataset: str) -> None:
    with st.chat_message("user", avatar="🧑"):
        st.markdown(question)
    with st.chat_message("assistant", avatar="📊"):
        with st.status("Analysing your question…", expanded=False) as status:
            st.write("Reading the schema · looking up values · writing and checking SQL")
            agent = get_agent(provider, model, db_path, dataset)
            result = agent.ask(question, history=[(q, r.answer) for q, r in history])
            log_result(agent.settings.log_db_path, result, source="ui" if dataset == "demo" else "ui-upload")
            status.update(label=f"Done in {result.latency_s:.1f}s", state="error" if result.error else "complete")
    history.append((question, result))
    st.rerun()  # redraw the whole chat with the new answer in place


# ---------------- state ----------------
defaults = get_settings()
st.session_state.setdefault("sid", uuid.uuid4().hex[:12])
st.session_state.setdefault("histories", {DEMO: [], FILES: []})
st.session_state.setdefault("upload", None)
st.session_state.setdefault("source", DEMO)

# ---------------- sidebar ----------------
with st.sidebar:
    st.markdown('<div class="side-brand"><div class="logo">📊</div><div><div class="name">AskData</div>'
                '<div class="sub">AI data analyst</div></div></div>', unsafe_allow_html=True)
    provider = st.session_state.get("provider", defaults.provider)
    model = st.session_state.get("model", defaults.model)
    ok = model_status(provider, defaults.ollama_host)
    where = "Local GPU (Ollama)" if provider == "ollama" else "Claude API"
    st.markdown(f'<div class="status"><span class="live {"" if ok else "off"}"></span><div><b>{html.escape(model)}</b>'
                f'<br>{where} · {"connected" if ok else "not reachable"}</div></div>', unsafe_allow_html=True)
    if not ok:
        st.caption("Start Ollama from the Start menu (or set an API key for Claude), then refresh.")

    st.markdown('<div class="side-label">Ask questions about</div>', unsafe_allow_html=True)
    source = st.segmented_control("Data source", [DEMO, FILES], key="source", label_visibility="collapsed",
                                  selection_mode="single") or DEMO
    up = st.session_state.upload
    if source == DEMO:
        db_path, dataset, inr = str(defaults.db_path), "demo", True
        st.markdown('<div class="side-label">What\'s in the data</div>', unsafe_allow_html=True)
        rows = "".join(f'<div class="tbl"><span>{n}</span><span>{c:,}</span></div>' for n, c in table_sizes(db_path))
        st.markdown(rows + '<div class="side-note">Indian e-commerce store · Jan 2024 – Dec 2025</div>',
                    unsafe_allow_html=True)
    else:
        db_path, dataset, inr = (up["db"] if up else ""), "upload", False
        if up:
            st.markdown('<div class="side-label">Your tables</div>', unsafe_allow_html=True)
            st.markdown("".join(f'<div class="tbl"><span>{t.name}</span><span>{t.rows:,} rows</span></div>'
                                for t in up["tables"]), unsafe_allow_html=True)
            st.write("")
            if st.button("Upload different files", icon="🔄", use_container_width=True):
                st.session_state.upload = None
                st.session_state.histories[FILES] = []
                st.rerun()
        else:
            st.caption("Upload any file with a table in it: spreadsheet, PDF, database, JSON and more.")

    st.write("")
    with st.expander("Model settings"):
        st.selectbox("Provider", ["ollama", "anthropic"], key="provider",
                     index=0 if defaults.provider == "ollama" else 1,
                     help="ollama = free local model on your GPU · anthropic = Claude API (needs a key)")
        p = st.session_state.get("provider", defaults.provider)
        st.text_input("Model", value=defaults.model if p == defaults.provider else (
            "gemma4:e4b" if p == "ollama" else "claude-opus-5-5"), key="model")

    st.markdown('<div class="side-label">Safety</div>', unsafe_allow_html=True)
    st.markdown('<div class="guard"><div>🔒 Read-only database</div><div>🛡 Every query checked by a SQL parser</div>'
                '<div>⏱ 5-second timeout · row limit</div><div>💻 Your files stay on this computer</div></div>',
                unsafe_allow_html=True)

    history = st.session_state.histories[source]
    st.write("")
    c1, c2 = st.columns(2)
    if c1.button("New chat", icon="✨", use_container_width=True, disabled=not history):
        st.session_state.histories[source] = []
        st.rerun()
    c2.download_button("Export", chat_markdown(history, source.split(" ", 1)[1]).encode(), "askdata_chat.md",
                       "text/markdown", icon="📄", use_container_width=True, disabled=not history)

# ---------------- main ----------------
if source == FILES and not up:
    st.markdown("""
    <div class="hero">
      <div class="eyebrow"><span class="new">New</span> Bring your own data</div>
      <h1>Upload a file.<br><span class="grad">Ask it anything.</span></h1>
      <p>Drop in any file with a table in it: a spreadsheet, a PDF report, a database, an export from any tool.
         AskData finds the tables, tidies messy numbers and dates, then answers with SQL, numbers and charts.</p>
      <div class="formats"><span>CSV · TSV · TXT</span><span>Excel · every sheet</span><span>OpenDocument</span>
        <span>JSON · XML</span><span>PDF tables</span><span>Word · PowerPoint tables</span><span>HTML · Markdown</span>
        <span>SQLite</span><span>Parquet · Feather</span><span>Stata · SAS · SPSS</span><span>ZIP · GZ</span></div>
    </div><div style="height:26px"></div>""", unsafe_allow_html=True)
    files = st.file_uploader("Upload files", accept_multiple_files=True, label_visibility="collapsed",
                             help="Any file that holds a table. The format is detected automatically.")
    c1, c2 = st.columns([1, 2.4])
    use_sample = c1.button("☕ Try a sample: café sales", use_container_width=True,
                           help="A deliberately messy CSV: ₹ prices stored as text, dd/mm/yyyy dates, blank ratings")
    c2.caption("Several files at once is fine (up to 10, or a ZIP). Every table found becomes its own table, "
               "and AskData can join them on shared columns.")
    st.markdown("""
    <div class="features">
      <div class="feature"><div class="ic">🧹</div><b>Cleans as it loads</b><span>"₹1,250" and "12%" become numbers,
        any date format becomes YYYY-MM-DD, duplicate rows are dropped.</span></div>
      <div class="feature"><div class="ic">🧠</div><b>Understands your columns</b><span>Original headers and example
        values go to the AI, so it knows what "Amt (incl GST)" means.</span></div>
      <div class="feature"><div class="ic">🔒</div><b>Private and read-only</b><span>Files stay on this computer and
        no question can change them.</span></div>
    </div>""", unsafe_allow_html=True)
    try:
        if files:
            load_upload([(f.name, f.getvalue()) for f in files])
            st.rerun()
        if use_sample:
            load_upload([(SAMPLE.name, SAMPLE.read_bytes())])
            st.rerun()
    except UploadError as e:
        st.error(str(e), icon="🚫")
    except Exception as e:  # unreadable file: show it, don't crash the app
        st.error(f"Could not load that file: {e}", icon="🚫")
    st.stop()

history = st.session_state.histories[source]

if not history and source == DEMO:
    st.markdown("""
    <div class="hero">
      <div class="eyebrow"><span class="new">Live</span> AI data analyst · running on your GPU</div>
      <h1>Ask your data <span class="grad">anything.</span></h1>
      <p>Type a business question in plain English. AskData writes the SQL, runs it, checks the result,
         and answers with numbers, a chart and every step it took.</p>
    </div>
    <div class="stats">
      <div class="stat"><div class="v">22,000</div><div class="l">orders in the demo store</div></div>
      <div class="stat"><div class="v">5,000</div><div class="l">customers across India</div></div>
      <div class="stat"><div class="v">240</div><div class="l">products in 8 categories</div></div>
      <div class="stat"><div class="v">90%</div><div class="l">accurate on a 40-question benchmark</div></div>
    </div>""", unsafe_allow_html=True)
    st.markdown('<div class="section-title">Try one of these</div>', unsafe_allow_html=True)
    suggestion_grid(EXAMPLES, "demo")
elif not history:
    n_rows = sum(t.rows for t in up["tables"])
    st.markdown(f'<div class="ready"><div class="tick">✓</div><div><div class="t1">Your data is ready</div>'
                f'<div class="t2">{len(up["tables"])} table{"s" if len(up["tables"]) > 1 else ""} · {n_rows:,} rows '
                f'from {html.escape(", ".join(up["files"]))}</div></div></div>', unsafe_allow_html=True)
    for t in up["tables"]:
        chips = "".join(f'<span class="col {k}" title="{html.escape(o or c)}">{KIND_ICON[k]} {c}</span>'
                        for c, o, k in t.columns)
        st.markdown(f'<div class="tcard"><div class="head"><span class="tname">{t.name}</span>'
                    f'<span class="tmeta">{t.rows:,} rows · {len(t.columns)} columns · from '
                    f'{html.escape(t.source)}</span></div><div class="cols">{chips}</div>'
                    f'<div class="legend"># number · 📅 date · Aa text</div></div>', unsafe_allow_html=True)
    fixes = [(t.name, f) for t in up["tables"] for f in t.fixes]
    c1, c2 = st.columns(2)
    with c1.expander(f"🧹 What I cleaned up ({len(fixes)})", expanded=False):
        for tname, f in fixes or [("", "Nothing needed: the file was already clean.")]:
            where = f"<b>{tname}</b>: " if tname and len(up["tables"]) > 1 else ""
            st.markdown(f'<div class="fix">• {where}{html.escape(f)}</div>', unsafe_allow_html=True)
    with c2.expander("👀 Preview the first rows", expanded=False):
        con = sqlite3.connect(f"file:{Path(up['db']).as_posix()}?mode=ro", uri=True)
        try:
            for t in up["tables"]:
                st.caption(t.name)
                st.dataframe(pd.read_sql_query(f'SELECT * FROM "{t.name}" LIMIT 20', con),
                             hide_index=True, use_container_width=True, height=240)
        finally:
            con.close()
    st.markdown('<div class="section-title">Questions you could ask</div>', unsafe_allow_html=True)
    icons = ["💡", "📈", "🏆", "🔎", "🧩", "🗓"]
    suggestion_grid([(icons[i % 6], q, "") for i, q in enumerate(up["questions"])], "up")
else:
    badge = (f'<span class="source-badge">📁 {html.escape(", ".join(up["files"]))}</span>' if source == FILES
             else '<span class="source-badge demo">🛒 Demo store</span>')
    st.markdown(f'<div class="topbar"><div class="left"><div class="logo">📊</div><div><div class="name">AskData</div>'
                '<div class="tag">Ask follow-ups: "and in 2024?", "break that down by region"</div></div></div>'
                f'{badge}</div>', unsafe_allow_html=True)
    for i, (q, r) in enumerate(history):
        with st.chat_message("user", avatar="🧑"):
            st.markdown(q)
        with st.chat_message("assistant", avatar="📊"):
            render_result(r, f"{dataset}_{i}", inr)

placeholder = ("Ask a question about sales, customers, products or deliveries…" if source == DEMO
               else "Ask a question about your data…")
question = st.chat_input(placeholder)
question = question or st.session_state.pop("pending", None)
if question:
    ask(question, history, provider, model, db_path, dataset)
