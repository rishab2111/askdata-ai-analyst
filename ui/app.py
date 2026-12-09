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
import streamlit as st  # noqa: E402

from app.agent import Agent, AgentResult  # noqa: E402
from app.charts import auto_chart, nice_label  # noqa: E402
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

CSS = """
<style>
  :root { --ink:#0F172A; --muted:#64748B; --line:#E5E7EF; --brand:#4F46E5; --brand2:#7C3AED; --soft:#F5F6FB; }
  html, body, [class*="css"], .stMarkdown, button, input, textarea {
    font-family: "Segoe UI", Inter, system-ui, -apple-system, sans-serif !important; }
  [data-testid="stToolbar"], [data-testid="stDecoration"], #MainMenu, footer { display:none !important; }
  [data-testid="stHeader"] { background: transparent; }
  .block-container { padding-top: 1.6rem; padding-bottom: 7rem; max-width: 1080px; }

  /* ---------- hero ---------- */
  .hero { background: linear-gradient(135deg, #4F46E5 0%, #7C3AED 55%, #A855F7 100%); color: white;
          border-radius: 22px; padding: 34px 36px 30px; margin-bottom: 26px; position: relative; overflow: hidden;
          box-shadow: 0 18px 40px -18px rgba(79,70,229,.55); }
  .hero:after { content:""; position:absolute; right:-80px; top:-80px; width:300px; height:300px; border-radius:50%;
                background: radial-gradient(circle, rgba(255,255,255,.18), rgba(255,255,255,0) 70%); }
  .hero .kicker { font-size:.78rem; letter-spacing:.12em; text-transform:uppercase; opacity:.85; font-weight:600; }
  .hero h1 { color:white; font-size:2.35rem; font-weight:750; margin:.25rem 0 .4rem; padding:0; line-height:1.15; }
  .hero p { font-size:1.05rem; opacity:.92; max-width:640px; margin:0 0 1.2rem; }
  .chips { display:flex; flex-wrap:wrap; gap:8px; }
  .chip { background: rgba(255,255,255,.16); border:1px solid rgba(255,255,255,.25); border-radius:999px;
          padding:5px 12px; font-size:.84rem; backdrop-filter: blur(4px); }
  .section-title { font-weight:650; color:var(--ink); font-size:1.02rem; margin: 4px 0 10px; }

  /* ---------- suggestion cards ---------- */
  div[class*="st-key-sugg_"] button { background:white; border:1px solid var(--line); border-radius:16px;
      height:104px; padding:14px 16px; display:flex; text-align:left; justify-content:flex-start; align-items:flex-start;
      box-shadow: 0 1px 2px rgba(15,23,42,.04); transition: all .15s ease; }
  div[class*="st-key-sugg_"] button p { text-align:left; font-size:.95rem; color:var(--ink); line-height:1.45; }
  div[class*="st-key-sugg_"] button * { white-space:normal !important; overflow:visible !important;
      text-overflow:clip !important; }
  div[class*="st-key-sugg_"] button p:last-child { font-size:.8rem; margin-top:4px; }
  div[class*="st-key-sugg_"] button > div { width:100%; justify-content:flex-start !important; align-items:flex-start !important; }
  div[class*="st-key-sugg_"] button [data-testid="stMarkdownContainer"] { text-align:left; width:100%; }
  div[class*="st-key-sugg_"] button:hover { border-color:#A5B4FC; transform: translateY(-2px);
      box-shadow: 0 10px 24px -12px rgba(79,70,229,.45); }

  /* ---------- compact header once chatting ---------- */
  .topbar { display:flex; align-items:center; gap:12px; margin-bottom:18px; }
  .logo { width:40px; height:40px; border-radius:12px; display:flex; align-items:center; justify-content:center;
          background: linear-gradient(135deg,#4F46E5,#7C3AED); color:white; font-size:20px;
          box-shadow: 0 6px 16px -6px rgba(79,70,229,.6); }
  .topbar .name { font-weight:750; font-size:1.25rem; color:var(--ink); line-height:1.1; }
  .topbar .tag { color:var(--muted); font-size:.85rem; }

  /* ---------- chat ---------- */
  [data-testid="stChatMessage"] { background:transparent; padding: 6px 0; gap: 14px; }
  [data-testid="stChatMessageContent"][aria-label="Chat message from user"] {
      background: #EEF0FF; border-radius: 4px 16px 16px 16px; padding: 10px 16px; color: var(--ink);
      font-weight: 550; flex: 0 1 auto; width: auto; margin-left: 0 !important; margin-right: auto !important; }
  [data-testid="stChatMessageContent"][aria-label="Chat message from assistant"] {
      background: white; border: 1px solid var(--line); border-radius: 4px 18px 18px 18px; padding: 18px 22px 12px;
      box-shadow: 0 8px 28px -18px rgba(15,23,42,.25); }
  [data-testid="stChatMessage"] > div[aria-hidden="true"] { border-radius: 12px; width: 36px; height: 36px;
      font-size: 18px; display:flex; align-items:center; justify-content:center; background:#F1F5F9; }
  [data-testid="stChatMessage"]:has([aria-label="Chat message from assistant"]) > div[aria-hidden="true"] {
      background: linear-gradient(135deg,#4F46E5,#7C3AED); }

  .meta { display:flex; flex-wrap:wrap; gap:6px; margin: 6px 0 10px; }
  .pill { display:inline-flex; align-items:center; gap:5px; background: var(--soft); border:1px solid var(--line);
          color:#334155; border-radius:999px; padding:3px 10px; font-size:.78rem; white-space:nowrap; }
  .pill.ok { background:#ECFDF5; border-color:#A7F3D0; color:#047857; }
  .pill.free { background:#EEF2FF; border-color:#C7D2FE; color:#4338CA; }

  /* tabs */
  [data-testid="stTab"] { padding: 6px 12px; border-radius: 10px 10px 0 0; }
  [data-testid="stTab"] p { font-size: .88rem; font-weight: 600; }

  /* agent trace timeline */
  .step { display:flex; gap:12px; align-items:flex-start; margin: 12px 0 4px; }
  .dot { width:26px; height:26px; flex:none; border-radius:50%; display:flex; align-items:center; justify-content:center;
         font-size:.78rem; font-weight:700; color:white; background:#10B981; }
  .dot.err { background:#E11D48; }
  .step .what { font-weight:650; color:var(--ink); font-size:.92rem; }
  .step .what code { background:#EEF2FF; color:#4338CA; padding:1px 6px; border-radius:6px; font-size:.82rem; }
  .step .ms { color:var(--muted); font-size:.8rem; margin-left:6px; }
  .step .desc { color:var(--muted); font-size:.82rem; }

  /* chat input */
  [data-testid="stChatInput"] { border-radius: 16px !important; border: 1px solid #C7D2FE !important;
      box-shadow: 0 10px 30px -14px rgba(79,70,229,.45); background: white; }
  [data-testid="stBottom"] > div { background: linear-gradient(180deg, rgba(255,255,255,0), #fff 35%); }

  /* ---------- sidebar ---------- */
  [data-testid="stSidebar"] { background: #FAFAFD; border-right: 1px solid var(--line); }
  [data-testid="stSidebar"] .block-container { padding-top: 1.2rem; }
  .side-brand { display:flex; align-items:center; gap:10px; margin-bottom: 14px; }
  .side-brand .name { font-weight:750; font-size:1.15rem; color:var(--ink); }
  .status { display:flex; align-items:center; gap:8px; background:white; border:1px solid var(--line);
            border-radius:12px; padding:10px 12px; font-size:.85rem; color:#334155; margin-bottom: 12px; }
  .status b { color: var(--ink); }
  .live { width:9px; height:9px; border-radius:50%; background:#10B981; box-shadow:0 0 0 4px rgba(16,185,129,.18); flex:none; }
  .live.off { background:#E11D48; box-shadow:0 0 0 4px rgba(225,29,72,.15); }
  .side-label { font-size:.72rem; letter-spacing:.1em; text-transform:uppercase; color:var(--muted);
                font-weight:650; margin: 18px 0 8px; }
  .tbl { display:flex; justify-content:space-between; font-size:.85rem; color:#334155; padding:5px 2px;
         border-bottom: 1px dashed var(--line); }
  .tbl span:last-child { color: var(--muted); font-variant-numeric: tabular-nums; }
  .guard { font-size:.8rem; color:#334155; line-height:1.9; }
  [data-testid="stSidebar"] [data-testid="stButtonGroup"], [data-testid="stSidebar"] [data-testid="stButtonGroup"] > div
      { width: 100%; display: flex; }
  [data-testid="stSidebar"] [data-testid="stButtonGroup"] button { flex: 1 1 0; max-width: none; min-width: 0; }
  [data-testid="stSidebar"] .stElementContainer:has([data-testid="stButtonGroup"]) { width: 100% !important; }
  [data-testid="stSidebar"] [data-testid="stButtonGroup"] > div { max-width: none !important; width: 100% !important; }

  /* ---------- upload ---------- */
  .hero.files { background: linear-gradient(135deg, #0F766E 0%, #0EA5E9 60%, #6366F1 100%);
                box-shadow: 0 18px 40px -18px rgba(14,165,233,.55); }
  [data-testid="stFileUploaderDropzone"] { border: 2px dashed #A5B4FC !important; background: #F8F9FF !important;
      border-radius: 18px !important; padding: 28px 20px !important; }
  [data-testid="stFileUploaderDropzone"]:hover { border-color: #6366F1 !important; background: #EEF0FF !important; }
  .features { display:grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin: 18px 0 8px; }
  .feature { background:white; border:1px solid var(--line); border-radius:14px; padding:14px 16px; }
  .feature b { display:block; color:var(--ink); font-size:.92rem; margin-bottom:2px; }
  .feature span { color:var(--muted); font-size:.82rem; line-height:1.4; }
  .ready { display:flex; align-items:center; gap:12px; margin: 4px 0 14px; }
  .ready .tick { width:38px; height:38px; border-radius:12px; background:#ECFDF5; color:#047857; font-size:20px;
                 display:flex; align-items:center; justify-content:center; border:1px solid #A7F3D0; }
  .ready .t1 { font-weight:750; font-size:1.2rem; color:var(--ink); line-height:1.15; }
  .ready .t2 { color:var(--muted); font-size:.86rem; }
  .tcard { background:white; border:1px solid var(--line); border-radius:16px; padding:16px 18px; margin-bottom:12px;
           box-shadow: 0 6px 20px -16px rgba(15,23,42,.3); }
  .tcard .head { display:flex; justify-content:space-between; align-items:baseline; gap:10px; margin-bottom:10px; }
  .tcard .tname { font-weight:700; color:var(--ink); font-family: Consolas, "Cascadia Mono", monospace; font-size:.95rem; }
  .tcard .tmeta { color:var(--muted); font-size:.8rem; }
  .cols { display:flex; flex-wrap:wrap; gap:6px; }
  .col { border-radius:8px; padding:3px 8px; font-size:.78rem; border:1px solid; white-space:nowrap; }
  .col.number { background:#EEF2FF; border-color:#C7D2FE; color:#3730A3; }
  .col.date { background:#FFF7ED; border-color:#FED7AA; color:#9A3412; }
  .col.text { background:#F8FAFC; border-color:#E2E8F0; color:#334155; }
  .legend { color:var(--muted); font-size:.76rem; margin-top:10px; }
  .fix { font-size:.84rem; color:#334155; padding:3px 0; }
  .source-badge { display:inline-flex; align-items:center; gap:6px; background:#F0FDFA; border:1px solid #99F6E4;
                  color:#0F766E; border-radius:999px; padding:3px 10px; font-size:.8rem; font-weight:600; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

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
                st.plotly_chart(fig, use_container_width=True, key=f"chart_{key}",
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
    st.markdown('<div class="side-brand"><div class="logo">📊</div><div class="name">AskData</div></div>',
                unsafe_allow_html=True)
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
        st.markdown(rows + '<div style="font-size:.78rem;color:#64748B;margin-top:8px">Indian e-commerce store · '
                    'Jan 2024 – Dec 2025</div>', unsafe_allow_html=True)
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
            st.caption("Upload a CSV, Excel, JSON or Parquet file to start.")

    st.write("")
    with st.expander("Model settings"):
        st.selectbox("Provider", ["ollama", "anthropic"], key="provider",
                     index=0 if defaults.provider == "ollama" else 1,
                     help="ollama = free local model on your GPU · anthropic = Claude API (needs a key)")
        p = st.session_state.get("provider", defaults.provider)
        st.text_input("Model", value=defaults.model if p == defaults.provider else (
            "gemma4:e4b" if p == "ollama" else "claude-opus-5-5"), key="model")

    st.markdown('<div class="side-label">Safety</div>', unsafe_allow_html=True)
    st.markdown('<div class="guard">🔒 Read-only database<br>🛡 Every query checked by a SQL parser<br>'
                '⏱ 5-second query timeout · row limit<br>💻 Your files stay on this computer</div>',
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
    <div class="hero files">
      <div class="kicker">Bring your own data</div>
      <h1>Upload a file. Ask it anything.</h1>
      <p>Drop in a spreadsheet or export from any tool. AskData turns it into tables, tidies messy numbers and
         dates, and then answers your questions with SQL, numbers and charts.</p>
      <div class="chips"><span class="chip">📄 CSV · TSV</span><span class="chip">📊 Excel (every sheet)</span>
        <span class="chip">🧾 JSON</span><span class="chip">🗃 Parquet</span><span class="chip">Up to 50 MB</span></div>
    </div>""", unsafe_allow_html=True)
    files = st.file_uploader("Upload files", type=["csv", "tsv", "txt", "xlsx", "xls", "json", "parquet"],
                             accept_multiple_files=True, label_visibility="collapsed")
    c1, c2 = st.columns([1, 2.4])
    use_sample = c1.button("☕ Try a sample: café sales", use_container_width=True,
                           help="A deliberately messy CSV: ₹ prices stored as text, dd/mm/yyyy dates, blank ratings")
    c2.caption("Several files at once is fine: each becomes its own table, and AskData can join them on "
               "shared columns.")
    st.markdown("""
    <div class="features">
      <div class="feature"><b>🧹 Cleans as it loads</b><span>"₹1,250" and "12%" become numbers, any date format
        becomes YYYY-MM-DD, duplicate rows are dropped.</span></div>
      <div class="feature"><b>🧠 Understands your columns</b><span>Original headers and example values are shown to
        the AI, so it knows what "Amt (incl GST)" means.</span></div>
      <div class="feature"><b>🔒 Private and read-only</b><span>Files are stored only on this computer and can't be
        changed by any question.</span></div>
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
      <div class="kicker">AI data analyst</div>
      <h1>Ask your data anything.</h1>
      <p>Type a business question in plain English. AskData writes the SQL, runs it, checks the result
         and answers with numbers and a chart, and shows you exactly how it got there.</p>
      <div class="chips">
        <span class="chip">🛒 22,000 orders</span><span class="chip">👥 5,000 customers</span>
        <span class="chip">📦 240 products</span><span class="chip">🎯 90% accurate on a 40-question benchmark</span>
      </div>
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
             else '<span class="source-badge" style="background:#EEF2FF;border-color:#C7D2FE;color:#4338CA">'
                  '🛒 Demo store</span>')
    st.markdown(f'<div class="topbar"><div class="logo">📊</div><div><div class="name">AskData {badge}</div>'
                '<div class="tag">Ask follow-ups: "and in 2024?", "break that down by region"</div></div></div>',
                unsafe_allow_html=True)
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
