"""Tajikistan GDP helpers for BoP %-gdp charts."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

DEFAULT_GDP_PATHS = (
    Path("prepared_model") / "fact_gdp_long.csv",
    Path("input_files") / "macro" / "TJ_GDP_USD_Q.csv",
)


def load_gdp_fact(
    path: str | Path | None = None,
    *,
    repo_root: str | Path | None = None,
) -> pd.DataFrame:
    """Load quarterly GDP fact table (thousands USD in ``measure_value``)."""
    candidates: list[Path] = []
    if path is not None:
        candidates.append(Path(path))
    root = Path(repo_root) if repo_root is not None else Path.cwd()
    candidates.extend(root / p for p in DEFAULT_GDP_PATHS)

    for candidate in candidates:
        if candidate.exists():
            df = pd.read_csv(candidate)
            if "measure_value" in df.columns:
                df["measure_value"] = pd.to_numeric(df["measure_value"], errors="coerce")
            if "report_period_key" in df.columns:
                df["report_period_key"] = df["report_period_key"].astype(str)
            return df
    return pd.DataFrame(
        columns=[
            "report_period_key",
            "measure_value",
            "measure_value_usd_mn",
            "is_provisional",
            "source",
        ]
    )


def gdp_by_period(gdp_fact: pd.DataFrame) -> dict[str, float]:
    """Map ``report_period_key`` → GDP ``measure_value`` (thousands USD)."""
    if gdp_fact is None or gdp_fact.empty or "report_period_key" not in gdp_fact.columns:
        return {}
    out: dict[str, float] = {}
    for row in gdp_fact.itertuples(index=False):
        key = str(getattr(row, "report_period_key"))
        val = getattr(row, "measure_value", None)
        try:
            out[key] = float(val)
        except (TypeError, ValueError):
            continue
    return out


def period_for_bucket(report_period_key: str, period_bucket: str) -> str:
    """Resolve which GDP period applies for a PB period_bucket column.

    - ``current_year`` → same ``report_period_key``
    - ``previous_year`` → same quarter, prior calendar year
    """
    key = str(report_period_key).strip()
    bucket = str(period_bucket).strip()
    if bucket != "previous_year":
        return key
    if len(key) >= 6 and key[4] == "-" and key[5] == "Q":
        try:
            year = int(key[:4])
            return f"{year - 1}{key[4:]}"
        except ValueError:
            return key
    return key


def attach_pct_gdp(
    df: pd.DataFrame,
    gdp_fact: pd.DataFrame,
    *,
    value_col: str = "measure_value_signed",
    report_col: str = "report_period_key",
    bucket_col: str | None = "period_bucket",
    out_col: str = "indicator_%-gdp",
) -> pd.DataFrame:
    """Add ``indicator_%-gdp`` = value / GDP * 100 (same thousands-USD scale)."""
    out = df.copy()
    lookup = gdp_by_period(gdp_fact)
    if not lookup or value_col not in out.columns or report_col not in out.columns:
        out[out_col] = pd.NA
        out["gdp_measure_value"] = pd.NA
        return out

    # ``report_period_key`` is the economic period (previous-period rows are
    # already lagged in fact processing), so join GDP on that key directly.
    gdp_keys = out[report_col].astype(str).tolist()

    out["gdp_measure_value"] = [lookup.get(k) for k in gdp_keys]
    vals = pd.to_numeric(out[value_col], errors="coerce")
    gdp = pd.to_numeric(out["gdp_measure_value"], errors="coerce")
    out[out_col] = vals / gdp.replace(0, pd.NA) * 100.0
    return out
