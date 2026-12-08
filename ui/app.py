"""
AskData chat UI.

Run:  streamlit run ui/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st  # noqa: E402

from app.agent import Agent, AgentResult  # noqa: E402
from app.charts import auto_chart  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.query_log import log_result  # noqa: E402

st.set_page_config(page_title="AskData", page_icon="📊", layout="wide")

EXAMPLES = [
    "Which product categories bring the most revenue?",
    "Show the monthly revenue trend for 2025",
    "Do late deliveries get worse review scores?",
    "Which customers in Bangalore spent the most?",
    "Which acquisition channel brings the most loyal customers?",
]

st.markdown("""
<style>
  .block-container {padding-top: 2rem; max-width: 1100px;}
  div[data-testid="stMetricValue"] {font-size: 1.05rem;}
  .askdata-sub {color: #64748b; margin-top: -0.6rem; margin-bottom: 1.2rem;}
</style>""", unsafe_allow_html=True)


@st.cache_resource(show_spinner=False)
def get_agent(provider: str, model: str) -> Agent:
    return Agent(get_settings(provider=provider, model=model))


def render_result(r: AgentResult, key: str) -> None:
    st.markdown(r.answer)
    fig = r.chart or auto_chart(r.df)
    if fig is not None:
        st.plotly_chart(fig, use_container_width=True, key=f"chart_{key}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Time", f"{r.latency_s:.1f}s")
    c2.metric("Tool calls", len(r.steps))
    c3.metric("Tokens", f"{r.usage.input_tokens + r.usage.output_tokens:,}")
    c4.metric("Cost", f"${r.cost_usd:.4f}" if r.cost_usd else "Free (local GPU)")
    if r.df is not None and not r.df.empty:
        with st.expander(f"Data ({len(r.df)} rows)"):
            st.dataframe(r.df, use_container_width=True, hide_index=True)
    if r.sql:
        with st.expander("SQL"):
            st.code(r.sql, language="sql")
    with st.expander(f"Agent trace ({len(r.steps)} steps)"):
        for i, s in enumerate(r.steps, 1):
            icon = "🔴" if s.is_error else "🟢"
            st.markdown(f"**{icon} Step {i}: `{s.tool}`** · {s.ms:.0f} ms")
            st.code(s.args.get("sql") or s.args, language="sql" if "sql" in s.args else None)
            st.text(s.output[:800])
    if r.error:
        st.warning(r.error)


# ---------------- sidebar ----------------
with st.sidebar:
    st.markdown("### ⚙️ Model")
    defaults = get_settings()
    provider = st.selectbox("Provider", ["ollama", "anthropic"],
                            index=0 if defaults.provider == "ollama" else 1,
                            help="ollama = free local model on your GPU · anthropic = Claude API (needs a key)")
    model = st.text_input("Model", value=defaults.model if provider == defaults.provider
                          else ("gemma4:e4b" if provider == "ollama" else "claude-opus-5-5"))
    st.markdown("### 💡 Try asking")
    for ex in EXAMPLES:
        if st.button(ex, use_container_width=True):
            st.session_state.pending = ex
    st.divider()
    if st.button("🗑️ Clear chat", use_container_width=True):
        st.session_state.history = []
        st.rerun()
    st.caption("Read-only access · SQL guardrails · 5s query timeout")

# ---------------- main ----------------
st.title("📊 AskData")
st.markdown('<p class="askdata-sub">Ask questions about the store\'s sales, customers and deliveries '
            'in plain English. The agent writes and runs the SQL for you.</p>', unsafe_allow_html=True)

st.session_state.setdefault("history", [])

for i, (q, r) in enumerate(st.session_state.history):
    with st.chat_message("user"):
        st.markdown(q)
    with st.chat_message("assistant", avatar="📊"):
        render_result(r, str(i))

question = st.chat_input("e.g. Which region grew fastest from 2024 to 2025?")
question = question or st.session_state.pop("pending", None)

if question:
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant", avatar="📊"):
        with st.spinner("Thinking, querying, checking…"):
            agent = get_agent(provider, model)
            past = [(q, r.answer) for q, r in st.session_state.history]
            result = agent.ask(question, history=past)
            log_result(agent.settings.log_db_path, result, source="ui")
        render_result(result, str(len(st.session_state.history)))
    st.session_state.history.append((question, result))
