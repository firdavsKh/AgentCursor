"""YoY absolute and percentage growth columns for PB period pivots."""

from __future__ import annotations

import re
from typing import Hashable

import pandas as pd

_PERIOD_RE = re.compile(r"^(\d{4})-Q([1-4])$")


def lag_period_key(key: object) -> str | None:
    """Return the same quarter one year earlier, or None if not ``YYYY-Qn``."""
    m = _PERIOD_RE.match(str(key).strip())
    if not m:
        return None
    return f"{int(m.group(1)) - 1}-Q{m.group(2)}"


def _period_sort_key(value: object) -> tuple:
    m = _PERIOD_RE.match(str(value).strip())
    if not m:
        return (0, 0, str(value))
    return (int(m.group(1)), int(m.group(2)), str(value))


def _period_from_column(col: Hashable) -> object:
    if isinstance(col, tuple):
        return col[-1]
    return col


def _with_metric(col: Hashable, metric: str) -> Hashable:
    if isinstance(col, tuple):
        return (metric, *col[1:]) if len(col) > 1 else (metric, col[0])
    return (metric, col)


def add_yoy_growth(pivot: pd.DataFrame) -> pd.DataFrame:
    """Append YoY absolute (``abs_growth``) and percentage (``pct_growth``) columns.

    For every value column whose period ``P`` has a same-quarter lag ``P-1y``
    already present, adds:

    - ``Δ`` = value(P) − value(P−1y)
    - ``%`` = Δ / value(P−1y) × 100  (NaN when base is 0/NA)
    """
    if pivot is None or pivot.empty:
        return pivot

    out = pivot.copy()
    value_cols = list(out.columns)
    period_to_col = {_period_from_column(c): c for c in value_cols}

    growth_cols: list[tuple[Hashable, pd.Series]] = []
    for period in sorted(period_to_col, key=_period_sort_key):
        lag = lag_period_key(period)
        if lag is None or lag not in period_to_col:
            continue
        cur = out[period_to_col[period]]
        base = out[period_to_col[lag]]
        abs_growth = cur - base
        pct_growth = abs_growth / base.replace(0, pd.NA) * 100
        growth_cols.append((_with_metric(period_to_col[period], "Δ"), abs_growth))
        growth_cols.append((_with_metric(period_to_col[period], "%"), pct_growth))

    if not growth_cols:
        return out

    growth_frame = pd.DataFrame({name: series for name, series in growth_cols}, index=out.index)
    if isinstance(out.columns, pd.MultiIndex):
        growth_frame.columns = pd.MultiIndex.from_tuples(
            [c if isinstance(c, tuple) else (c,) for c in growth_frame.columns],
            names=out.columns.names,
        )
    return pd.concat([out, growth_frame], axis=1)
