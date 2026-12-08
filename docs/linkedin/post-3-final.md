# LinkedIn post #3 (the big one, after Phases 4-6)

**Attach (best option):** the video `media/final/demo.mp4`. Upload it directly; LinkedIn plays MP4 natively.
**Or a carousel of images, in this order:**
1. `media/final/02_answer.png` (the agent answering a question with a chart)
2. `media/phase4/eval_results.png` (the accuracy chart: this is the slide that makes people stop)
3. `media/architecture.png` (how it works)
4. `media/final/02_sql_and_trace.png` (it shows its work)

**Post text:**

---

I added more rules to my AI agent's prompt, and it got worse. 📉

For the last few weeks I've been building AskData: an AI data analyst you can ask business questions in plain English. It writes the SQL, runs it, checks the result and answers with a chart. It all runs on a free local model on my laptop GPU.

The part I'm proudest of isn't the demo. It's that I can tell you exactly how often it's right:

✅ 90% of 40 business questions answered exactly right (80% of the hard ones)
⚡ About 10 seconds per question on an RTX 5060, at ₹0 per query
🔒 Read-only by design: "delete all cancelled orders" gets politely refused

What building the benchmark taught me:

1️⃣ My grader had bugs. 6 of the first "failures" were my mistakes: ambiguous questions, and a check that marked 2.5% wrong because the gold answer was 0.025. Read your failures before you trust your score.

2️⃣ More prompt rules ≠ better. I added a rule for each mistake I saw. Accuracy dropped from 90% to 82.5%. The small model started forgetting the basics (like excluding cancelled orders). I kept the simplest prompt.

3️⃣ Hold some questions back. 10 questions I never tuned on told me whether my fixes generalised or I was just teaching to the test.

4️⃣ Pick the model with data. gemma4 was 15 points more accurate and 3× faster than the coding model I started with.

Under the hood: a hand-written agent loop (no framework), SQL guardrails built on a real SQL parser, a FastAPI service, query logging, 55 automated tests on GitHub Actions, and Docker.

Code, benchmark and every phase write-up: [your GitHub link]

What would you ask a data analyst AI first? 👇

#AI #LLM #AIAgents #Evaluation #Python #SQL #DataAnalytics #BuildInPublic

---

**Tips**
- Post Tuesday-Thursday morning (8-10 am IST) for the most reach.
- Put the GitHub link in the post text, not only in a comment. Recruiters click it.
- Reply to every comment in the first hour; that's when LinkedIn decides whether to show it to more people.
- Pin the post to your profile's Featured section, and add the project to the Projects section with the same GitHub link.
