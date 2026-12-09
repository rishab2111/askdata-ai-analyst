"""Turn a query result into a clean, readable Plotly chart."""

from __future__ import annotations

import re

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

CHART_TYPES = ("bar", "horizontal_bar", "line", "pie", "scatter")
# Categorical hues in a FIXED order (never cycled); a single series always uses the first one.
PALETTE = ["#4F46E5", "#0EA5E9", "#F59E0B", "#E11D48", "#10B981", "#8B5CF6", "#64748B", "#EC4899"]
INK, MUTED, GRID = "#0F172A", "#64748B", "#EEF0F6"
FONT = "Segoe UI, Inter, system-ui, -apple-system, sans-serif"
_MONEY = re.compile(r"revenue|spend|spent|amount|profit|sales|price|value|inr|cost|total", re.I)
_PCT = re.compile(r"pct|percent|percentage|share|rate", re.I)


class ChartError(ValueError):
    pass


_AGG = {"avg": "Average", "sum": "Total", "count": "Number of", "max": "Highest", "min": "Lowest",
        "round": "", "total": "Total"}


def nice_label(col: str) -> str:
    """'total_revenue' -> 'Total revenue', 'AVG(T1.monthly_salary)' -> 'Average monthly salary'."""
    s = re.sub(r"\b\w+\.(?=\w)", "", str(col))  # drop table aliases: T1.salary -> salary
    s = re.sub(r"\b(avg|sum|count|max|min|round|total)\s*\(", lambda m: _AGG[m.group(1).lower()] + " ", s, flags=re.I)
    s = re.sub(r"\bdistinct\b|[()*]|,\s*\d+\s*", " ", s, flags=re.I)
    s = re.sub(r"[_\s]+", " ", s).strip()
    s = re.sub(r"\bpercentage\b|\bpercent\b|\bpct\b", "%", s, flags=re.I)
    s = re.sub(r"\bavg\b", "average", s, flags=re.I)
    if s.lower() == "number of":
        s = "Number of rows"
    return s[:1].upper() + s[1:]


def _money_scale(col: str, s: pd.Series) -> tuple[float, str]:
    """Show big rupee amounts in lakh / crore, the way an Indian business reader expects."""
    if not _MONEY.search(col):
        return 1.0, ""
    m = s.abs().max()
    if m >= 1e7:
        return 1e7, "₹ crore"
    if m >= 1e5:
        return 1e5, "₹ lakh"
    if m >= 1000:
        return 1.0, "₹"
    return 1.0, ""


def make_chart(df: pd.DataFrame, chart_type: str, x: str, y: str, title: str = "", color: str | None = None,
               inr: bool = True) -> go.Figure:
    if df is None or df.empty:
        raise ChartError("No data to chart - run a query first")
    if chart_type not in CHART_TYPES:
        raise ChartError(f"chart_type must be one of {CHART_TYPES}")
    for col in [x, y] + ([color] if color else []):
        if col not in df.columns:
            raise ChartError(f"Column '{col}' is not in the last result. Columns: {list(df.columns)}")
    if not pd.api.types.is_numeric_dtype(df[y]):
        raise ChartError(f"y column '{y}' must be numeric")

    data = df.copy()
    scale, unit = _money_scale(y, data[y]) if inr else (1.0, "")
    data[y] = data[y] / scale
    y_title = nice_label(y) + (f" ({unit})" if unit else "")
    labels = {x: nice_label(x), y: y_title}
    if color:
        labels[color] = nice_label(color)
    kw = dict(color_discrete_sequence=PALETTE, labels=labels)

    if chart_type == "bar":
        fig = px.bar(data, x=x, y=y, color=color, **kw)
    elif chart_type == "horizontal_bar":
        fig = px.bar(data.iloc[::-1], x=y, y=x, color=color, orientation="h", **kw)
    elif chart_type == "line":
        fig = px.line(data, x=x, y=y, color=color, markers=True, **kw)
    elif chart_type == "pie":
        fig = px.pie(data, names=x, values=y, hole=0.55, **kw)
    else:
        fig = px.scatter(data, x=x, y=y, color=color, **kw)
    fig = style(fig, title, chart_type, y_title, pct=bool(_PCT.search(y)))
    if chart_type == "horizontal_bar":
        fig.update_layout(height=max(280, 34 * len(data) + 90))
    return fig


def style(fig: go.Figure, title: str, chart_type: str, value_label: str = "", pct: bool = False) -> go.Figure:
    """One consistent look: thin rounded marks, recessive grid, readable hover, no clutter."""
    num_fmt = ",.1f" if pct else ",.2f"
    if chart_type in ("bar", "horizontal_bar"):
        horiz = chart_type == "horizontal_bar"
        v = "%{x" if horiz else "%{y"
        k = "%{y}" if horiz else "%{x}"
        fig.update_traces(marker_cornerradius=4, marker_line_width=0,
                          hovertemplate=f"<b>{k}</b><br>{value_label}: {v}:{num_fmt}}}<extra></extra>")
        fig.update_layout(bargap=0.35, bargroupgap=0.08)
    elif chart_type == "line":
        fig.update_traces(line_width=2.5, marker_size=8, marker_line_width=2, marker_line_color="white",
                          hovertemplate=f"<b>%{{x}}</b><br>{value_label}: %{{y:{num_fmt}}}<extra></extra>")
        fig.update_layout(hovermode="x unified")
    elif chart_type == "pie":
        fig.update_traces(marker_line_color="white", marker_line_width=2, textinfo="percent",
                          hovertemplate="<b>%{label}</b><br>%{value:,.2f} · %{percent}<extra></extra>")
    else:
        fig.update_traces(marker_size=9, marker_line_width=1.5, marker_line_color="white")

    fig.update_layout(
        title=dict(text=f"<b>{title}</b>" if title else "", x=0, xanchor="left", font=dict(size=15, color=INK)),
        template="plotly_white", height=360, font=dict(family=FONT, size=12.5, color=MUTED),
        margin=dict(l=8, r=8, t=48 if title else 16, b=8), paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)", showlegend=fig.layout.showlegend if len(fig.data) > 1 else False,
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, title_text=""),
        hoverlabel=dict(bgcolor="white", bordercolor="#E2E8F0", font=dict(family=FONT, size=13, color=INK)),
    )
    if chart_type != "pie":
        fig.update_xaxes(showgrid=False, linecolor="#CBD5E1", ticks="", title_font=dict(size=12.5, color=MUTED))
        fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor="rgba(0,0,0,0)", ticks="",
                         title_font=dict(size=12.5, color=MUTED), tickformat="~s" if not pct else ",.0f")
        if chart_type == "horizontal_bar":
            fig.update_xaxes(showgrid=True, gridcolor=GRID, linecolor="rgba(0,0,0,0)")
            fig.update_yaxes(showgrid=False, linecolor="#CBD5E1", tickformat="")
    return fig


def auto_chart(df: pd.DataFrame | None, title: str = "", inr: bool = True) -> go.Figure | None:
    """A sensible default chart when the agent did not ask for one: 1 label column + 1 number column."""
    if df is None or len(df) < 2 or len(df) > 60:
        return None
    nums = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    labels = [c for c in df.columns if c not in nums]
    if not nums or not labels:
        return None
    x, y = labels[0], nums[-1]
    looks_like_time = any(k in x.lower() for k in ("month", "year", "date", "week", "day"))
    if looks_like_time:
        return make_chart(df, "line", x, y, title, inr=inr)
    # long category names read better as horizontal bars
    long_names = df[x].astype(str).str.len().max() > 12 or len(df) > 8
    return make_chart(df, "horizontal_bar" if long_names else "bar", x, y, title, inr=inr)
