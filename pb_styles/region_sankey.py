"""Plotly Sankey for PB5 region trade; link labels are Δ % vs the prior period."""

from __future__ import annotations

import re

import pandas as pd

from pb_styles.color_schema import hex_for_code
from pb_styles.pb1_stacked_chart import VALUE_SCALE

_PERIOD_RE = re.compile(r"^(20\d{2}-Q[1-4])$", re.IGNORECASE)


def _period_sort_key(value: object) -> tuple:
    match = _PERIOD_RE.match(str(value).strip())
    if not match:
        return (0, 0, str(value))
    year, quarter = match.group(1).split("-Q")
    return (int(year), int(quarter), str(value))


def _fmt_pct(value: object) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return ""
    sign = "+" if number > 0 else ""
    return f"{sign}{number:,.1f}%".replace(",", " ")


def _fmt_usd_mn(value: object) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    try:
        number = float(value) / VALUE_SCALE
    except (TypeError, ValueError):
        return ""
    return f"{number:,.1f} USD mn".replace(",", " ")


def _rgba(hex_color: str, alpha: float) -> str:
    if hex_color.startswith("#") and len(hex_color) == 7:
        return (
            f"rgba({int(hex_color[1:3], 16)},"
            f"{int(hex_color[3:5], 16)},"
            f"{int(hex_color[5:7], 16)},{alpha})"
        )
    return f"rgba(120,120,120,{alpha})"


def region_sankey_figure(
    frame: pd.DataFrame,
    *,
    title: str,
    source_label: str,
    value_col: str = "measure_value_signed",
    period_col: str = "report_period_key",
    code_col: str = "category_code",
    name_col: str = "category_name_primary",
):
    """Period columns for every vintage; one edge per region between neighbours.

    Edge width = max(stock) − min(stock) for that pair.
    Each region sits on the same row in every column, so every edge has the
    same length. Labels show signed Δ and Δ %.
    """
    import plotly.graph_objects as go

    empty = go.Figure().update_layout(title=title, width=640, height=520)
    if frame is None or frame.empty:
        return empty
    if period_col not in frame.columns or value_col not in frame.columns:
        return empty

    data = frame.copy()
    data[period_col] = data[period_col].astype(str)
    data[value_col] = pd.to_numeric(data[value_col], errors="coerce").fillna(0.0)
    if code_col not in data.columns:
        data[code_col] = data[name_col] if name_col in data.columns else data.index.astype(str)
    if name_col not in data.columns:
        data[name_col] = data[code_col].astype(str)

    periods = sorted(data[period_col].unique().tolist(), key=_period_sort_key)
    if len(periods) < 2:
        return empty

    grouped = (
        data.groupby([code_col, name_col, period_col], as_index=False)[value_col]
        .sum()
        .sort_values(code_col)
    )
    codes = grouped[code_col].astype(str).drop_duplicates().tolist()
    names = {
        str(code): str(name).strip()
        for code, name in zip(grouped[code_col].astype(str), grouped[name_col])
    }

    def _period_value(code: str, period: str) -> float:
        hit = grouped[
            (grouped[code_col].astype(str) == code) & (grouped[period_col] == period)
        ][value_col]
        if hit.empty:
            return 0.0
        return abs(float(hit.iloc[0]))

    def _node_label(code: str, period: str, raw: float) -> str:
        region = names.get(code, code)
        return f"{region}<br>{period}<br>{_fmt_usd_mn(raw)}"

    def _node_id(period_idx: int, region_idx: int) -> int:
        return period_idx * len(codes) + region_idx

    node_labels: list[str] = []
    node_colors: list[str] = []
    node_x: list[float] = []
    node_y: list[float] = []
    sources: list[int] = []
    targets: list[int] = []
    values: list[float] = []
    link_labels: list[str] = []
    link_colors: list[str] = []

    n_p = len(periods)
    n_r = len(codes)
    x_span = 0.96 if n_p > 1 else 0.5

    stocks = [
        [_period_value(code, period) for code in codes] for period in periods
    ]

    # Same row for a region in every period → horizontal edges of equal length.
    row_y = [(r_idx + 0.5) / n_r for r_idx in range(n_r)] if n_r else []
    for p_idx, period in enumerate(periods):
        x = 0.02 + (p_idx / (n_p - 1)) * x_span if n_p > 1 else 0.5
        for r_idx, code in enumerate(codes):
            raw = stocks[p_idx][r_idx]
            node_labels.append(_node_label(code, period, raw))
            node_colors.append(hex_for_code(code))
            node_x.append(x)
            node_y.append(row_y[r_idx])

    for p_idx in range(n_p - 1):
        for r_idx, code in enumerate(codes):
            left = stocks[p_idx][r_idx]
            right = stocks[p_idx + 1][r_idx]
            span = max(left, right) - min(left, right)
            if span <= 0:
                continue
            delta_raw = right - left
            rate_txt = _fmt_pct(delta_raw / left * 100.0) if left else ""
            sign = "+" if delta_raw > 0 else ("−" if delta_raw < 0 else "")
            sources.append(_node_id(p_idx, r_idx))
            targets.append(_node_id(p_idx + 1, r_idx))
            values.append(span / VALUE_SCALE)
            link_labels.append(
                f"Δ {sign}{_fmt_usd_mn(abs(delta_raw))}"
                + (f"  ({rate_txt})" if rate_txt else "")
            )
            link_colors.append(_rgba(hex_for_code(code), 0.55))

    if not values:
        return empty

    width = min(1100, max(640, 260 * n_p))
    height = min(800, max(520, 80 + 70 * n_r))

    fig = go.Figure(
        data=[
            go.Sankey(
                arrangement="fixed",
                valueformat=".1f",
                valuesuffix=" USD mn",
                node=dict(
                    pad=12,
                    thickness=16,
                    line=dict(color="#ffffff", width=1),
                    label=node_labels,
                    color=node_colors,
                    x=node_x,
                    y=node_y,
                    hovertemplate="%{label}<extra></extra>",
                ),
                link=dict(
                    source=sources,
                    target=targets,
                    value=values,
                    label=link_labels,
                    color=link_colors,
                    hovertemplate="%{label}<extra></extra>",
                ),
                textfont=dict(size=12),
            )
        ]
    )
    fig.update_layout(
        title=dict(text=title, font=dict(size=14)),
        autosize=False,
        width=width,
        height=height,
        margin=dict(l=8, r=8, t=56, b=8),
        font=dict(size=12),
        dragmode=False,
    )
    return fig


_CANVAS_H = 560


def figure_as_html(fig) -> str:
    """Fixed-size Plotly HTML (no responsive layout — that grows the iframe)."""
    html = fig.to_html(
        full_html=True,
        include_plotlyjs="cdn",
        config={"displayModeBar": False, "responsive": False},
    )
    return html.replace(
        "<head>",
        "<head><style>html,body{margin:0;overflow:hidden!important;height:100%;}</style>",
        1,
    )


def figure_as_iframe(fig, *, height: int | None = None):
    """Embed the figure in a fixed-height iframe (no ``__resizeIframe``)."""
    import marimo as mo
    from marimo._output.builder import h as html_tags
    from marimo._output.formatters.utils import src_or_src_doc

    layout_h = getattr(getattr(fig, "layout", None), "height", None)
    px = int(height or layout_h or _CANVAS_H)
    return mo.Html(
        html_tags.iframe(
            **src_or_src_doc(figure_as_html(fig)),
            width="100%",
            height=f"{px}px",
            scrolling="no",
            style=f"border:0;max-height:{px}px;overflow:hidden",
        )
    )
