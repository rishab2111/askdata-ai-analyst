# LinkedIn post #2 (after Phase 3)

**Attach:** the video `media/phase3/demo.mp4` (LinkedIn plays MP4 natively; upload it directly, don't link it).
If you'd rather post images, use `media/phase3/01_answer.png`, `media/phase3/02_sql_and_trace.png`, `media/phase3/03_answer.png`.

**Post text:**

---

My AI agent got the SQL right… and then misread its own results. 🤦

I'm building AskData, an AI data analyst you can ask business questions in plain English. It writes SQL, runs it, checks the result and draws a chart. It all runs on a free local LLM on my laptop GPU (RTX 5060).

What I learned building Phase 3:

1️⃣ A pipeline isn't enough. My first version (1 LLM call → SQL) failed on "customers in Bangalore". The data says "Bengaluru". The agent version can look up the real values first, then query.

2️⃣ Errors are information. When a query fails, the error goes back to the model and it fixes its own SQL instead of crashing.

3️⃣ Don't make an LLM do math. The SQL was right, but the model wrote "December was the peak" (it was November) and "₹132 crore" (it was ₹1.33 crore). The fix wasn't a better prompt. I compute the key facts (max, min, totals, shares) in Python and hand them to the model to copy.

4️⃣ Guardrails are non-negotiable: read-only database, SQL checks, a 5-second timeout, a row limit and a step limit.

🎥 Demo: 3 questions → SQL → answers → charts (waiting time sped up)

Built with Python, SQLite, Ollama (qwen3-coder), Streamlit and Plotly. The agent loop is about 60 lines of hand-written Python, with no framework, so I can explain every line.

Next: a 40-question benchmark to measure how often it's actually right. 📏

Code: [your GitHub link]

#AI #LLM #AIAgents #Python #SQL #DataAnalytics #BuildInPublic

---

**Tips**
- Native video gets far more reach than a YouTube link.
- The first 2 lines decide whether people click "see more". Keep the hook short.
