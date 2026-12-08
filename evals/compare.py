"""Compare a predicted query result with the gold result ("execution accuracy")."""

from __future__ import annotations

import math

import pandas as pd

REL_TOL = 0.005  # numbers within 0.5% count as equal (e.g. 37.68 vs 37.7)
# A share may be returned as a fraction (0.025) or a percentage (2.5): both are the right answer.
SCALES = (1, 0.01, 100)


def _norm(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).replace(",", ""))
    except ValueError:
        return str(v).strip().lower()


def _eq(a, b) -> bool:
    if isinstance(a, float) and isinstance(b, float):
        return math.isclose(a, b, rel_tol=REL_TOL, abs_tol=0.01)
    return a == b


def _scaled(col: list, k: float) -> list | None:
    if k == 1:
        return col
    if not all(isinstance(v, float) or v is None for v in col):
        return None
    return [None if v is None else v * k for v in col]


def _col_matches(gold: list, pred: list, ordered: bool) -> bool:
    if len(gold) != len(pred):
        return False
    if ordered:
        return all(_eq(g, p) for g, p in zip(gold, pred))
    remaining = list(pred)
    for g in gold:
        for i, p in enumerate(remaining):
            if _eq(g, p):
                remaining.pop(i)
                break
        else:
            return False
    return True


def results_match(gold: pd.DataFrame, pred: pd.DataFrame | None, ordered: bool = False) -> bool:
    """True if every gold column is matched by some predicted column with the same values.

    Extra predicted columns are fine (the agent may add helpful context such as counts),
    but row counts must agree.  Unordered comparison matches values per column, then
    checks that whole rows line up, so swapped labels are not accepted.
    """
    if pred is None or len(gold) != len(pred):
        return False
    g = gold.map(_norm) if hasattr(gold, "map") else gold.applymap(_norm)
    p = pred.map(_norm) if hasattr(pred, "map") else pred.applymap(_norm)
    if not ordered:
        g = _sort_rows(g)
        p = _sort_rows(p)
    used: set[int] = set()
    mapping = []
    for gc in range(g.shape[1]):
        gold_col = g.iloc[:, gc].tolist()
        found = False
        for pc in range(p.shape[1]):
            if pc in used:
                continue
            for k in SCALES:
                col = _scaled(p.iloc[:, pc].tolist(), k)
                if col is not None and _col_matches(gold_col, col, ordered):
                    used.add(pc)
                    mapping.append((pc, k))
                    found = True
                    break
            if found:
                break
        if not found:
            return False
    if ordered or len(g) <= 1:
        return True
    # unordered: confirm row alignment using the matched columns
    gold_rows = sorted(tuple(_key(v) for v in r) for r in g.itertuples(index=False))
    pred_rows = sorted(tuple(_key(r[pc] if k == 1 or r[pc] is None else r[pc] * k) for pc, k in mapping)
                       for r in p.itertuples(index=False))
    return all(all(_eq(a, b) for a, b in zip(gr, pr)) for gr, pr in zip(gold_rows, pred_rows))


def _key(v):
    return (0, round(v, 2)) if isinstance(v, float) else (1, "" if v is None else str(v))


def _sort_rows(df: pd.DataFrame) -> pd.DataFrame:
    keys = [df[c].map(_key) for c in df.columns]
    order = sorted(range(len(df)), key=lambda i: tuple(k.iloc[i] for k in keys))
    return df.iloc[order].reset_index(drop=True)
