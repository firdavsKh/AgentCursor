#!/usr/bin/env python3
"""Balance of Payments — top-down analytical explorer (marimo).

Walk PB indicators from presentation totals down the category tree.
Uses prepared_model CSVs (run scripts/prepare_model_pieces.py first).

  python -m marimo edit apps/pb_main.py
"""

import marimo

__generated_with = "0.25.0"
app = marimo.App(
    width="columns",
    app_title="BoP Analytics",
    layout_file="layouts/pb_main.slides.json",
    sql_output="native",
)


@app.cell
def _():
    import re
    from pathlib import Path

    import marimo as mo
    import pandas as pd

    return Path, mo, pd


@app.cell
def _():
    BOP_SECTION_CHILDREN = {
        "I.": ("1.", "2.", "3."),
        "II.": (),
        "III.": ("4.", "5.", "6.", "7."),
        "IV.": (),
        "V.": (),
        "VI.": (),
    }
    BOP_TOP_CODES = ("I.", "II.", "III.", "IV.", "V.", "VI.")
    return


@app.cell
def _(mo):
    mo.md(r"""
    # Balance of Payments — analytical workflow

    Start by choosing a **publication period range** (`from_date` → `to_date`).
    Later steps will drill BoP indicators inside that range.

    Signed values use `measure_value_signed` (contribution to overall balance).
    """)
    return


@app.cell
def _(Path, mo):
    notebook_dir = mo.notebook_dir()
    repo_root = Path(notebook_dir).resolve().parent if notebook_dir else Path.cwd()
    default_model_dir = str(repo_root / "prepared_model")
    model_dir = mo.ui.text(value=default_model_dir, label="Model directory")
    model_dir
    return (model_dir,)


@app.cell
def _(Path, mo, model_dir, pd):

    _MODEL_CSVS = (
        "fact_rows_long",
        "dim_table",
        "dim_report_period",
        "dim_category_member",
        "dim_measure_type",
        "dim_data_scope",
        "bridge_category_closure",
    )
    _NUMERIC_COLS = (
        "measure_value",
        "measure_value_signed",
        "balance_contribution_sign",
        "pb_table",
        "hierarchy_level",
        "period_sort_key",
        "report_year",
        "distance",
        "source_row",
    )

    _base_dir = Path(model_dir.value).expanduser().resolve()
    tables = {}
    _missing = []

    for _name in _MODEL_CSVS:
        _path = _base_dir / f"{_name}.csv"
        if not _path.exists():
            _missing.append(_name)
            tables[_name] = pd.DataFrame()
            continue
        _frame = pd.read_csv(_path)
        for _ncol in _NUMERIC_COLS:
            if _ncol in _frame.columns:
                _frame[_ncol] = pd.to_numeric(_frame[_ncol], errors="coerce")
        tables[_name] = _frame

    if _missing:
        load_status = mo.md(
            "Missing CSVs (run `scripts/prepare_model_pieces.py` first):\n\n"
            + "\n".join(f"- `{_name}.csv`" for _name in _missing)
            + f"\n\nLooked in `{_base_dir}`"
        )
    else:
        load_status = mo.md(
            f"Loaded `{_base_dir}` · **{len(tables['fact_rows_long']):,}** fact rows · "
            f"**{len(tables['dim_category_member']):,}** category members"
        )

    load_status
    tables
    return (tables,)


@app.cell
def _():
    return


@app.cell
def _(pd, tables):

    _facts = tables["fact_rows_long"].copy()
    _cats = tables["dim_category_member"].copy()

    if _cats.empty:
        category_index = pd.DataFrame(
            columns=[
                "table_key",
                "category_code",
                "category_label",
                "parent_category_code",
                "hierarchy_level",
            ]
        )
    else:
        _idx = _cats.copy()
        if "pb_table" in _idx.columns:
            _idx["table_key"] = "PB" + _idx["pb_table"].astype(int).astype(str)
        elif "table_key" not in _idx.columns:
            _idx["table_key"] = ""
        _primary = _idx.get("category_name_primary")
        _english = _idx.get("category_name_en")
        if _primary is not None:
            _idx["category_label"] = _primary.fillna(_english)
        elif _english is not None:
            _idx["category_label"] = _english
        else:
            _idx["category_label"] = _idx["category_code"]
        _keep = [
            c
            for c in (
                "table_key",
                "category_code",
                "category_label",
                "parent_category_code",
                "hierarchy_level",
            )
            if c in _idx.columns
        ]
        category_index = (
            _idx[_keep]
            .dropna(subset=["category_code"])
            .drop_duplicates(["table_key", "category_code"])
            .reset_index(drop=True)
        )

    if _facts.empty or _cats.empty:
        fact_enriched = pd.DataFrame()
    else:
        _cat_cols = [
            c
            for c in (
                "category_member_key",
                "category_code",
                "category_name_primary",
                "category_name_en",
                "hierarchy_level",
                "parent_category_code",
                "balance_contribution_sign",
                "balance_sign_label",
            )
            if c in _cats.columns
        ]
        _drop = [
            c
            for c in (
                "category_code",
                "hierarchy_level",
                "parent_category_code",
                "balance_contribution_sign",
                "balance_sign_label",
            )
            if c in _facts.columns and c in _cat_cols and c != "category_member_key"
        ]
        fact_enriched = _facts.drop(columns=_drop, errors="ignore").merge(
            _cats[_cat_cols], on="category_member_key", how="left"
        )

        if "measure_value_signed" not in fact_enriched.columns:
            _sign = pd.to_numeric(
                fact_enriched.get("balance_contribution_sign"), errors="coerce"
            ).fillna(1)
            fact_enriched["measure_value_signed"] = (
                pd.to_numeric(fact_enriched["measure_value"], errors="coerce").fillna(0.0)
                * _sign
            )

        if "period_bucket" in fact_enriched.columns:
            _bucket = fact_enriched["period_bucket"].fillna("").astype(str).str.strip()
            _fallback = (
                fact_enriched["measure_type_key"]
                if "measure_type_key" in fact_enriched.columns
                else ""
            )
            fact_enriched["year_bucket"] = _bucket.where(_bucket != "", _fallback)
        elif "measure_type_key" in fact_enriched.columns:
            fact_enriched["year_bucket"] = fact_enriched["measure_type_key"]
        else:
            fact_enriched["year_bucket"] = ""

        _primary2 = fact_enriched.get("category_name_primary")
        _english2 = fact_enriched.get("category_name_en")
        if _primary2 is not None:
            fact_enriched["category_label"] = _primary2.fillna(_english2)
        elif _english2 is not None:
            fact_enriched["category_label"] = _english2
        else:
            fact_enriched["category_label"] = fact_enriched["category_code"]


    import importlib
    import pb_hierarchy

    importlib.reload(pb_hierarchy)
    from pb_hierarchy import shift_non_roman_hierarchy_levels


    if not category_index.empty:
        category_index = shift_non_roman_hierarchy_levels(category_index)
    if not fact_enriched.empty:
        fact_enriched = shift_non_roman_hierarchy_levels(fact_enriched)

    category_index, fact_enriched
    return (fact_enriched,)


@app.cell
def period_calendar(fact_enriched, pd, tables):

    from datetime import date as _date
    from datetime import timedelta as _timedelta

    def _quarter_bounds(year: int, quarter: int):
        """Return inclusive calendar dates for a report quarter."""
        q = int(quarter)
        y = int(year)
        start_month = 3 * (q - 1) + 1
        start = _date(y, start_month, 1)
        if q == 4:
            end = _date(y, 12, 31)
        else:
            end_month = start_month + 3
            end = _date(y, end_month, 1) - _timedelta(days=1)
        return start, end


    _period_src = tables.get("dim_report_period", pd.DataFrame()).copy()
    # Date picker lists publication vintages; lagged economic periods stay on facts.
    _pub_col = (
        "publication_period_key"
        if "publication_period_key" in fact_enriched.columns
        else "report_period_key"
    )
    if not fact_enriched.empty and _pub_col in fact_enriched.columns:
        _pub_keys = (
            fact_enriched[[_pub_col]]
            .dropna()
            .drop_duplicates()
            .rename(columns={_pub_col: "report_period_key"})
        )
        if not _period_src.empty and "report_period_key" in _period_src.columns:
            _joined = _period_src.merge(_pub_keys, on="report_period_key", how="inner")
            _period_src = _joined if not _joined.empty else _pub_keys.copy()
        else:
            _period_src = _pub_keys.copy()
    if _period_src.empty and not fact_enriched.empty:
        _keys = (
            fact_enriched[["report_period_key"]]
            .dropna()
            .drop_duplicates()
            .assign(
                report_year=lambda d: d["report_period_key"]
                .astype(str)
                .str.extract(r"(\d{4})")
                .astype(float),
                report_quarter=lambda d: d["report_period_key"]
                .astype(str)
                .str.extract(r"Q(\d)")
                .astype(float),
            )
        )
        _period_src = _keys

    if _period_src.empty:
        period_calendar = pd.DataFrame(
            columns=[
                "report_period_key",
                "report_year",
                "report_quarter",
                "period_start",
                "period_end",
                "period_sort_key",
            ]
        )
    else:
        _pc = _period_src.copy()
        if "report_year" not in _pc.columns or "report_quarter" not in _pc.columns:
            _pc["report_year"] = (
                _pc["report_period_key"].astype(str).str.extract(r"(\d{4})")[0].astype(int)
            )
            _pc["report_quarter"] = (
                _pc["report_period_key"].astype(str).str.extract(r"Q(\d)")[0].astype(int)
            )
        _pc["report_year"] = pd.to_numeric(_pc["report_year"], errors="coerce").astype("Int64")
        _pc["report_quarter"] = pd.to_numeric(
            _pc["report_quarter"], errors="coerce"
        ).astype("Int64")
        _bounds = _pc.apply(
            lambda r: _quarter_bounds(int(r["report_year"]), int(r["report_quarter"]))
            if pd.notna(r["report_year"]) and pd.notna(r["report_quarter"])
            else (pd.NaT, pd.NaT),
            axis=1,
            result_type="expand",
        )
        _pc["period_start"] = pd.to_datetime(_bounds[0])
        _pc["period_end"] = pd.to_datetime(_bounds[1])
        if "period_sort_key" not in _pc.columns:
            _pc["period_sort_key"] = (
                _pc["report_year"].astype(int) * 10 + _pc["report_quarter"].astype(int)
            )
        period_calendar = (
            _pc[
                [
                    c
                    for c in (
                        "report_period_key",
                        "report_year",
                        "report_quarter",
                        "period_start",
                        "period_end",
                        "period_sort_key",
                    )
                    if c in _pc.columns
                ]
            ]
            .drop_duplicates("report_period_key")
            .sort_values("period_sort_key")
            .reset_index(drop=True)
        )

    period_calendar
    return (period_calendar,)


@app.cell
def period_selector(mo, period_calendar):
    from datetime import date as _date

    _help = mo.md(r"""
    ### 1. Period range

    Pick **from_date** and **to_date**. Tables and pivots keep every publication quarter whose calendar span overlaps that range.

    Charts use **quarter over quarter** only: the latest selected quarter and the same quarter in the previous year. Extra quarters in the range are omitted from charts unless a chart is marked to show more than two periods.

    Example: `2026-Q1` covers 2026-01-01 > 2026-03-31.
    """)

    if period_calendar.empty:
        _min_d = _date(2020, 1, 1)
        _max_d = _date(2030, 12, 31)
        _default = (_min_d, _max_d)
        _available_txt = "_No report periods found in the prepared model._"
    else:
        _min_d = period_calendar["period_start"].min().date()
        _max_d = period_calendar["period_end"].max().date()
        _default = (_min_d, _max_d)
        _rows = ", ".join(
            f"`{r.report_period_key}` ({r.period_start.date()} > {r.period_end.date()})"
            for r in period_calendar.itertuples()
        )
        _available_txt = f"Available publication periods: {_rows}"

    period_range = mo.ui.date_range(
        start=_min_d,
        stop=_max_d,
        value=_default,
        label="from_date > to_date",
    )

    mo.vstack(
        [
            _help,
            period_range,
            mo.md(_available_txt),
        ],
        gap=0.4,
    )
    return (period_range,)


@app.cell
def period_filter(fact_enriched, mo, pd, period_calendar, period_range):
    from datetime import date as _date

    _il = __import__("importlib")
    _qoq = _il.reload(_il.import_module("pb_styles.period_qoq"))

    _from_date, _to_date = period_range.value
    if isinstance(_from_date, str):
        _from_date = _date.fromisoformat(_from_date)
    if isinstance(_to_date, str):
        _to_date = _date.fromisoformat(_to_date)

    # Inclusive overlap: quarter intersects [from_date, to_date]
    if period_calendar.empty:
        selected_periods = period_calendar.copy()
    else:
        _start = pd.to_datetime(_from_date)
        _end = pd.to_datetime(_to_date)
        selected_periods = period_calendar[
            (period_calendar["period_end"] >= _start)
            & (period_calendar["period_start"] <= _end)
        ].copy()

    _selected_keys = set(selected_periods["report_period_key"].astype(str))
    _filter_col = (
        "publication_period_key"
        if (not fact_enriched.empty and "publication_period_key" in fact_enriched.columns)
        else "report_period_key"
    )
    if fact_enriched.empty:
        facts_in_range = fact_enriched.copy()
    else:
        facts_in_range = fact_enriched[
            fact_enriched[_filter_col].astype(str).isin(_selected_keys)
        ].copy()

    _pair = _qoq.chart_period_keys(sorted(_selected_keys))
    if len(_selected_keys) > 1:
        chart_period_keys = _pair
        facts_for_charts = _qoq.restrict_periods(
            facts_in_range, chart_period_keys, col=_filter_col
        )
        if "report_period_key" in facts_for_charts.columns:
            facts_for_charts = _qoq.restrict_periods(
                facts_for_charts, chart_period_keys, col="report_period_key"
            )
    else:
        chart_period_keys = None
        facts_for_charts = facts_in_range.copy() if facts_in_range is not None else facts_in_range

    _keys_txt = ", ".join(f"`{k}`" for k in sorted(_selected_keys)) or "_none_"
    _chart_txt = (
        ", ".join(f"`{k}`" for k in (_pair or []))
        if len(_selected_keys) > 1
        else "same as tables (one quarter selected; YoY lag rows stay on charts)"
    )
    period_filter_status = mo.md(
        f"""
    **Selected range:** `{_from_date}` > `{_to_date}`

    **Tables / pivots (all overlapping quarters):** {_keys_txt}

    **Charts (same quarter, previous vs current year):** {_chart_txt}

    **Fact rows in range:** **{len(facts_in_range):,}**
    """
    )
    period_filter_status
    return chart_period_keys, facts_for_charts, facts_in_range


@app.cell
def pt_pb1_lvl1(facts_in_range, pd):
    tbl_pb1 = facts_in_range[facts_in_range["table_key"].isin(["PB1"])]
    hierarchy_levels = [1]
    pt_pb1_lvl1 = pd.pivot_table(
        data=tbl_pb1[tbl_pb1["hierarchy_level"].isin(hierarchy_levels)],
        columns=["report_period_key", "period_bucket"],
        index=[
            "table_key",
            "hierarchy_level",
            "category_code",
            "category_name_primary",
        ],
        values=["measure_value_signed"],
    )
    pt_pb1_lvl1
    
    return (pt_pb1_lvl1,)


@app.cell(hide_code=True)
def pb1_depth_pivot(pt_pb1_lvl1):
    # Filter VI. from pt_pb1_lvl1 for the chart / display table
    pb1_depth_pivot = pt_pb1_lvl1[
        pt_pb1_lvl1.index.get_level_values("category_code").astype(str) != "VI."
    ]
    _hos = __import__("importlib").reload(
        __import__("pb_styles.hierarchy_outline", fromlist=["apply_hierarchy_outline_style"])
    )
    _hos.apply_hierarchy_outline_style(pb1_depth_pivot)

    return (pb1_depth_pivot,)


@app.cell(hide_code=True)
def pb1_depth_chart_yoy(
    Path,
    chart_period_keys,
    fact_enriched,
    facts_in_range,
    mo,
    model_dir,
    pb1_depth_pivot,
    pd,
):
    _re = __import__("re")
    _alt = __import__("altair")
    _cs = __import__("importlib").reload(
        __import__("pb_styles.color_schema", fromlist=["COLOR_SCHEMA"])
    )
    _pb_gdp = __import__("importlib").reload(__import__("pb_gdp"))
    _psc = __import__("importlib").reload(
        __import__("pb_styles.pb1_stacked_chart", fromlist=["build_stacked_bar"])
    )

    def _lag_period_key(key: str):
        m = _re.match(r"^(\d{4})-Q([1-4])$", str(key).strip())
        if not m:
            return None
        return f"{int(m.group(1)) - 1}-Q{m.group(2)}"

    def _period_sort(keys):
        def _key(v):
            m = _re.match(r"^(\d{4})-Q([1-4])$", str(v).strip())
            if not m:
                return (0, 0, str(v))
            return (int(m.group(1)), int(m.group(2)), str(v))
        return sorted(keys, key=_key)

    _gdp = _pb_gdp.load_gdp_fact(repo_root=Path(model_dir.value).expanduser().resolve().parent)

    _src = fact_enriched if not fact_enriched.empty else facts_in_range
    _base_tbl = _src[_src["table_key"].astype(str) == "PB1"].copy()

    _pub_col = "publication_period_key" if "publication_period_key" in facts_in_range.columns else "report_period_key"
    _selected = (
        sorted(facts_in_range[_pub_col].dropna().astype(str).unique().tolist())
        if not facts_in_range.empty and _pub_col in facts_in_range.columns
        else sorted(_base_tbl["report_period_key"].dropna().astype(str).unique().tolist())
    )
    _current_period = _selected[-1] if _selected else None
    _lag_period = _lag_period_key(_current_period) if _current_period else None

    def normalize_period(df: pd.DataFrame, period_key: str = "report_period_key"):
        periods_priority = ("previous_year", "current_year")
        data = df.copy()
        if data.empty:
            return data
        if "period_bucket" in data.columns:
            data["period_bucket"] = pd.Categorical(
                data["period_bucket"], categories=periods_priority, ordered=True
            )
            subset = ["category_member_key", period_key] if "category_member_key" in data.columns else [period_key]
            data = data.sort_values([period_key, "period_bucket"]).drop_duplicates(
                subset=subset, keep="first"
            )
        return data

    pb1_df = normalize_period(facts_in_range if not facts_in_range.empty else _base_tbl)
    if "table_key" in pb1_df.columns:
        pb1_df = pb1_df[pb1_df["table_key"].astype(str) == "PB1"].copy()

    _pb1_lvl1 = pb1_df.copy()
    if "hierarchy_level" in _pb1_lvl1.columns:
        _pb1_lvl1 = _pb1_lvl1[pd.to_numeric(_pb1_lvl1["hierarchy_level"], errors="coerce") == 1]
    if "category_code" in _pb1_lvl1.columns:
        _pb1_lvl1 = _pb1_lvl1[_pb1_lvl1["category_code"].astype(str) != "VI."]

    _long_bucket = _psc.pivot_to_long(pb1_depth_pivot)

    _qoq = __import__("importlib").reload(__import__("pb_styles.period_qoq", fromlist=["period_qoq"]))
    _long_bucket = _long_bucket[_long_bucket["category_code"].astype(str) != "V."]
    _long_bucket = _qoq.restrict_periods(_long_bucket, chart_period_keys)
    _period_order = _period_sort(_long_bucket["report_period_key"].astype(str).unique().tolist())

    _lag_df = _pb1_lvl1[_pb1_lvl1["category_code"].astype(str) != "V."].copy() if "category_code" in _pb1_lvl1.columns else _pb1_lvl1
    _lag_df = _qoq.restrict_periods(_lag_df, chart_period_keys)
    _lag_order = _period_sort(_lag_df["report_period_key"].astype(str).unique().tolist()) if not _lag_df.empty else []

    # Same category_code → same hex on both panels (union domain, even if V. is only on the left).
    _color_domain, _color_range = _cs.color_scale_spec(_long_bucket, _lag_df, _pb1_lvl1)

    _bucket_chart = _psc.build_stacked_bar(
        _long_bucket,
        _gdp,
        x_col="report_period_key",
        x_title="Period",
        x_order=_period_order,
        title=f"Period `{_current_period}` (USD mn, % of GDP)",
        width=320,
        height=380,
        label_font_size=15,
        show_legend=False,
        color_domain=_color_domain,
        color_range=_color_range,
    )

    _lag_title = f"Lag `{_current_period}` vs `{_lag_period}` (USD mn, % of GDP)"
    _lag_chart = None
    if not _lag_df.empty and _lag_order:
        _lag_chart = _psc.build_stacked_bar(
            _lag_df,
            _gdp,
            x_col="report_period_key",
            x_title="Period",
            x_order=_lag_order,
            title=_lag_title,
            width=320,
            height=380,
            label_font_size=15,
            show_legend=True,
            color_domain=_color_domain,
            color_range=_color_range,
        )

    _canvas_parts = [_bucket_chart] + ([_lag_chart] if _lag_chart is not None else [])
    _canvas = (
        _alt.hconcat(*_canvas_parts)
        .resolve_scale(color="shared", y="shared")
        .configure_legend(orient="right", labelLimit=320, titleLimit=200)
            .configure_axisY(grid=False, ticks=False, labels=False, domain=False)
    )
    pb1_depth_chart_yoy = mo.ui.altair_chart(_canvas)
    pb1_depth_chart_yoy
    return (pb1_df,)


@app.cell(hide_code=True)
def pb1_lvl2_chart(Path, chart_period_keys, mo, model_dir, pb1_df, pd):
    _qoq = __import__("importlib").reload(__import__("pb_styles.period_qoq", fromlist=["period_qoq"]))
    _alt = __import__("altair")
    _cs = __import__("importlib").reload(
        __import__("pb_styles.color_schema", fromlist=["COLOR_SCHEMA"])
    )
    _pb_gdp = __import__("importlib").reload(__import__("pb_gdp"))
    _psc = __import__("importlib").reload(
        __import__("pb_styles.pb1_stacked_chart", fromlist=["build_stacked_bar"])
    )

    def _period_sort(keys):
        _re = __import__("re")
        def _key(v):
            m = _re.match(r"^(\d{4})-Q([1-4])$", str(v).strip())
            if not m:
                return (0, 0, str(v))
            return (int(m.group(1)), int(m.group(2)), str(v))
        return sorted(keys, key=_key)

    _gdp = _pb_gdp.load_gdp_fact(repo_root=Path(model_dir.value).expanduser().resolve().parent)

    _pb1_lvl2 = pb1_df.copy()
    if "hierarchy_level" in _pb1_lvl2.columns:
        _pb1_lvl2 = _pb1_lvl2[pd.to_numeric(_pb1_lvl2["hierarchy_level"], errors="coerce") == 2]
    if "category_code" in _pb1_lvl2.columns:
        _pb1_lvl2 = _pb1_lvl2[_pb1_lvl2["category_code"].astype(str) != "VI."]

    _lvl2_chart_df = _qoq.restrict_periods(_pb1_lvl2, chart_period_keys)
    _order = _period_sort(_lvl2_chart_df["report_period_key"].astype(str).unique().tolist()) if not _lvl2_chart_df.empty else []
    _dom, _rng = _cs.color_scale_spec(_lvl2_chart_df)

    if _lvl2_chart_df.empty or not _order:
        pb1_lvl2_chart = mo.md("_No PB1 hierarchy level-2 rows in the selected range._")
    else:
        _chart = _psc.build_stacked_bar(
            _lvl2_chart_df,
            _gdp,
            x_col="report_period_key",
            x_title="Period",
            x_order=_order,
            title="PB1 hierarchy level 2 (USD mn, % of GDP)",
            width=520,
            height=420,
            label_font_size=13,
            show_legend=True,
            color_domain=_dom,
            color_range=_rng,
        )
        pb1_lvl2_chart = mo.ui.altair_chart(_chart)

    _idx = [
        c
        for c in ("hierarchy_level", "category_code", "category_name_primary")
        if c in _pb1_lvl2.columns
    ] or ["category_code", "category_name_primary"]
    pb1_depth_pivot2 = pd.pivot_table(
        _pb1_lvl2,
        columns=["report_period_key"],
        index=_idx,
        values=["measure_value_signed"],
    )
    _hos = __import__("importlib").reload(
        __import__("pb_styles.hierarchy_outline", fromlist=["apply_hierarchy_outline_style"])
    )
    _hos.apply_hierarchy_outline_style(pb1_depth_pivot2)
    return (pb1_lvl2_chart,)


@app.cell
def _(pb1_lvl2_chart):
    pb1_lvl2_chart
    return


@app.cell(hide_code=True)
def pb1_gs_chart(Path, chart_period_keys, mo, model_dir, pb1_df, pd):
    _qoq = __import__("importlib").reload(__import__("pb_styles.period_qoq", fromlist=["period_qoq"]))
    _alt = __import__("altair")
    _cs = __import__("importlib").reload(
        __import__("pb_styles.color_schema", fromlist=["COLOR_SCHEMA"])
    )
    _pb_gdp = __import__("importlib").reload(__import__("pb_gdp"))
    _psc = __import__("importlib").reload(
        __import__("pb_styles.pb1_stacked_chart", fromlist=["build_stacked_bar"])
    )
    _hos = __import__("importlib").reload(
        __import__("pb_styles.hierarchy_outline", fromlist=["apply_hierarchy_outline_style"])
    )

    def _period_sort(keys):
        _re = __import__("re")
        def _key(v):
            m = _re.match(r"^(\d{4})-Q([1-4])$", str(v).strip())
            if not m:
                return (0, 0, str(v))
            return (int(m.group(1)), int(m.group(2)), str(v))
        return sorted(keys, key=_key)

    _gdp = _pb_gdp.load_gdp_fact(repo_root=Path(model_dir.value).expanduser().resolve().parent)

    _code = pb1_df["category_code"].astype(str)

    # Same-level children of 1.: 1.1., 1.2., 1.export, 1.import.
    # Next-level export/import of 1.1. / 1.2.: FOB goods + services export/import.
    _GS_TABLE_CODES = (
        "1.",
        "1.1.",
        "1.1.export (FOB)",
        "1.1.import (FOB)",
        "1.2.",
        "1.2.3.1.",
        "1.2.3.2.",
        "1.export",
        "1.import",
    )
    _GS_BAL_CODES = ("1.1.", "1.2.")
    _GS_DETAIL_CODES = (
        "1.1.export (FOB)",
        "1.1.import (FOB)",
        "1.2.3.1.",
        "1.2.3.2.",
    )
    _DETAIL_LABELS = {
        "1.1.export (FOB)": "Goods export (FOB)",
        "1.1.import (FOB)": "Goods import (FOB)",
        "1.2.3.1.": "Services export",
        "1.2.3.2.": "Services import",
    }

    _gs = pb1_df[_code.isin(_GS_TABLE_CODES)].copy()

    _idx = [
        c
        for c in ("category_code", "hierarchy_level", "category_name_primary")
        if c in _gs.columns
    ] or ["category_code", "category_name_primary"]
    pb1_gs_pivot = pd.pivot_table(
        _gs,
        columns=["report_period_key"],
        index=_idx,
        values=["measure_value_signed"],
    )

    def _gs_panel(frame, title):
        frame = _qoq.restrict_periods(frame, chart_period_keys)
        order = (
            _period_sort(frame["report_period_key"].astype(str).unique().tolist())
            if not frame.empty
            else []
        )
        if frame.empty or not order:
            return None
        dom, rng = _cs.color_scale_spec(frame)
        return _psc.build_stacked_bar(
            frame,
            _gdp,
            x_col="report_period_key",
            x_title="Period",
            x_order=order,
            title=title,
            width=320,
            height=420,
            label_font_size=13,
            show_legend=True,
            color_domain=dom,
            color_range=rng,
        )

    _gs_bal = _gs[_gs["category_code"].astype(str).isin(_GS_BAL_CODES)].copy()
    _gs_detail = _gs[_gs["category_code"].astype(str).isin(_GS_DETAIL_CODES)].copy()
    if not _gs_detail.empty:
        _gs_detail = _gs_detail.copy()
        _gs_detail["category_name_primary"] = (
            _gs_detail["category_code"].astype(str).map(_DETAIL_LABELS)
            .fillna(_gs_detail["category_name_primary"])
        )

    _bal_chart = _gs_panel(_gs_bal, "Goods and services: 1.1. / 1.2. (USD mn, % of GDP)")
    _detail_chart = _gs_panel(
        _gs_detail,
        "1.1. / 1.2. by export / import (USD mn, % of GDP)",
    )
    _parts = [c for c in (_bal_chart, _detail_chart) if c is not None]
    if not _parts:
        pb1_gs_chart = mo.md("_No Goods and services child rows in the selected range._")
    else:
        _canvas = (
            _alt.hconcat(*_parts).resolve_scale(color="independent", y="shared")
            if len(_parts) > 1
            else _parts[0]
        )
        pb1_gs_chart = mo.ui.altair_chart(
            _canvas.configure_axisY(grid=False, ticks=False, labels=False, domain=False)
            .configure_legend(orient="bottom", labelLimit=320, titleLimit=200)
        )

    _hos.apply_hierarchy_outline_style(pb1_gs_pivot)

    return (pb1_gs_chart,)


@app.cell(hide_code=True)
def pb1_gs_chart_view(pb1_gs_chart):
    pb1_gs_chart
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Goods

    PB5 and PB6 -- trade by country. Four row levels (total -> CIS / far abroad -> region -> country).

    **Region** charts and tables for both publications come first, then **country** (top 12 plus Other). Each level has export, import, and surplus.
    """)
    return


@app.cell(hide_code=True)
def pb56_region_heading(mo):
    mo.md(r"""
    ### Region (PB5, PB6)

    Export / import / surplus stacked bars, then outline tables.
    """)
    return


@app.cell(hide_code=True)
def pb5_region_chart(
    Path,
    chart_period_keys,
    facts_in_range,
    mo,
    model_dir,
    pd,
):
    _qoq = __import__("importlib").reload(__import__("pb_styles.period_qoq", fromlist=["period_qoq"]))
    _re = __import__("re")
    _alt = __import__("altair")
    _cs = __import__("importlib").reload(
        __import__("pb_styles.color_schema", fromlist=["COLOR_SCHEMA"])
    )
    _pb_gdp = __import__("importlib").reload(__import__("pb_gdp"))
    _psc = __import__("importlib").reload(
        __import__("pb_styles.pb1_stacked_chart", fromlist=["build_stacked_bar"])
    )

    def _period_sort(keys):
        def _key(v):
            m = _re.match(r"^(\d{4})-Q([1-4])$", str(v).strip())
            if not m:
                return (0, 0, str(v))
            return (int(m.group(1)), int(m.group(2)), str(v))
        return sorted(keys, key=_key)

    _REGION_CODE_RE = _re.compile(r"^\d+\.\d+\.\d+\.$")

    _gdp = _pb_gdp.load_gdp_fact(repo_root=Path(model_dir.value).expanduser().resolve().parent)

    _pb5 = facts_in_range[facts_in_range["table_key"].astype(str) == "PB5"].copy()
    _pb5 = _pb5[_pb5["category_code"].astype(str).str.match(_REGION_CODE_RE, na=False)].copy()
    _pb5["hierarchy_level"] = 3
    _pb5["measure_value_signed"] = pd.to_numeric(_pb5["measure_value"], errors="coerce")

    _idx = [
        c
        for c in ("hierarchy_level", "category_code", "category_name_primary")
        if c in _pb5.columns
    ] or ["category_code", "category_name_primary"]

    def _scope_pivot(scope: str):
        frame = _pb5[_pb5["data_scope_key"].astype(str) == scope].copy()
        if frame.empty:
            return pd.DataFrame(), frame
        table = pd.pivot_table(
            frame,
            columns=["report_period_key"],
            index=_idx,
            values=["measure_value_signed"],
        )
        return table, frame

    pb5_region_export, pb5_region_export_long = _scope_pivot("export")
    pb5_region_import, pb5_region_import_long = _scope_pivot("import")
    pb5_region_surplus, pb5_region_surplus_long = _scope_pivot("surplus")

    def _region_panel(frame, title):
        frame = _qoq.restrict_periods(frame, chart_period_keys)
        order = (
            _period_sort(frame["report_period_key"].astype(str).unique().tolist())
            if not frame.empty
            else []
        )
        if frame.empty or not order:
            return None
        dom, rng = _cs.color_scale_spec(frame)
        return _psc.build_stacked_bar(
            frame,
            _gdp,
            x_col="report_period_key",
            x_title="Period",
            x_order=order,
            title=title,
            width=280,
            height=420,
            label_font_size=12,
            show_legend=True,
            color_domain=dom,
            color_range=rng,
        )

    _exp_chart = _region_panel(pb5_region_export_long, "PB5 export by region (USD mn, % of GDP)")
    _imp_chart = _region_panel(pb5_region_import_long, "PB5 import by region (USD mn, % of GDP)")
    _sur_chart = _region_panel(pb5_region_surplus_long, "PB5 surplus by region (USD mn, % of GDP)")
    _parts = [c for c in (_exp_chart, _imp_chart, _sur_chart) if c is not None]
    if not _parts:
        pb5_region_chart = mo.md("_No PB5 region rows in the selected range._")
    else:
        _canvas = (
            _alt.hconcat(*_parts).resolve_scale(color="shared", y="independent")
            if len(_parts) > 1
            else _parts[0]
        )
        pb5_region_chart = mo.ui.altair_chart(
            _canvas.configure_axisY(grid=False, ticks=False, labels=False, domain=False)
            .configure_legend(orient="bottom", labelLimit=320, titleLimit=200)
        )

    pb5_region_chart

    return pb5_region_export, pb5_region_import, pb5_region_surplus


@app.cell(hide_code=True)
def pb6_region_chart(
    Path,
    chart_period_keys,
    facts_in_range,
    mo,
    model_dir,
    pd,
):
    _qoq = __import__("importlib").reload(__import__("pb_styles.period_qoq", fromlist=["period_qoq"]))
    _re = __import__("re")
    _alt = __import__("altair")
    _cs = __import__("importlib").reload(
        __import__("pb_styles.color_schema", fromlist=["COLOR_SCHEMA"])
    )
    _pb_gdp = __import__("importlib").reload(__import__("pb_gdp"))
    _psc = __import__("importlib").reload(
        __import__("pb_styles.pb1_stacked_chart", fromlist=["build_stacked_bar"])
    )
    _cf = __import__("importlib").reload(__import__("pb_styles.cip_fob", fromlist=["cip_fob"]))

    def _period_sort(keys):
        def _key(v):
            m = _re.match(r"^(\d{4})-Q([1-4])$", str(v).strip())
            if not m:
                return (0, 0, str(v))
            return (int(m.group(1)), int(m.group(2)), str(v))
        return sorted(keys, key=_key)

    _REGION_CODE_RE = _re.compile(r"^\d+\.\d+\.\d+\.$")
    _gdp = _pb_gdp.load_gdp_fact(repo_root=Path(model_dir.value).expanduser().resolve().parent)

    _pb6 = facts_in_range[facts_in_range["table_key"].astype(str) == "PB6"].copy()
    _pb6 = _pb6[_pb6["category_code"].astype(str).str.match(_REGION_CODE_RE, na=False)].copy()
    _pb6["hierarchy_level"] = 3
    _pb6["measure_value_signed"] = pd.to_numeric(_pb6["measure_value"], errors="coerce")

    _pb5 = facts_in_range[facts_in_range["table_key"].astype(str) == "PB5"].copy()
    _pb5 = _pb5[_pb5["category_code"].astype(str).str.match(_REGION_CODE_RE, na=False)].copy()
    _pb5["hierarchy_level"] = 3
    _pb5["measure_value_signed"] = pd.to_numeric(_pb5["measure_value"], errors="coerce")

    _idx = [
        c
        for c in ("hierarchy_level", "category_code", "category_name_primary")
        if c in _pb6.columns
    ] or ["category_code", "category_name_primary"]

    def _scope_pivot(scope: str):
        frame = _pb6[_pb6["data_scope_key"].astype(str) == scope].copy()
        if frame.empty:
            return pd.DataFrame(), frame
        table = pd.pivot_table(
            frame,
            columns=["report_period_key"],
            index=_idx,
            values=["measure_value_signed"],
        )
        return table, frame

    pb6_region_export, pb6_region_export_long = _scope_pivot("export")
    pb6_region_import, pb6_region_import_long = _scope_pivot("import")
    pb6_region_surplus, pb6_region_surplus_long = _scope_pivot("surplus")

    def _combo(scope: str):
        return _cf.concat_cip_fob(
            _pb6[_pb6["data_scope_key"].astype(str) == scope],
            _pb5[_pb5["data_scope_key"].astype(str) == scope],
        )

    def _region_panel(frame, title, *, grouped=False):
        frame = _qoq.restrict_periods(frame, chart_period_keys)
        order = (
            _period_sort(frame["report_period_key"].astype(str).unique().tolist())
            if not frame.empty
            else []
        )
        if frame.empty or not order:
            return None
        color_src = (
            frame[frame["price_basis"].astype(str) == _cf.FOB_LABEL]
            if grouped and "price_basis" in frame.columns
            else frame
        )
        if color_src.empty:
            color_src = frame
        dom, rng = _cs.color_scale_spec(color_src)
        return _psc.build_stacked_bar(
            frame,
            _gdp,
            x_col="report_period_key",
            x_title="Period",
            x_order=order,
            title=title,
            width=340 if grouped else 280,
            height=420,
            label_font_size=11 if grouped else 12,
            show_legend=True,
            color_domain=dom,
            color_range=rng,
            group_col="price_basis" if grouped else None,
        )

    _exp_chart = _region_panel(pb6_region_export_long, "PB6 export by region (FOB, USD mn, % of GDP)")
    _imp_chart = _region_panel(
        _combo("import"),
        "Import by region: FOB vs CIP (USD mn, % of GDP)",
        grouped=True,
    )
    _sur_chart = _region_panel(
        _combo("surplus"),
        "Saldo by region: FOB vs CIP (USD mn, % of GDP)",
        grouped=True,
    )
    _parts = [c for c in (_exp_chart, _imp_chart, _sur_chart) if c is not None]
    if not _parts:
        pb6_region_chart = mo.md("_No PB6 region rows in the selected range._")
    else:
        _canvas = (
            _alt.hconcat(*_parts).resolve_scale(color="shared", y="independent")
            if len(_parts) > 1
            else _parts[0]
        )
        pb6_region_chart = mo.ui.altair_chart(
            _canvas.configure_axisY(grid=False, ticks=False, labels=False, domain=False)
            .configure_legend(orient="bottom", labelLimit=320, titleLimit=200)
        )

    pb6_region_chart

    return pb6_region_export, pb6_region_import, pb6_region_surplus


@app.cell(hide_code=True)
def pb5_region_export_tbl(mo, pb5_region_export):
    _hos = __import__("importlib").reload(
        __import__("pb_styles.hierarchy_outline", fromlist=["apply_hierarchy_outline_style"])
    )
    mo.md("### PB5 export by region")
    _hos.apply_hierarchy_outline_style(pb5_region_export)

    return


@app.cell(hide_code=True)
def pb5_region_import_tbl(mo, pb5_region_import):
    _hos = __import__("importlib").reload(
        __import__("pb_styles.hierarchy_outline", fromlist=["apply_hierarchy_outline_style"])
    )
    mo.md("### PB5 import by region")
    _hos.apply_hierarchy_outline_style(pb5_region_import)

    return


@app.cell(hide_code=True)
def pb5_region_surplus_tbl(mo, pb5_region_surplus):
    _hos = __import__("importlib").reload(
        __import__("pb_styles.hierarchy_outline", fromlist=["apply_hierarchy_outline_style"])
    )
    mo.md("### PB5 surplus by region")
    _hos.apply_hierarchy_outline_style(pb5_region_surplus)

    return


@app.cell(hide_code=True)
def pb6_region_export_tbl(mo, pb6_region_export):
    _hos = __import__("importlib").reload(
        __import__("pb_styles.hierarchy_outline", fromlist=["apply_hierarchy_outline_style"])
    )
    mo.md("### PB6 export by region")
    _hos.apply_hierarchy_outline_style(pb6_region_export)

    return


@app.cell(hide_code=True)
def pb6_region_import_tbl(mo, pb6_region_import):
    _hos = __import__("importlib").reload(
        __import__("pb_styles.hierarchy_outline", fromlist=["apply_hierarchy_outline_style"])
    )
    mo.md("### PB6 import by region")
    _hos.apply_hierarchy_outline_style(pb6_region_import)

    return


@app.cell(hide_code=True)
def pb6_region_surplus_tbl(mo, pb6_region_surplus):
    _hos = __import__("importlib").reload(
        __import__("pb_styles.hierarchy_outline", fromlist=["apply_hierarchy_outline_style"])
    )
    mo.md("### PB6 surplus by region")
    _hos.apply_hierarchy_outline_style(pb6_region_surplus)

    return


@app.cell(hide_code=True)
def pb56_country_heading(mo):
    mo.md(r"""
    ### Country (PB5, PB6)

    Countries ranked by latest-period |export| + |import| (max of PB5 and PB6) into **Top 10**, **11-25**, **26-50**, and **>51**. Each band: PB5 export / import / saldo, then PB6 export / import CIF / import FOB / saldo CIF / saldo FOB. One legend per cell; country colors are constant across charts.
    """)
    return


@app.cell(hide_code=True)
def country_band_data(Path, facts_for_charts, model_dir):
    _il = __import__("importlib")
    _il.reload(_il.import_module("pb_styles.color_schema"))
    _cb = _il.reload(_il.import_module("pb_styles.country_bands"))
    _pb_gdp = _il.reload(_il.import_module("pb_gdp"))
    _il.reload(_il.import_module("pb_styles.pb1_stacked_chart"))

    pb5_country_long = _cb.geo_frame(facts_for_charts, "PB5")
    pb6_country_long = _cb.geo_frame(facts_for_charts, "PB6")
    country_rank = _cb.rank_countries(pb5_country_long, pb6_country_long)
    country_hex = _cb.color_map(country_rank)
    country_gdp = _pb_gdp.load_gdp_fact(
        repo_root=Path(model_dir.value).expanduser().resolve().parent
    )
    return (
        country_gdp,
        country_hex,
        country_rank,
        pb5_country_long,
        pb6_country_long,
    )


@app.cell(hide_code=True)
def pb5_country_top10(
    country_gdp,
    country_hex,
    country_rank,
    mo,
    pb5_country_long,
):
    _alt = __import__("altair")
    _il = __import__("importlib")
    _psc = _il.reload(_il.import_module("pb_styles.pb1_stacked_chart"))
    _cb = _il.reload(_il.import_module("pb_styles.country_bands"))
    _BAND = 'top10'
    _label = dict((k, lab) for k, lab, *_ in _cb.BANDS)[_BAND]
    pb5_country_top10 = _cb.render_band_cell(
        [
            (_cb.scope_frame(pb5_country_long, "export"), f"PB5 export - {_label}"),
            (_cb.scope_frame(pb5_country_long, "import"), f"PB5 import - {_label}"),
            (_cb.scope_frame(pb5_country_long, "surplus", "saldo"), f"PB5 saldo - {_label}"),
        ],
        rank_df=country_rank,
        band_key=_BAND,
        hex_by_code=country_hex,
        gdp=country_gdp,
        psc=_psc,
        alt=_alt,
        mo=mo,
        empty_msg=f"_No PB5 countries in {_label}._",
        width=260,
        height=440,
    )
    pb5_country_top10
    return


@app.cell(hide_code=True)
def pb6_country_top10(
    country_gdp,
    country_hex,
    country_rank,
    mo,
    pb5_country_long,
    pb6_country_long,
):
    _alt = __import__("altair")
    _il = __import__("importlib")
    _psc = _il.reload(_il.import_module("pb_styles.pb1_stacked_chart"))
    _cb = _il.reload(_il.import_module("pb_styles.country_bands"))
    _BAND = 'top10'
    _label = dict((k, lab) for k, lab, *_ in _cb.BANDS)[_BAND]
    pb6_country_top10 = _cb.render_band_cell(
        [
            (_cb.scope_frame(pb6_country_long, "export"), f"PB6 export - {_label}"),
            (_cb.scope_frame(pb5_country_long, "import"), f"PB6 import CIF - {_label}"),
            (_cb.scope_frame(pb6_country_long, "import"), f"PB6 import FOB - {_label}"),
            (_cb.scope_frame(pb5_country_long, "surplus", "saldo"), f"PB6 saldo CIF - {_label}"),
            (_cb.scope_frame(pb6_country_long, "surplus", "saldo"), f"PB6 saldo FOB - {_label}"),
        ],
        rank_df=country_rank,
        band_key=_BAND,
        hex_by_code=country_hex,
        gdp=country_gdp,
        psc=_psc,
        alt=_alt,
        mo=mo,
        empty_msg=f"_No PB6 countries in {_label}._",
        width=200,
        height=440,
    )
    pb6_country_top10
    return


@app.cell(hide_code=True)
def pb5_country_11_25(
    country_gdp,
    country_hex,
    country_rank,
    mo,
    pb5_country_long,
):
    _alt = __import__("altair")
    _il = __import__("importlib")
    _psc = _il.reload(_il.import_module("pb_styles.pb1_stacked_chart"))
    _cb = _il.reload(_il.import_module("pb_styles.country_bands"))
    _BAND = 'r11_25'
    _label = dict((k, lab) for k, lab, *_ in _cb.BANDS)[_BAND]
    pb5_country_11_25 = _cb.render_band_cell(
        [
            (_cb.scope_frame(pb5_country_long, "export"), f"PB5 export - {_label}"),
            (_cb.scope_frame(pb5_country_long, "import"), f"PB5 import - {_label}"),
            (_cb.scope_frame(pb5_country_long, "surplus", "saldo"), f"PB5 saldo - {_label}"),
        ],
        rank_df=country_rank,
        band_key=_BAND,
        hex_by_code=country_hex,
        gdp=country_gdp,
        psc=_psc,
        alt=_alt,
        mo=mo,
        empty_msg=f"_No PB5 countries in {_label}._",
        width=260,
        height=440,
    )
    pb5_country_11_25
    return


@app.cell(hide_code=True)
def pb6_country_11_25(
    country_gdp,
    country_hex,
    country_rank,
    mo,
    pb5_country_long,
    pb6_country_long,
):
    _alt = __import__("altair")
    _il = __import__("importlib")
    _psc = _il.reload(_il.import_module("pb_styles.pb1_stacked_chart"))
    _cb = _il.reload(_il.import_module("pb_styles.country_bands"))
    _BAND = 'r11_25'
    _label = dict((k, lab) for k, lab, *_ in _cb.BANDS)[_BAND]
    pb6_country_11_25 = _cb.render_band_cell(
        [
            (_cb.scope_frame(pb6_country_long, "export"), f"PB6 export - {_label}"),
            (_cb.scope_frame(pb5_country_long, "import"), f"PB6 import CIF - {_label}"),
            (_cb.scope_frame(pb6_country_long, "import"), f"PB6 import FOB - {_label}"),
            (_cb.scope_frame(pb5_country_long, "surplus", "saldo"), f"PB6 saldo CIF - {_label}"),
            (_cb.scope_frame(pb6_country_long, "surplus", "saldo"), f"PB6 saldo FOB - {_label}"),
        ],
        rank_df=country_rank,
        band_key=_BAND,
        hex_by_code=country_hex,
        gdp=country_gdp,
        psc=_psc,
        alt=_alt,
        mo=mo,
        empty_msg=f"_No PB6 countries in {_label}._",
        width=200,
        height=440,
    )
    pb6_country_11_25
    return


@app.cell(hide_code=True)
def pb5_country_26_50(
    country_gdp,
    country_hex,
    country_rank,
    mo,
    pb5_country_long,
):
    _alt = __import__("altair")
    _il = __import__("importlib")
    _psc = _il.reload(_il.import_module("pb_styles.pb1_stacked_chart"))
    _cb = _il.reload(_il.import_module("pb_styles.country_bands"))
    _BAND = 'r26_50'
    _label = dict((k, lab) for k, lab, *_ in _cb.BANDS)[_BAND]
    pb5_country_26_50 = _cb.render_band_cell(
        [
            (_cb.scope_frame(pb5_country_long, "export"), f"PB5 export - {_label}"),
            (_cb.scope_frame(pb5_country_long, "import"), f"PB5 import - {_label}"),
            (_cb.scope_frame(pb5_country_long, "surplus", "saldo"), f"PB5 saldo - {_label}"),
        ],
        rank_df=country_rank,
        band_key=_BAND,
        hex_by_code=country_hex,
        gdp=country_gdp,
        psc=_psc,
        alt=_alt,
        mo=mo,
        empty_msg=f"_No PB5 countries in {_label}._",
        width=260,
        height=440,
    )
    pb5_country_26_50
    return


@app.cell(hide_code=True)
def pb6_country_26_50(
    country_gdp,
    country_hex,
    country_rank,
    mo,
    pb5_country_long,
    pb6_country_long,
):
    _alt = __import__("altair")
    _il = __import__("importlib")
    _psc = _il.reload(_il.import_module("pb_styles.pb1_stacked_chart"))
    _cb = _il.reload(_il.import_module("pb_styles.country_bands"))
    _BAND = 'r26_50'
    _label = dict((k, lab) for k, lab, *_ in _cb.BANDS)[_BAND]
    pb6_country_26_50 = _cb.render_band_cell(
        [
            (_cb.scope_frame(pb6_country_long, "export"), f"PB6 export - {_label}"),
            (_cb.scope_frame(pb5_country_long, "import"), f"PB6 import CIF - {_label}"),
            (_cb.scope_frame(pb6_country_long, "import"), f"PB6 import FOB - {_label}"),
            (_cb.scope_frame(pb5_country_long, "surplus", "saldo"), f"PB6 saldo CIF - {_label}"),
            (_cb.scope_frame(pb6_country_long, "surplus", "saldo"), f"PB6 saldo FOB - {_label}"),
        ],
        rank_df=country_rank,
        band_key=_BAND,
        hex_by_code=country_hex,
        gdp=country_gdp,
        psc=_psc,
        alt=_alt,
        mo=mo,
        empty_msg=f"_No PB6 countries in {_label}._",
        width=200,
        height=440,
    )
    pb6_country_26_50
    return


@app.cell(hide_code=True)
def pb5_country_51p(
    country_gdp,
    country_hex,
    country_rank,
    mo,
    pb5_country_long,
):
    _alt = __import__("altair")
    _il = __import__("importlib")
    _psc = _il.reload(_il.import_module("pb_styles.pb1_stacked_chart"))
    _cb = _il.reload(_il.import_module("pb_styles.country_bands"))
    _BAND = 'r51p'
    _label = dict((k, lab) for k, lab, *_ in _cb.BANDS)[_BAND]
    pb5_country_51p = _cb.render_band_cell(
        [
            (_cb.scope_frame(pb5_country_long, "export"), f"PB5 export - {_label}"),
            (_cb.scope_frame(pb5_country_long, "import"), f"PB5 import - {_label}"),
            (_cb.scope_frame(pb5_country_long, "surplus", "saldo"), f"PB5 saldo - {_label}"),
        ],
        rank_df=country_rank,
        band_key=_BAND,
        hex_by_code=country_hex,
        gdp=country_gdp,
        psc=_psc,
        alt=_alt,
        mo=mo,
        empty_msg=f"_No PB5 countries in {_label}._",
        width=260,
        height=440,
    )
    pb5_country_51p
    return


@app.cell(hide_code=True)
def pb6_country_51p(
    country_gdp,
    country_hex,
    country_rank,
    mo,
    pb5_country_long,
    pb6_country_long,
):
    _alt = __import__("altair")
    _il = __import__("importlib")
    _psc = _il.reload(_il.import_module("pb_styles.pb1_stacked_chart"))
    _cb = _il.reload(_il.import_module("pb_styles.country_bands"))
    _BAND = 'r51p'
    _label = dict((k, lab) for k, lab, *_ in _cb.BANDS)[_BAND]
    pb6_country_51p = _cb.render_band_cell(
        [
            (_cb.scope_frame(pb6_country_long, "export"), f"PB6 export - {_label}"),
            (_cb.scope_frame(pb5_country_long, "import"), f"PB6 import CIF - {_label}"),
            (_cb.scope_frame(pb6_country_long, "import"), f"PB6 import FOB - {_label}"),
            (_cb.scope_frame(pb5_country_long, "surplus", "saldo"), f"PB6 saldo CIF - {_label}"),
            (_cb.scope_frame(pb6_country_long, "surplus", "saldo"), f"PB6 saldo FOB - {_label}"),
        ],
        rank_df=country_rank,
        band_key=_BAND,
        hex_by_code=country_hex,
        gdp=country_gdp,
        psc=_psc,
        alt=_alt,
        mo=mo,
        empty_msg=f"_No PB6 countries in {_label}._",
        width=200,
        height=440,
    )
    pb6_country_51p
    return


@app.cell(hide_code=True)
def pb5_country_chart(facts_in_range, pd):
    _il = __import__("importlib")
    _cb = _il.reload(_il.import_module("pb_styles.country_bands"))
    _pb5 = _cb.geo_frame(facts_in_range, "PB5")
    _idx = [
        c
        for c in (
            "hierarchy_level",
            "parent_category_code",
            "category_code",
            "category_name_primary",
        )
        if c in _pb5.columns
    ] or ["category_code", "category_name_primary"]


    def _scope_pivot(*names):
        frame = _cb.scope_frame(_pb5, *names)
        if frame.empty:
            return pd.DataFrame(), frame
        table = pd.pivot_table(
            frame,
            columns=["report_period_key"],
            index=_idx,
            values=["measure_value_signed"],
        )
        return table, frame


    pb5_country_export, _ = _scope_pivot("export")
    pb5_country_import, _ = _scope_pivot("import")
    pb5_country_surplus, _ = _scope_pivot("surplus", "saldo")
    return pb5_country_export, pb5_country_import, pb5_country_surplus


@app.cell(hide_code=True)
def pb6_country_chart(facts_in_range, pd):
    _il = __import__("importlib")
    _cb = _il.reload(_il.import_module("pb_styles.country_bands"))
    _pb6 = _cb.geo_frame(facts_in_range, "PB6")
    _idx = [
        c
        for c in (
            "hierarchy_level",
            "parent_category_code",
            "category_code",
            "category_name_primary",
        )
        if c in _pb6.columns
    ] or ["category_code", "category_name_primary"]


    def _scope_pivot(*names):
        frame = _cb.scope_frame(_pb6, *names)
        if frame.empty:
            return pd.DataFrame(), frame
        table = pd.pivot_table(
            frame,
            columns=["report_period_key"],
            index=_idx,
            values=["measure_value_signed"],
        )
        return table, frame


    pb6_country_export, _ = _scope_pivot("export")
    pb6_country_import, _ = _scope_pivot("import")
    pb6_country_surplus, _ = _scope_pivot("surplus", "saldo")
    return pb6_country_export, pb6_country_import, pb6_country_surplus


@app.cell(hide_code=True)
def pb5_country_export_tbl(mo, pb5_country_export):
    _hos = __import__("importlib").reload(
        __import__("pb_styles.hierarchy_outline", fromlist=["apply_hierarchy_outline_style"])
    )
    mo.md("### PB5 export by country")
    _hos.apply_hierarchy_outline_style(pb5_country_export)

    return


@app.cell(hide_code=True)
def pb5_country_import_tbl(mo, pb5_country_import):
    _hos = __import__("importlib").reload(
        __import__("pb_styles.hierarchy_outline", fromlist=["apply_hierarchy_outline_style"])
    )
    mo.md("### PB5 import by country")
    _hos.apply_hierarchy_outline_style(pb5_country_import)

    return


@app.cell(hide_code=True)
def pb5_country_surplus_tbl(mo, pb5_country_surplus):
    _hos = __import__("importlib").reload(
        __import__("pb_styles.hierarchy_outline", fromlist=["apply_hierarchy_outline_style"])
    )
    mo.md("### PB5 surplus by country")
    _hos.apply_hierarchy_outline_style(pb5_country_surplus)

    return


@app.cell(hide_code=True)
def pb6_country_export_tbl(mo, pb6_country_export):
    _hos = __import__("importlib").reload(
        __import__("pb_styles.hierarchy_outline", fromlist=["apply_hierarchy_outline_style"])
    )
    mo.md("### PB6 export by country")
    _hos.apply_hierarchy_outline_style(pb6_country_export)

    return


@app.cell(hide_code=True)
def pb6_country_import_tbl(mo, pb6_country_import):
    _hos = __import__("importlib").reload(
        __import__("pb_styles.hierarchy_outline", fromlist=["apply_hierarchy_outline_style"])
    )
    mo.md("### PB6 import by country")
    _hos.apply_hierarchy_outline_style(pb6_country_import)

    return


@app.cell(hide_code=True)
def pb6_country_surplus_tbl(mo, pb6_country_surplus):
    _hos = __import__("importlib").reload(
        __import__("pb_styles.hierarchy_outline", fromlist=["apply_hierarchy_outline_style"])
    )
    mo.md("### PB6 surplus by country")
    _hos.apply_hierarchy_outline_style(pb6_country_surplus)

    return


if __name__ == "__main__":
    app.run()
