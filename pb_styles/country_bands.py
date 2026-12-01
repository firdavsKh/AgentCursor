"""Rank partner countries into size bands for PB5 / PB6 charts."""

from __future__ import annotations

import re

import pandas as pd

from pb_styles.cip_fob import period_sort
from pb_styles.color_schema import hex_map_by_rank

COUNTRY_CODE_RE = re.compile(r"^\d+\.\d+\.\d+\.\d+\.$")

BANDS: list[tuple[str, str, int, int | None]] = [
    ("top10", "Top 10", 1, 10),
    ("r11_25", "11-25", 11, 25),
    ("r26_50", "26-50", 26, 50),
    ("r51p", ">51", 51, None),
]


def band_for_rank(rank: int) -> tuple[str, str]:
    for key, label, lo, hi in BANDS:
        if rank < lo:
            continue
        if hi is None or rank <= hi:
            return key, label
    return BANDS[-1][0], BANDS[-1][1]


def geo_frame(facts: pd.DataFrame, table_key: str) -> pd.DataFrame:
    frame = facts[facts["table_key"].astype(str) == table_key].copy()
    frame = frame[frame["category_code"].astype(str).str.match(COUNTRY_CODE_RE, na=False)].copy()
    frame["hierarchy_level"] = 4
    frame["measure_value_signed"] = pd.to_numeric(frame["measure_value"], errors="coerce")
    return frame


def _turnover(frame: pd.DataFrame, latest: str) -> pd.DataFrame:
    trade = frame[frame["data_scope_key"].astype(str).isin(("export", "import"))].copy()
    trade = trade[trade["report_period_key"].astype(str) == latest]
    if trade.empty:
        return pd.DataFrame(
            columns=["category_code", "category_name_primary", "size"]
        )
    names = (
        trade.groupby("category_code", as_index=False)["category_name_primary"]
        .agg(lambda s: s.astype(str).iloc[-1])
    )
    size = (
        trade.groupby("category_code", as_index=False)["measure_value_signed"]
        .agg(lambda s: float(s.abs().sum()))
        .rename(columns={"measure_value_signed": "size"})
    )
    return names.merge(size, on="category_code", how="left")


def rank_countries(pb5: pd.DataFrame, pb6: pd.DataFrame) -> pd.DataFrame:
    """Rank by latest-period |export|+|import|, taking max(PB5, PB6)."""
    periods = period_sort(
        pd.concat(
            [
                pb5["report_period_key"] if not pb5.empty else pd.Series(dtype=str),
                pb6["report_period_key"] if not pb6.empty else pd.Series(dtype=str),
            ],
            ignore_index=True,
        )
        .astype(str)
        .unique()
        .tolist()
    )
    if not periods:
        return pd.DataFrame(
            columns=[
                "category_code",
                "category_name_primary",
                "size",
                "rank",
                "band",
                "band_label",
            ]
        )
    latest = periods[-1]
    t5 = _turnover(pb5, latest).rename(columns={"size": "size_pb5", "category_name_primary": "name_pb5"})
    t6 = _turnover(pb6, latest).rename(columns={"size": "size_pb6", "category_name_primary": "name_pb6"})
    merged = t5.merge(t6, on="category_code", how="outer")
    if merged.empty:
        # Fall back: any period if latest has no trade rows.
        latest = periods[0]
        t5 = _turnover(pb5, latest).rename(columns={"size": "size_pb5", "category_name_primary": "name_pb5"})
        t6 = _turnover(pb6, latest).rename(columns={"size": "size_pb6", "category_name_primary": "name_pb6"})
        merged = t5.merge(t6, on="category_code", how="outer")
    merged["size_pb5"] = pd.to_numeric(merged.get("size_pb5"), errors="coerce").fillna(0)
    merged["size_pb6"] = pd.to_numeric(merged.get("size_pb6"), errors="coerce").fillna(0)
    merged["size"] = merged[["size_pb5", "size_pb6"]].max(axis=1)
    merged["category_name_primary"] = merged["name_pb6"].fillna(merged["name_pb5"]).astype(str)
    ranked = (
        merged.sort_values(["size", "category_code"], ascending=[False, True])
        .reset_index(drop=True)
    )
    ranked["rank"] = ranked.index + 1
    bands = ranked["rank"].map(band_for_rank)
    ranked["band"] = [b[0] for b in bands]
    ranked["band_label"] = [b[1] for b in bands]
    return ranked[
        [
            "category_code",
            "category_name_primary",
            "size",
            "rank",
            "band",
            "band_label",
        ]
    ]


def color_map(rank_df: pd.DataFrame) -> dict[str, str]:
    return hex_map_by_rank(rank_df["category_code"].astype(str).tolist())


def scale_for_band(
    rank_df: pd.DataFrame, band_key: str, hex_by_code: dict[str, str]
) -> tuple[list[str], list[str], pd.DataFrame]:
    sub = rank_df[rank_df["band"].astype(str) == band_key].copy()
    codes = sub["category_code"].astype(str).tolist()
    names = sub["category_name_primary"].astype(str).tolist()
    domain = names
    ranges = [hex_by_code.get(c, "#79706E") for c in codes]
    return domain, ranges, sub


def scale_for_frame(
    frame: pd.DataFrame,
    hex_by_code: dict[str, str],
    *,
    fallback_codes: list[str] | None = None,
    fallback_names: list[str] | None = None,
) -> tuple[list[str], list[str]]:
    """Legend/stack color domain: |value| descending in the latest period."""
    if frame is None or frame.empty:
        names = list(fallback_names or [])
        codes = list(fallback_codes or [])
        return names, [hex_by_code.get(c, "#79706E") for c in codes]
    periods = period_sort(frame["report_period_key"].astype(str).unique().tolist())
    latest = periods[-1] if periods else None
    src = frame if latest is None else frame[frame["report_period_key"].astype(str) == latest]
    if src.empty:
        src = frame
    names_by_code = {
        str(k): str(v)
        for k, v in (
            src.groupby("category_code", as_index=False)["category_name_primary"]
            .agg(lambda s: s.astype(str).iloc[-1])
            .set_index("category_code")["category_name_primary"]
            .items()
        )
    }
    sizes = (
        src.groupby("category_code")["measure_value_signed"]
        .apply(lambda s: float(pd.to_numeric(s, errors="coerce").abs().sum()))
        .sort_values(ascending=False)
    )
    codes = [str(c) for c in sizes.index.tolist()]
    names = [str(names_by_code.get(c, c)) for c in codes]
    return names, [hex_by_code.get(c, "#79706E") for c in codes]


def filter_codes(frame: pd.DataFrame, codes) -> pd.DataFrame:
    if frame is None or frame.empty:
        return frame
    return frame[frame["category_code"].astype(str).isin(set(map(str, codes)))].copy()


def scope_frame(frame: pd.DataFrame, *scopes: str) -> pd.DataFrame:
    if frame is None or frame.empty:
        return frame
    wanted = {str(s).lower() for s in scopes}
    key = frame["data_scope_key"].astype(str).str.lower()
    return frame[key.isin(wanted)].copy()


def render_band_cell(
    panels: list[tuple[pd.DataFrame, str]],
    *,
    rank_df: pd.DataFrame,
    band_key: str,
    hex_by_code: dict[str, str],
    gdp,
    psc,
    alt,
    mo,
    empty_msg: str,
    width: int = 240,
    height: int = 440,
):
    _band_domain, _band_range, sub = scale_for_band(rank_df, band_key, hex_by_code)
    if sub.empty:
        return mo.md(empty_msg)
    codes = sub["category_code"].astype(str).tolist()
    built: list = []
    for frame, title in panels:
        sliced = filter_codes(frame, codes)
        if sliced is None or sliced.empty:
            continue
        order = period_sort(sliced["report_period_key"].astype(str).unique().tolist())
        if not order:
            continue
        built.append((sliced, title, order))
    parts = []
    for i, (sliced, title, order) in enumerate(built):
        parts.append(
            psc.build_stacked_bar(
                sliced,
                gdp,
                x_col="report_period_key",
                x_title="Period",
                x_order=order,
                title=title,
                width=width,
                height=height,
                label_font_size=10,
                show_legend=i == len(built) - 1,
                color_domain=_band_domain,
                color_range=_band_range,
                stack_by_size=True,
            )
        )
    if not parts:
        return mo.md(empty_msg)
    canvas = (
        alt.hconcat(*parts).resolve_scale(color="shared", y="independent")
        if len(parts) > 1
        else parts[0]
    )
    n_legend = max(len(_band_domain), 1)
    columns = 4 if n_legend > 24 else (3 if n_legend > 12 else 2)
    return mo.ui.altair_chart(
        canvas.configure_axisY(grid=False, ticks=False, labels=False, domain=False)
        .configure_legend(
            orient="bottom",
            direction="horizontal",
            labelLimit=220,
            titleLimit=160,
            columns=columns,
            symbolType="square",
        )
    )
