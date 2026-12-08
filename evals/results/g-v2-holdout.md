# Eval: g-v2-holdout

Model: `ollama/gemma4:e4b · prompt v2 (re-graded)` · 2026-12-08

| Metric | Value |
|---|---|
| **Execution accuracy** | **90.0%** (9/10) |
| Easy / Medium / Hard | 0.0% / 100.0% / 100.0% |
| Median latency (p90) | 13.0s (27.8s) |
| Avg tool calls | 1.7 |
| Correct after fixing a SQL error | 0 |
| Avg tokens / question | 5,734 |
| Total cost | $0.0 |

## Failures

### x01 (easy): How many products have a list price above 10,000 rupees?

**Agent answer:** There are 13 products that cost more than ₹10,000.

Agent SQL:
```sql
SELECT COUNT(product_id) FROM products WHERE cost > 10000
```
Gold SQL:
```sql
SELECT COUNT(*) FROM products WHERE price > 10000
```
