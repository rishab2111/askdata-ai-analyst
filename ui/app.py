"""
AskData chat UI.

Run:  streamlit run ui/app.py
"""

from __future__ import annotations

import html
import sqlite3
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app.agent import Agent, AgentResult  # noqa: E402
from app.charts import auto_chart, nice_label  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.query_log import log_result  # noqa: E402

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
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# ---------------- helpers ----------------
@st.cache_resource(show_spinner=False)
def get_agent(provider: str, model: str) -> Agent:
    return Agent(get_settings(provider=provider, model=model))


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
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        names = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        return [(n, con.execute(f'SELECT COUNT(*) FROM "{n}"').fetchone()[0]) for n in names]
    finally:
        con.close()


TOOL_TEXT = {
    "distinct_values": "Looked up the real values stored in a column",
    "describe_table": "Inspected a table's columns",
    "run_sql": "Ran a SQL query",
    "make_chart": "Drew a chart",
}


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


def render_result(r: AgentResult, key: str) -> None:
    st.markdown(r.answer)
    st.markdown(meta_pills(r), unsafe_allow_html=True)
    if r.error:
        st.warning(r.error, icon="⚠️")
    fig = r.chart or auto_chart(r.df)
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
                                   "text/csv", key=f"dl_{key}")
            elif name.endswith("SQL"):
                st.code(r.sql, language="sql", wrap_lines=True)
                st.caption("Checked by the SQL guardrails and run on a read-only connection.")
            else:
                render_trace(r)


def ask(question: str, provider: str, model: str) -> None:
    with st.chat_message("user", avatar="🧑"):
        st.markdown(question)
    with st.chat_message("assistant", avatar="📊"):
        with st.status("Analysing your question…", expanded=False) as status:
            st.write("Reading the schema · looking up values · writing and checking SQL")
            agent = get_agent(provider, model)
            past = [(q, r.answer) for q, r in st.session_state.history]
            result = agent.ask(question, history=past)
            log_result(agent.settings.log_db_path, result, source="ui")
            status.update(label=f"Done in {result.latency_s:.1f}s", state="error" if result.error else "complete")
    st.session_state.history.append((question, result))
    st.rerun()  # redraw the whole chat with the new answer in place


# ---------------- sidebar ----------------
defaults = get_settings()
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

    with st.expander("Model settings"):
        provider = st.selectbox("Provider", ["ollama", "anthropic"], key="provider",
                                index=0 if defaults.provider == "ollama" else 1,
                                help="ollama = free local model on your GPU · anthropic = Claude API (needs a key)")
        fallback = defaults.model if provider == defaults.provider else (
            "gemma4:e4b" if provider == "ollama" else "claude-opus-5-5")
        model = st.text_input("Model", value=fallback, key="model")

    st.markdown('<div class="side-label">What\'s in the data</div>', unsafe_allow_html=True)
    rows = "".join(f'<div class="tbl"><span>{n}</span><span>{c:,}</span></div>'
                   for n, c in table_sizes(str(defaults.db_path)))
    st.markdown(rows + '<div style="font-size:.78rem;color:#64748B;margin-top:8px">Indian e-commerce store · '
                'Jan 2024 – Dec 2025</div>', unsafe_allow_html=True)

    st.markdown('<div class="side-label">Safety</div>', unsafe_allow_html=True)
    st.markdown('<div class="guard">🔒 Read-only database<br>🛡 Every query checked by a SQL parser<br>'
                '⏱ 5-second query timeout · row limit</div>', unsafe_allow_html=True)

    st.write("")
    if st.button("New chat", icon="✨", use_container_width=True, disabled=not st.session_state.get("history")):
        st.session_state.history = []
        st.rerun()

# ---------------- main ----------------
st.session_state.setdefault("history", [])
history = st.session_state.history

if not history:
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
    cols = st.columns(3, gap="small")
    for i, (icon, q, hint) in enumerate(EXAMPLES):
        with cols[i % 3]:
            if st.button(f"{icon}  {q}  \n:gray[{hint}]", key=f"sugg_{i}", use_container_width=True):
                st.session_state.pending = q
else:
    st.markdown('<div class="topbar"><div class="logo">📊</div><div><div class="name">AskData</div>'
                '<div class="tag">Ask follow-ups: "and in 2024?", "break that down by region"</div></div></div>',
                unsafe_allow_html=True)
    for i, (q, r) in enumerate(history):
        with st.chat_message("user", avatar="🧑"):
            st.markdown(q)
        with st.chat_message("assistant", avatar="📊"):
            render_result(r, str(i))

question = st.chat_input("Ask a question about sales, customers, products or deliveries…")
question = question or st.session_state.pop("pending", None)
if question:
    ask(question, provider, model)
