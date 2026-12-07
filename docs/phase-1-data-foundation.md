# Phase 1: Data foundation

**Goal:** build a realistic business database and prove you can analyse it by hand with SQL *before* asking an AI to do it.

## What you built

| File | What it does |
|---|---|
| `data/generate_raw.py` | Generates 2 years of e-commerce data for an Indian online store (5,000 customers, 22,000 orders, 6 tables) and makes it messy on purpose |
| `data/clean_load.py` | Cleans the data, logs every fix, and loads it into SQLite with a proper schema (primary keys, foreign keys, CHECK constraints, indexes) |
| `data/build.py` | Runs both steps: `python -m data.build` |
| `sql/analysis/business_questions.sql` | 15 business questions answered with hand-written SQL |
| `scripts/run_analysis.py` | Runs the 15 queries, writes `reports/phase1_insights.md`, draws 4 charts into `media/phase1/` |
| `reports/data_quality.md` | Everything that was wrong with the raw data and how it was fixed |

## The database (star-like schema)

```
customers ──< orders ──< order_items >── products
                 │
                 ├──< payments
                 └──< reviews
```

`──<` means "one to many". For example, one customer has many orders.

## Key concepts to understand (interviewers ask about these)

1. **Why clean data first?** The AI agent in Phase 3 will write SQL against this database. If "Bangalore" and "Bengaluru" are both there, every answer about that city is wrong. *Garbage in, garbage out.*
2. **Why log the fixes instead of fixing silently?** Data people need to trust the numbers. A data quality report shows *what* changed and *why*.
3. **Why not delete delivered orders that have no delivery date?** Deleting them would understate revenue. We keep them and exclude them only from delivery-time analysis.
4. **SQL techniques used:** `JOIN`, `GROUP BY`, CTEs (`WITH ...`), `CASE WHEN`, conditional aggregation (`AVG(condition)` gives a percentage), date functions (`strftime`, `julianday`), window-free year-over-year comparison.
5. **Why are these 15 queries important later?** They become the **ground truth** for testing the AI in Phase 4. You know these answers are right because you wrote and checked the SQL yourself.

## Findings (from `reports/phase1_insights.md`)

- **Festive season:** October and November average ₹1.13 crore/month vs ₹0.59 crore in other months (**1.9×**).
- **Delivery:** North-East orders take **12.1 days** on average vs 4.6 in the South; **39%** arrive late.
- **Reviews:** late orders average **3.27★** vs **4.27★** on time, and 24% of late orders get 1-2★ (vs 1.8%).
- **Loyalty:** referral customers place **8.6 orders** each vs 2.9 for paid-ads customers.
- **Margins:** Electronics is the biggest category by revenue but has a **2.4%** gross margin after discounts.

## Run it yourself

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python -m data.build
python -m scripts.run_analysis
```

## Push to GitHub

```bash
git push -u origin main --tags
```

## Interview questions you can now answer

- "Walk me through how you cleaned this dataset." → see `reports/data_quality.md`
- "How did you calculate late delivery %?" → `AVG(delivered_date > estimated_delivery_date)` gives 1/0 per row, so the average is the share.
- "What would you recommend to the business?" → fix North-East logistics (late orders lose a full star), double down on referral programmes, review Electronics discounting.
