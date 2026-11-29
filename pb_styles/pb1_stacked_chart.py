"""PB1 stacked bar charts with in-bar value + % of GDP labels."""

from __future__ import annotations

import re

import altair as alt
import pandas as pd

from pb_gdp import attach_pct_gdp
from pb_styles.color_schema import PALETTE, color_scale_spec


def pivot_to_long(pb1_depth_pivot: pd.DataFrame) -> pd.DataFrame:
    """Stack a PB1 level-1 pivot into long rows with period_bucket."""
    chart_df = pb1_depth_pivot.copy()
    if isinstance(chart_df.columns, pd.MultiIndex):
        lvl0 = [str(x) for x in chart_df.columns.get_level_values(0)]
        if "measure_value_signed" in lvl0:
            chart_df.columns = chart_df.columns.droplevel(0)
    chart_df = (
        chart_df.stack(level=list(range(chart_df.columns.nlevels)), future_stack=True)
        .rename("measure_value_signed")
        .reset_index()
    )
    chart_df["category_name_primary"] = (
        chart_df["category_name_primary"].astype(str).str.strip()
    )
    if "period_bucket" in chart_df.columns:
        chart_df["period_bucket"] = chart_df["period_bucket"].astype(str)
    return chart_df


# Roman BoP tops; stack uses reverse of this order within sign groups.
BOP_CODE_ORDER = ("I.", "II.", "III.", "IV.", "V.", "VI.")
_ROMAN_REVERSE_RANK = {c: i for i, c in enumerate(reversed(BOP_CODE_ORDER))}


def _reverse_code_rank(code: object) -> float:
    """Lower rank stacks first. Reverse category_code: VI.→I. and 7.→1."""
    key = str(code or "").strip()
    if key in _ROMAN_REVERSE_RANK:
        return float(_ROMAN_REVERSE_RANK[key])
    num = re.match(r"^(\d+)", key)
    if num:
        return 100.0 - int(num.group(1))
    return 500.0 + float(len(key))

# PB ``measure_value_signed`` is thousands of USD → chart in USD millions.
VALUE_SCALE = 1_000


def _prepare_stack_frame(
    chart_df: pd.DataFrame,
    gdp_fact: pd.DataFrame,
    *,
    x_col: str,
    x_order: list[str],
) -> pd.DataFrame:
    """Build diverging stack extents (positives up, negatives down from 0).

    Within each x group: all positives (reverse category_code), then all
    negatives (reverse category_code). Reverse Roman/numeric order is
    VI.→I. and 7.→1.
    """
    frame = chart_df.copy()
    frame = attach_pct_gdp(frame, gdp_fact)
    vals = pd.to_numeric(frame["measure_value_signed"], errors="coerce").fillna(0.0)
    frame["_sign_rank"] = (vals < 0).astype(int)
    if "category_code" in frame.columns:
        frame["_code_rank"] = frame["category_code"].map(_reverse_code_rank)
        frame = frame.sort_values(
            [x_col, "_sign_rank", "_code_rank", "category_name_primary"]
        ).reset_index(drop=True)
    else:
        frame["_code_rank"] = 0
        frame = frame.sort_values(
            [x_col, "_sign_rank", "category_name_primary"]
        ).reset_index(drop=True)

    y_start: list[float] = []
    y_end: list[float] = []
    value_mn: list[float] = []
    for _, grp in frame.groupby(x_col, sort=False):
        pos_cursor = 0.0
        neg_cursor = 0.0
        for v in grp["measure_value_signed"].tolist():
            val = 0.0 if pd.isna(v) else float(v) / VALUE_SCALE
            value_mn.append(val)
            if val >= 0:
                y_start.append(pos_cursor)
                pos_cursor += val
                y_end.append(pos_cursor)
            else:
                y_end.append(neg_cursor)
                neg_cursor += val
                y_start.append(neg_cursor)
    frame["value_mn"] = value_mn
    frame["y_start"] = y_start
    frame["y_end"] = y_end
    frame["y_mid"] = (frame["y_start"] + frame["y_end"]) / 2.0

    def _fmt_val(v):
        if pd.isna(v):
            return ""
        return f"{float(v):,.1f}".replace(",", " ")

    def _fmt_pct(p):
        if pd.isna(p):
            return ""
        return f"({float(p):.1f}%)"

    labels = []
    for v, p in zip(frame["value_mn"], frame["indicator_%-gdp"]):
        if pd.isna(v) or float(v) == 0:
            labels.append("")
        elif pd.notna(p):
            labels.append(f"{_fmt_val(v)} {_fmt_pct(p)}")
        else:
            labels.append(_fmt_val(v))
    frame["bar_label"] = labels
    frame["_x_order"] = pd.Categorical(frame[x_col], categories=x_order, ordered=True)
    return frame


def build_stacked_bar(
    chart_df: pd.DataFrame,
    gdp_fact: pd.DataFrame,
    *,
    x_col: str = "period_bucket",
    x_title: str = "Period bucket",
    x_order: list[str] | None = None,
    title: str = "PB1 level-1",
    width: int = 420,
    height: int = 360,
    label_font_size: int = 15,
    show_legend: bool = True,
    color_domain: list[str] | None = None,
    color_range: list[str] | None = None,
) -> alt.Chart:
    """Stacked categories on ``x_col``; labels show ``x.x (x.x%)`` in USD mn."""
    if chart_df is None or chart_df.empty:
        return (
            alt.Chart(pd.DataFrame({"x": [], "y": []}))
            .mark_bar()
            .encode(x="x:N", y="y:Q")
            .properties(width=width, height=height, title=title)
        )

    order = x_order or sorted(chart_df[x_col].astype(str).unique().tolist())
    frame = _prepare_stack_frame(chart_df, gdp_fact, x_col=x_col, x_order=order)
    y_axis = alt.Axis(title=None, labels=False, ticks=False, domain=False, grid=False)

    # Stable colors keyed by category_code (shared domain keeps two charts aligned).
    if color_domain and color_range:
        color_scale = alt.Scale(domain=color_domain, range=color_range)
    elif "category_code" in frame.columns:
        _dom, _rng = color_scale_spec(frame)
        color_scale = alt.Scale(domain=_dom, range=_rng)
    else:
        _names = sorted(frame["category_name_primary"].astype(str).unique().tolist())
        color_scale = alt.Scale(domain=_names, range=PALETTE[: max(len(_names), 1)])

    bars = (
        alt.Chart(frame)
        .mark_bar(stroke="#ffffff", strokeWidth=1)
        .encode(
            x=alt.X(
                f"{x_col}:N",
                title=x_title,
                sort=order,
                axis=alt.Axis(labelAngle=0, grid=False),
            ),
            y=alt.Y("y_start:Q", title=None, axis=y_axis),
            y2="y_end:Q",
            color=alt.Color(
                "category_name_primary:N",
                title="Category",
                scale=color_scale,
                legend=alt.Legend(
                    orient="right",
                    title="Category",
                    labelLimit=320,
                    symbolType="square",
                    symbolSize=120,
                )
                if show_legend
                else None,
            ),
            order=alt.Order("_code_rank:Q"),
            tooltip=[
                alt.Tooltip("category_code:N", title="Code"),
                alt.Tooltip("category_name_primary:N", title="Category"),
                alt.Tooltip(f"{x_col}:N", title=x_title),
                alt.Tooltip("report_period_key:N", title="Report period"),
                alt.Tooltip("value_mn:Q", title="USD mn", format=".1f"),
                alt.Tooltip("indicator_%-gdp:Q", title="%-gdp", format=".2f"),
            ],
        )
    )
    labels = (
        alt.Chart(frame)
        .mark_text(
            baseline="middle",
            align="center",
            fontSize=label_font_size,
            fontWeight="bold",
            color="#111111",
        )
        .encode(
            x=alt.X(f"{x_col}:N", sort=order),
            y=alt.Y("y_mid:Q", axis=y_axis),
            text="bar_label:N",
            order=alt.Order("_code_rank:Q"),
            tooltip=[
                alt.Tooltip("category_name_primary:N", title="Category"),
                alt.Tooltip("value_mn:Q", title="USD mn", format=".1f"),
                alt.Tooltip("indicator_%-gdp:Q", title="%-gdp", format=".2f"),
            ],
        )
    )
    return (bars + labels).properties(width=width, height=height, title=title)

