"""Turn a query result into a Plotly chart."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

CHART_TYPES = ("bar", "horizontal_bar", "line", "pie", "scatter")
PALETTE = ["#4F46E5", "#E11D48", "#0EA5E9", "#F59E0B", "#10B981", "#8B5CF6", "#64748B", "#EC4899"]


class ChartError(ValueError):
    pass


def make_chart(df: pd.DataFrame, chart_type: str, x: str, y: str, title: str = "", color: str | None = None
               ) -> go.Figure:
    if df is None or df.empty:
        raise ChartError("No data to chart - run a query first")
    if chart_type not in CHART_TYPES:
        raise ChartError(f"chart_type must be one of {CHART_TYPES}")
    for col in [x, y] + ([color] if color else []):
        if col not in df.columns:
            raise ChartError(f"Column '{col}' is not in the last result. Columns: {list(df.columns)}")
    if not pd.api.types.is_numeric_dtype(df[y]):
        raise ChartError(f"y column '{y}' must be numeric")
    kw = dict(title=title, color_discrete_sequence=PALETTE)
    if chart_type == "bar":
        fig = px.bar(df, x=x, y=y, color=color, **kw)
    elif chart_type == "horizontal_bar":
        fig = px.bar(df.iloc[::-1], x=y, y=x, color=color, orientation="h", **kw)
    elif chart_type == "line":
        fig = px.line(df, x=x, y=y, color=color, markers=True, **kw)
    elif chart_type == "pie":
        fig = px.pie(df, names=x, values=y, hole=0.45, **kw)
    else:
        fig = px.scatter(df, x=x, y=y, color=color, **kw)
    fig.update_layout(template="plotly_white", margin=dict(l=10, r=10, t=50, b=10), height=380,
                      font=dict(size=13), title_font=dict(size=16))
    return fig


def auto_chart(df: pd.DataFrame | None, title: str = "") -> go.Figure | None:
    """A sensible default chart when the agent did not ask for one: 1 label column + 1 number column."""
    if df is None or len(df) < 2 or len(df) > 60:
        return None
    nums = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    labels = [c for c in df.columns if c not in nums]
    if not nums or not labels:
        return None
    x, y = labels[0], nums[-1]
    looks_like_time = any(k in x.lower() for k in ("month", "year", "date", "week", "day"))
    return make_chart(df, "line" if looks_like_time else "bar", x, y, title)
