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
    group_col: str | None = None,
    stack_by_size: bool = False,
) -> pd.DataFrame:
    """Build diverging stack extents (positives up, negatives down from 0).

    Within each x group: all positives, then all negatives. Default order is
    reverse category_code (VI.→I. and 7.→1.). With ``stack_by_size``, small
    |value| sits near zero and large |value| sits at the outer end (large
    positive bars on top, large negative bars at the bottom).
    """
    frame = chart_df.copy()
    frame = attach_pct_gdp(frame, gdp_fact)
    vals = pd.to_numeric(frame["measure_value_signed"], errors="coerce").fillna(0.0)
    frame["_sign_rank"] = (vals < 0).astype(int)
    if group_col and group_col in frame.columns:
        _basis_rank = {"FOB": 0, "CIP": 1}
        frame["_group_rank"] = (
            frame[group_col].astype(str).map(_basis_rank).fillna(2)
        )
    else:
        frame["_group_rank"] = 0
    if stack_by_size:
        frame["_code_rank"] = vals.abs()
        sort_cols = [x_col, "_group_rank", "_sign_rank", "_code_rank"]
        if "category_name_primary" in frame.columns:
            sort_cols.append("category_name_primary")
        frame = frame.sort_values(sort_cols).reset_index(drop=True)
    elif "category_code" in frame.columns:
        frame["_code_rank"] = frame["category_code"].map(_reverse_code_rank)
        frame = frame.sort_values(
            [
                x_col,
                "_group_rank",
                "_sign_rank",
                "_code_rank",
                "category_name_primary",
            ]
        ).reset_index(drop=True)
    else:
        frame["_code_rank"] = 0
        frame = frame.sort_values(
            [x_col, "_group_rank", "_sign_rank", "category_name_primary"]
        ).reset_index(drop=True)

    y_start: list[float] = []
    y_end: list[float] = []
    value_mn: list[float] = []
    group_keys = [x_col]
    if group_col and group_col in frame.columns:
        group_keys.append(group_col)
    for _, grp in frame.groupby(group_keys, sort=False):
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


def _hatch_stripe_frame(
    frame: pd.DataFrame,
    *,
    x_col: str,
    sister_value: str = "CIP-FOB",
) -> pd.DataFrame:
    """Thin white bands across sister bars (same color, striped texture)."""
    if frame.empty or "price_basis" not in frame.columns:
        return pd.DataFrame()
    sisters = frame[frame["price_basis"].astype(str) == sister_value]
    if sisters.empty:
        return pd.DataFrame()
    rows: list[dict] = []
    for rec in sisters.to_dict("records"):
        y0 = float(rec["y_start"])
        y1 = float(rec["y_end"])
        lo, hi = (y0, y1) if y0 <= y1 else (y1, y0)
        span = hi - lo
        if span <= 0:
            continue
        step = min(max(span / 8.0, 0.06), 22.0)
        band = step * 0.38
        t = lo + step * 0.2
        while t < hi:
            rows.append(
                {
                    x_col: rec[x_col],
                    "y_start": t,
                    "y_end": min(t + band, hi),
                    "category_name_primary": rec.get("category_name_primary"),
                }
            )
            t += step
    return pd.DataFrame(rows)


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
    texture_col: str | None = None,
    group_col: str | None = None,
    stack_by_size: bool = False,
) -> alt.Chart:
    """Stacked categories on ``x_col``; labels show ``x.x (x.x%)`` in USD mn."""
    if chart_df is None or chart_df.empty:
        return (
            alt.Chart(pd.DataFrame({"x": [], "y": []}))
            .mark_bar()
            .encode(x="x:N", y="y:Q")
            .properties(width=width, height=height, title=title)
        )

    chart_df = chart_df.loc[:, ~chart_df.columns.duplicated()].copy()
    order = x_order or sorted(chart_df[x_col].astype(str).unique().tolist())
    use_group = bool(group_col and group_col in chart_df.columns)
    plot_x = x_col
    plot_order = order
    source = chart_df
    if use_group:
        source = chart_df.copy()
        period = source[x_col].astype(str).str.replace(r"^nan$", "", regex=True)
        basis = source[group_col].astype(str)
        source["x_slot"] = period + " " + basis
        plot_x = "x_slot"
        plot_order = []
        for p in order:
            if not p or p in {"nan", "None", "NaT"}:
                continue
            for g in ("FOB", "CIP"):
                slot = f"{p} {g}"
                if (source["x_slot"] == slot).any():
                    plot_order.append(slot)
        if not plot_order:
            plot_order = [
                s
                for s in sorted(source["x_slot"].astype(str).unique().tolist())
                if s and not s.startswith(" ")
            ]
    frame = _prepare_stack_frame(
        source,
        gdp_fact,
        x_col=plot_x,
        x_order=plot_order,
        group_col=None,
        stack_by_size=stack_by_size,
    )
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

    tooltip = [
        alt.Tooltip("category_code:N", title="Code"),
        alt.Tooltip("category_name_primary:N", title="Category"),
        alt.Tooltip(f"{x_col}:N", title=x_title),
        alt.Tooltip("report_period_key:N", title="Report period"),
        alt.Tooltip("value_mn:Q", title="USD mn", format=".1f"),
        alt.Tooltip("indicator_%-gdp:Q", title="%-gdp", format=".2f"),
    ]
    if use_group:
        tooltip.insert(2, alt.Tooltip(f"{group_col}:N", title="Price basis"))
    elif texture_col and texture_col in frame.columns:
        tooltip.insert(2, alt.Tooltip(f"{texture_col}:N", title="Price basis"))

    x_axis = alt.Axis(
        labelAngle=0 if not use_group else -30,
        grid=False,
        labelLimit=160,
        labelFontSize=10 if use_group else 11,
    )
    bar_encode = dict(
        x=alt.X(
            f"{plot_x}:N",
            title=x_title,
            sort=plot_order,
            axis=x_axis,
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
        tooltip=tooltip,
    )
    if (not use_group) and texture_col and texture_col in frame.columns:
        bar_encode["opacity"] = alt.Opacity(
            f"{texture_col}:N",
            title="Price basis",
            scale=alt.Scale(domain=["FOB", "CIP-FOB"], range=[1.0, 0.92]),
            legend=alt.Legend(orient="bottom", title="Price basis")
            if show_legend
            else None,
        )
        bar_encode["strokeDash"] = alt.StrokeDash(
            f"{texture_col}:N",
            scale=alt.Scale(domain=["FOB", "CIP-FOB"], range=[[1, 0], [6, 4]]),
            legend=None,
        )

    plot_cols: list[str] = []
    for c in (
        plot_x,
        "y_start",
        "y_end",
        "y_mid",
        "bar_label",
        "category_name_primary",
        "category_code",
        "report_period_key",
        "price_basis",
        "value_mn",
        "indicator_%-gdp",
        "_code_rank",
    ):
        if c in frame.columns and c not in plot_cols:
            plot_cols.append(c)
    plot_df = frame.loc[:, plot_cols].copy()
    plot_df[plot_x] = plot_df[plot_x].astype(str)
    bars = (
        alt.Chart(plot_df)
        .mark_bar(stroke="#ffffff", strokeWidth=1)
        .encode(**bar_encode)
    )
    hatch = None
    if (not use_group) and texture_col and texture_col in frame.columns:
        stripes = _hatch_stripe_frame(frame, x_col=x_col)
        if not stripes.empty:
            hatch = (
                alt.Chart(stripes)
                .mark_bar(fill="#ffffff", strokeWidth=0, opacity=0.4)
                .encode(
                    x=alt.X(f"{x_col}:N", sort=order, axis=None),
                    y=alt.Y("y_start:Q", axis=y_axis),
                    y2="y_end:Q",
                )
            )
    labels = (
        alt.Chart(plot_df)
        .mark_text(
            baseline="middle",
            align="center",
            fontSize=label_font_size,
            fontWeight="bold",
            color="#111111",
        )
        .encode(
            **{
                "x": alt.X(f"{plot_x}:N", sort=plot_order),
                "y": alt.Y("y_mid:Q", axis=y_axis),
                "text": "bar_label:N",
                "order": alt.Order("_code_rank:Q"),
            },
            tooltip=[
                alt.Tooltip("category_name_primary:N", title="Category"),
                alt.Tooltip("value_mn:Q", title="USD mn", format=".1f"),
                alt.Tooltip("indicator_%-gdp:Q", title="%-gdp", format=".2f"),
            ],
        )
    )
    layered = bars + hatch + labels if hatch is not None else bars + labels
    return layered.properties(width=width, height=height, title=title)

