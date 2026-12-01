"""Quarter-over-quarter (same quarter, previous vs current year) period keys."""

from __future__ import annotations

import re

import pandas as pd

_PERIOD_RE = re.compile(r"^(\d{4})-Q([1-4])$")


def parse_period(key: object) -> tuple[int, int, str] | None:
    text = str(key or "").strip()
    m = _PERIOD_RE.match(text)
    if not m:
        return None
    return int(m.group(1)), int(m.group(2)), text


def sort_period_keys(keys) -> list[str]:
    parsed = [p for k in keys if (p := parse_period(k))]
    parsed.sort()
    known = {p[2] for p in parsed}
    extras = [str(k).strip() for k in keys if str(k).strip() not in known]
    return [p[2] for p in parsed] + extras


def chart_period_keys(selected_keys) -> list[str]:
    """Keep at most the latest quarter and the same quarter a year earlier.

    One selected period is unchanged. More than one: charts use YoY same
    quarter (last two of the latest quarter's series among the selection).
    """
    keys = [str(k).strip() for k in selected_keys if str(k).strip()]
    parsed = [p for k in keys if (p := parse_period(k))]
    if len(parsed) <= 1:
        return sort_period_keys(keys)
    parsed.sort()
    latest = parsed[-1]
    same_q = [p for p in parsed if p[1] == latest[1]]
    same_q.sort()
    if len(same_q) >= 2:
        return [p[2] for p in same_q[-2:]]
    return [latest[2]]


def restrict_periods(
    frame: pd.DataFrame,
    keys,
    *,
    col: str | None = None,
) -> pd.DataFrame:
    if keys is None:
        return frame
    if frame is None or getattr(frame, "empty", True):
        return frame
    wanted = {str(k).strip() for k in keys}
    if not wanted:
        return frame
    use = col
    if use is None or use not in frame.columns:
        use = (
            "report_period_key"
            if "report_period_key" in frame.columns
            else "publication_period_key"
        )
    if use not in frame.columns:
        return frame
    return frame[frame[use].astype(str).isin(wanted)].copy()
