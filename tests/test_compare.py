import pandas as pd

from app.db import run_query
from evals.compare import results_match
from evals.run_eval import load_questions


def df(**cols):
    return pd.DataFrame(cols)


def test_same_values_different_column_names_and_order():
    gold = df(category=["A", "B"], rev=[10.0, 20.0])
    pred = df(revenue_inr=[20.004, 10.0], cat=["B", "A"], orders=[1, 2])  # extra column, other order
    assert results_match(gold, pred)


def test_swapped_labels_rejected():
    gold = df(category=["A", "B"], rev=[10.0, 20.0])
    pred = df(category=["A", "B"], rev=[20.0, 10.0])
    assert not results_match(gold, pred)


def test_ordered():
    gold = df(p=["x", "y"], v=[2.0, 1.0])
    assert results_match(gold, df(p=["x", "y"], v=[2, 1]), ordered=True)
    assert not results_match(gold, df(p=["y", "x"], v=[1, 2]), ordered=True)


def test_tolerance_and_row_count():
    assert results_match(df(x=[37.7]), df(pct=[37.68]))
    assert not results_match(df(x=[37.7]), df(pct=[39.0]))
    assert not results_match(df(x=[1, 2]), df(x=[1]))
    assert not results_match(df(x=[1]), None)


def test_every_gold_query_runs(db_path):
    qs = load_questions()
    assert len(qs) == 40 and len({q["id"] for q in qs}) == 40
    for q in qs:
        r = run_query(db_path, q["sql"], max_rows=1000)
        assert not r.df.empty, q["id"]
        assert results_match(r.df, r.df, q.get("ordered", False)), q["id"]


def test_percentage_matches_fraction():
    gold = pd.DataFrame({"cat": ["A", "B"], "r": [0.025, 0.024]})
    pred = pd.DataFrame({"category": ["A", "B"], "pct": [2.5, 2.4]})
    assert results_match(gold, pred, ordered=True)
    assert not results_match(gold, pd.DataFrame({"category": ["A", "B"], "pct": [25.0, 24.0]}), ordered=True)
