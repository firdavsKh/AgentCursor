"""Pair PB6 (FOB) with PB5 (CIP) as sister CIP-FOB difference rows."""

from __future__ import annotations

import re

import pandas as pd

FOB_LABEL = "FOB"
CIP_LABEL = "CIP"
DELTA_LABEL = "CIP-FOB"
_PERIOD_RE = re.compile(r"^(\d{4})-Q([1-4])$")
_JOIN = ("category_code", "report_period_key", "data_scope_key")


def period_sort(keys) -> list[str]:
    def _key(v):
        m = _PERIOD_RE.match(str(v).strip())
        if not m:
            return (0, 0, str(v))
        return (int(m.group(1)), int(m.group(2)), str(v))

    return sorted(keys, key=_key)


def filter_trade_geo(
    facts: pd.DataFrame,
    table_key: str,
    code_re: re.Pattern[str] | str,
    *,
    hierarchy_level: int,
) -> pd.DataFrame:
    pattern = code_re if isinstance(code_re, re.Pattern) else re.compile(code_re)
    frame = facts[facts["table_key"].astype(str) == table_key].copy()
    frame = frame[frame["category_code"].astype(str).str.match(pattern, na=False)].copy()
    frame["hierarchy_level"] = hierarchy_level
    frame["measure_value_signed"] = pd.to_numeric(frame["measure_value"], errors="coerce")
    return frame


def attach_cip_fob_sisters(fob: pd.DataFrame, cip: pd.DataFrame) -> pd.DataFrame:
    """Return FOB rows plus a sister row per category: CIP (PB5) minus FOB (PB6)."""
    if fob is None or fob.empty:
        return fob
    keep = [
        c
        for c in (
            "hierarchy_level",
            "parent_category_code",
            "category_code",
            "category_name_primary",
            "report_period_key",
            "data_scope_key",
            "measure_value_signed",
        )
        if c in fob.columns
    ]
    base = (
        fob[keep]
        .groupby([c for c in keep if c != "measure_value_signed"], as_index=False)[
            "measure_value_signed"
        ]
        .sum()
    )
    cip_vals = (
        cip.groupby(list(_JOIN), as_index=False)["measure_value_signed"]
        .sum()
        .rename(columns={"measure_value_signed": "cip_value"})
    )
    paired = base.merge(cip_vals, on=list(_JOIN), how="left")
    fob_rows = paired.drop(columns=["cip_value"]).copy()
    fob_rows["price_basis"] = FOB_LABEL

    delta = paired.copy()
    delta["measure_value_signed"] = (
        pd.to_numeric(paired["cip_value"], errors="coerce")
        - pd.to_numeric(paired["measure_value_signed"], errors="coerce")
    )
    delta = delta.drop(columns=["cip_value"])
    delta = delta[delta["measure_value_signed"].notna()].copy()
    delta["price_basis"] = DELTA_LABEL
    return pd.concat([fob_rows, delta], ignore_index=True)


def concat_cip_fob(fob: pd.DataFrame, cip: pd.DataFrame) -> pd.DataFrame:
    """Stack CIP (PB5) and FOB (PB6) rows with a ``price_basis`` column."""
    frames: list[pd.DataFrame] = []
    if fob is not None and not fob.empty:
        a = fob.copy()
        a["price_basis"] = FOB_LABEL
        frames.append(a)
    if cip is not None and not cip.empty:
        b = cip.copy()
        b["price_basis"] = CIP_LABEL
        frames.append(b)
    if not frames:
        return pd.DataFrame()
    out = pd.concat(frames, ignore_index=True)
    if "report_period_key" in out.columns:
        out = out[out["report_period_key"].notna()].copy()
        out["report_period_key"] = out["report_period_key"].astype(str)
    return out


NAMED_TOP = 9  # plus aggregated Other = 10 categories
OTHER_CODE = "Other"
OTHER_NAME = "Other"


def split_top_and_other(
    frame: pd.DataFrame,
    n_named: int = NAMED_TOP,
    *,
    by_abs: bool = False,
    other_level: int = 4,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split into (top n_named + Other aggregate, leftover members).

    Ranking uses FOB rows in the latest period. CIP-FOB sisters stay with
    their parent code. ``n_named`` named categories plus Other is 10 stacks.
    """
    empty = frame.iloc[0:0].copy() if frame is not None else pd.DataFrame()
    if frame is None or frame.empty:
        return empty, empty
    fob = frame[frame["price_basis"].astype(str) == FOB_LABEL]
    if fob.empty:
        fob = frame
    periods = period_sort(fob["report_period_key"].astype(str).unique().tolist())
    if not periods:
        return frame, empty
    latest = periods[-1]
    summed = (
        fob[fob["report_period_key"].astype(str) == latest]
        .groupby("category_code")["measure_value_signed"]
        .sum()
    )
    top = summed.abs().nlargest(n_named).index if by_abs else summed.nlargest(n_named).index
    main = frame[frame["category_code"].isin(top)].copy()
    rest = frame[~frame["category_code"].isin(top)].copy()
    if rest.empty:
        return main, rest
    group_cols = ["report_period_key"]
    if "price_basis" in rest.columns:
        group_cols.append("price_basis")
    other = rest.groupby(group_cols, as_index=False)["measure_value_signed"].sum()
    other["category_code"] = OTHER_CODE
    other["category_name_primary"] = OTHER_NAME
    other["hierarchy_level"] = other_level
    if "parent_category_code" in frame.columns:
        other["parent_category_code"] = ""
    if "data_scope_key" in rest.columns:
        other["data_scope_key"] = rest["data_scope_key"].iloc[0]
    if "price_basis" not in other.columns:
        other["price_basis"] = FOB_LABEL
    return pd.concat([main, other], ignore_index=True), rest


def make_panel(frame, gdp, psc, cs, *, title, width=280, height=420, label_font_size=11):
    """One textured CIP-FOB stacked bar, or None if empty."""
    if frame is None or frame.empty:
        return None
    order = period_sort(frame["report_period_key"].astype(str).unique().tolist())
    if not order:
        return None
    fob_only = frame[frame["price_basis"].astype(str) == FOB_LABEL]
    dom, rng = cs.color_scale_spec(fob_only if not fob_only.empty else frame)
    return psc.build_stacked_bar(
        frame,
        gdp,
        x_col="report_period_key",
        x_title="Period",
        x_order=order,
        title=title,
        width=width,
        height=height,
        label_font_size=label_font_size,
        show_legend=True,
        color_domain=dom,
        color_range=rng,
        texture_col="price_basis",
    )


def hconcat_or_md(parts, mo, alt, *, independent_color: bool, empty_msg: str):
    if not parts:
        return mo.md(empty_msg)
    canvas = (
        alt.hconcat(*parts).resolve_scale(
            color="independent" if independent_color else "shared",
            y="independent",
        )
        if len(parts) > 1
        else parts[0]
    )
    return mo.ui.altair_chart(
        canvas.configure_axisY(grid=False, ticks=False, labels=False, domain=False)
        .configure_legend(
            orient="bottom",
            labelLimit=280 if independent_color else 320,
            titleLimit=200,
            columns=2 if independent_color else 1,
        )
    )


def top_codes_with_sisters(
    frame: pd.DataFrame,
    n: int = NAMED_TOP,
    *,
    by_abs: bool = False,
    other_level: int = 4,
) -> pd.DataFrame:
    """Keep top ``n`` FOB categories plus Other (10 stacks when n=9)."""
    main, _rest = split_top_and_other(
        frame, n_named=n, by_abs=by_abs, other_level=other_level
    )
    return main
