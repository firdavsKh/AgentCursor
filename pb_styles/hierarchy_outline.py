"""Hierarchy outline table style.

- Numbers: two decimal places, space thousands separator (`1 234 567.89`)
- Outline: indent label text by `4 * hierarchy_level` spaces
- Preserves spaces via `white-space: pre` on the Styler
- Column widths (CSS):
  text: max(column name + 5px, 75th-percentile value length);
  numeric: max(column name + 5px, longest formatted value + 5px)
- Text overflow ellipsis; full value on hover only when truncated
- Delta columns: two decimal places (same number format as other numerics)
"""

from __future__ import annotations

import re
from typing import Iterable

import numpy as np
import pandas as pd

_PERIOD_RE = re.compile(r"(20\d{2}-Q[1-4])", re.IGNORECASE)

SPACES_PER_LEVEL = 4
COLUMN_WIDTH_PAD_PX = 5
TEXT_LENGTH_PERCENTILE = 75
_DISPLAY_NAMES = {
    "hierarchy_level": "Level",
    "parent_category_code": "Parent",
    "category_code": "Code",
    "category_name_primary": "Name",
    "category_label": "Name",
}
_META_COLS = frozenset(
    {
        "table_key",
        "table_code",
        "category_code",
        "category_member_key",
        "category_name_primary",
        "category_name_en",
        "category_label",
        "hierarchy_level",
        "parent_category_code",
    }
)


def indent_by_hierarchy(
    text: object,
    level: object,
    *,
    spaces_per_level: int = SPACES_PER_LEVEL,
) -> str:
    """Prefix *text* with ``spaces_per_level * hierarchy_level`` spaces."""
    try:
        n = int(level)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        n = 1
    if n < 1:
        n = 1
    return (" " * (spaces_per_level * n)) + str(text)


def format_percent_growth(value: object) -> str:
    """Format a growth-rate cell as ``12.34%`` (2 decimal places)."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    try:
        return f"{float(value):,.2f}%".replace(",", " ")
    except (TypeError, ValueError):
        return ""


def _period_key_from_col(col: object) -> str | None:
    match = _PERIOD_RE.search(str(col))
    return match.group(1) if match else None


def add_growth_rates(frame: pd.DataFrame) -> pd.DataFrame:
    """Append absolute and % growth using the two latest period value columns.

    % growth = (newer − older) / |older| × 100.
    """
    if frame is None or frame.empty:
        return frame

    period_cols: list[tuple[object, str]] = []
    for col in frame.columns:
        if col in _META_COLS:
            continue
        if not pd.api.types.is_numeric_dtype(frame[col]):
            continue
        key = _period_key_from_col(col)
        if key:
            period_cols.append((col, key))

    periods = sorted({p for _, p in period_cols})
    if len(periods) < 2:
        return frame

    older_p, newer_p = periods[-2], periods[-1]
    older_cols = [c for c, p in period_cols if p == older_p]
    newer_cols = [c for c, p in period_cols if p == newer_p]
    if not older_cols or not newer_cols:
        return frame

    older = (
        pd.to_numeric(frame[older_cols[0]], errors="coerce")
        if len(older_cols) == 1
        else pd.to_numeric(frame[older_cols].sum(axis=1), errors="coerce")
    )
    newer = (
        pd.to_numeric(frame[newer_cols[0]], errors="coerce")
        if len(newer_cols) == 1
        else pd.to_numeric(frame[newer_cols].sum(axis=1), errors="coerce")
    )
    abs_delta = pd.to_numeric(newer - older, errors="coerce")
    denom = older.abs().replace(0, np.nan)
    pct_delta = pd.to_numeric(abs_delta / denom * 100.0, errors="coerce")
    out = frame.copy()
    out["Δ abs"] = abs_delta.astype("float64")
    out["Δ %"] = pct_delta.astype("float64")
    return out


def format_number_space_thousands(value: object) -> str:
    """Format a numeric cell as ``1 234 567.89`` (space thousands, 2 decimals)."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    try:
        return f"{float(value):,.2f}".replace(",", " ")
    except (TypeError, ValueError):
        return ""


def _pick_label_column(columns: Iterable[object], label_col: str | None) -> str | None:
    if label_col is not None:
        return label_col
    for candidate in (
        "category_name_primary",
        "category_label",
        "category_member_key",
        "category_code",
    ):
        if candidate in columns:
            return candidate
    return None


def _display_cell_text(value: object, formatter) -> str:
    if formatter is not None:
        return str(formatter(value) or "")
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return str(value)


def _header_len(col: object) -> int:
    return max((len(part) for part in str(col).splitlines()), default=0)


def _content_lengths(frame: pd.DataFrame, col: object, formatter=None) -> list[int]:
    if col not in frame.columns or not len(frame):
        return []
    return [len(_display_cell_text(value, formatter)) for value in frame[col]]


def _is_percent_delta_column(col: object) -> bool:
    text = str(col).strip()
    if text.startswith("Δ %") or text == "%" or text.startswith("% |") or text.startswith("%|"):
        return True
    if isinstance(col, tuple) and col and str(col[0]).strip() in {"%", "Δ %"}:
        return True
    return False


def _is_abs_delta_column(col: object) -> bool:
    text = str(col).strip()
    if _is_percent_delta_column(col):
        return False
    if text.startswith("Δ") or text.startswith("Δ |") or text.startswith("Δ|"):
        return True
    if isinstance(col, tuple) and col and str(col[0]).strip() in {"Δ", "Δ abs"}:
        return True
    return False


def _p75_length(lengths: list[int]) -> int:
    if not lengths:
        return 0
    return int(np.percentile(np.asarray(lengths, dtype=float), TEXT_LENGTH_PERCENTILE))


def _fit_column_width(
    frame: pd.DataFrame,
    col: object,
    formatter=None,
    *,
    numeric: bool,
    pad_px: int = COLUMN_WIDTH_PAD_PX,
) -> tuple[str, int]:
    """Return ``(css_width, char_budget)``.

    Text: ``max(column name + 5px, 75th percentile of value lengths)``.
    Numeric: ``max(column name + 5px, max formatted value + 5px)``.
    ``char_budget`` is the character count used to decide ellipsis tooltips.
    """
    header = _header_len(col)
    lengths = _content_lengths(frame, col, formatter)
    if numeric:
        content_max = max(lengths) if lengths else 0
        n = max(header, content_max)
        return f"calc({n}ch + {pad_px}px)", n
    p75 = _p75_length(lengths)
    return f"max(calc({header}ch + {pad_px}px), {p75}ch)", max(header, p75)


def _text_columns(frame: pd.DataFrame, value_cols: list) -> list:
    value_set = set(value_cols)
    return [col for col in frame.columns if col not in value_set]


def _apply_fitted_column_widths(
    styler: pd.io.formats.style.Styler,
    frame: pd.DataFrame,
    formatters: dict,
    value_cols: list,
) -> pd.io.formats.style.Styler:
    value_set = set(value_cols)
    fitted = {
        col: _fit_column_width(
            frame,
            col,
            formatters.get(col),
            numeric=col in value_set,
        )
        for col in frame.columns
    }
    text_cols = _text_columns(frame, value_cols)
    styler = styler.set_table_styles(
        [
            {
                "selector": "",
                "props": [
                    ("table-layout", "fixed"),
                    ("width", "max-content"),
                    ("border-collapse", "collapse"),
                ],
            }
        ],
        overwrite=False,
    )
    column_styles: dict = {}
    for col, (css_width, _budget) in fitted.items():
        cell_props = [
            ("width", css_width),
            ("min-width", css_width),
            ("max-width", css_width),
            ("box-sizing", "border-box"),
            ("overflow", "hidden"),
            ("text-overflow", "ellipsis"),
            ("white-space", "nowrap" if col in value_set else "pre"),
        ]
        column_styles[col] = [
            {
                "selector": "th",
                "props": [
                    *cell_props,
                    ("white-space", "nowrap"),
                ],
            },
            {"selector": "td", "props": cell_props},
        ]
    styler = styler.set_table_styles(column_styles, overwrite=False)
    for col, (css_width, _budget) in fitted.items():
        props = {
            "width": css_width,
            "min-width": css_width,
            "max-width": css_width,
            "box-sizing": "border-box",
            "overflow": "hidden",
            "text-overflow": "ellipsis",
        }
        if col in text_cols:
            props["white-space"] = "pre"
        else:
            props["white-space"] = "nowrap"
        styler = styler.set_properties(subset=[col], **props)
    if text_cols:
        tips = pd.DataFrame(index=frame.index, columns=frame.columns, dtype=object)
        for col in text_cols:
            _css_width, budget = fitted[col]
            formatter = formatters.get(col)
            col_tips = []
            for value in frame[col]:
                text = _display_cell_text(value, formatter)
                if text and len(text) > budget:
                    col_tips.append(text.strip())
                else:
                    col_tips.append(None)
            tips[col] = col_tips
        if tips.notna().any().any():
            styler = styler.set_tooltips(tips.fillna("")).set_table_styles(
                [
                    {
                        "selector": ".pd-t:empty",
                        "props": [("display", "none"), ("visibility", "hidden")],
                    }
                ],
                overwrite=False,
            )
    return styler


def _value_columns(frame: pd.DataFrame, label_col: str | None) -> list:
    skip = set(_META_COLS) | set(_DISPLAY_NAMES) | set(_DISPLAY_NAMES.values())
    if label_col is not None:
        skip.add(label_col)
    cols: list = []
    for col in frame.columns:
        if col in skip:
            continue
        if _is_abs_delta_column(col) or _is_percent_delta_column(col):
            cols.append(col)
            continue
        series = frame[col]
        if pd.api.types.is_numeric_dtype(series):
            cols.append(col)
    return cols


def apply_hierarchy_outline_style(
    data: pd.DataFrame,
    *,
    hierarchy_col: str = "hierarchy_level",
    label_col: str | None = None,
    spaces_per_level: int = SPACES_PER_LEVEL,
) -> pd.io.formats.style.Styler:
    """Return a Styler with hierarchy outline indent + space-thousands numbers.

    Parameters
    ----------
    data:
        Pivot or flat table. Index levels are reset so ``hierarchy_level`` and
        label columns are available when present on the index.
    hierarchy_col:
        Column (or former index level) holding the hierarchy depth.
    label_col:
        Text column to indent. Defaults to the first known category label column.
    spaces_per_level:
        Spaces added per hierarchy level (default 4 → level 1 = 4 spaces).
    """
    if data is None or (isinstance(data, pd.DataFrame) and data.empty):
        return pd.DataFrame().style

    frame = data.copy()
    if not isinstance(frame.index, pd.RangeIndex) or frame.index.name is not None:
        frame = frame.reset_index()

    # Flatten MultiIndex columns from pivot_table (e.g. measure / period / bucket)
    if isinstance(frame.columns, pd.MultiIndex):
        frame.columns = [
            " | ".join(str(p) for p in tup if p not in (None, "", "measure_value_signed"))
            if isinstance(tup, tuple)
            else str(tup)
            for tup in frame.columns.to_list()
        ]

    label = _pick_label_column(frame.columns, label_col)
    if hierarchy_col in frame.columns and label is not None:
        frame[label] = [
            indent_by_hierarchy(text, lvl, spaces_per_level=spaces_per_level)
            for text, lvl in zip(frame[label], frame[hierarchy_col])
        ]

    frame = add_growth_rates(frame)
    rename = {src: dst for src, dst in _DISPLAY_NAMES.items() if src in frame.columns}
    if rename:
        frame = frame.rename(columns=rename)
        if label in rename:
            label = rename[label]
    return style_numeric_outline_frame(frame, label_col=label)


def style_numeric_outline_frame(
    frame: pd.DataFrame,
    *,
    label_col: str | None = None,
) -> pd.io.formats.style.Styler:
    """Apply space-thousands number format + pre whitespace (no re-indent)."""
    if frame is None or frame.empty:
        return pd.DataFrame().style

    frame = frame.copy()
    label = _pick_label_column(frame.columns, label_col)
    value_cols = _value_columns(frame, label)
    for col in value_cols:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    pct_cols = [c for c in value_cols if _is_percent_delta_column(c)]
    abs_cols = [c for c in value_cols if c not in pct_cols]
    formatters = {c: format_number_space_thousands for c in abs_cols}
    formatters.update({c: format_percent_growth for c in pct_cols})
    styler = frame.style.format(
        formatters,
        na_rep="",
    ).set_properties(
        **{
            "font-family": "ui-monospace, SFMono-Regular, Menlo, monospace",
        }
    )
    if value_cols:
        styler = styler.set_properties(subset=value_cols, **{"text-align": "right"})
    left_cols = [c for c in frame.columns if c not in value_cols]
    if left_cols:
        styler = styler.set_properties(subset=left_cols, **{"text-align": "left"})
    return _apply_fitted_column_widths(styler, frame, formatters, value_cols)


def filter_styled_table(
    styler: pd.io.formats.style.Styler,
    mask: pd.Series | list[bool],
) -> pd.io.formats.style.Styler:
    """Filter rows of an already-styled table and keep number formatting.

    Use this after ``apply_hierarchy_outline_style`` so outline indent is kept
    and the source/pivot frame is left unchanged.
    """
    frame = styler.data.loc[mask].copy().reset_index(drop=True)
    return style_numeric_outline_frame(frame)
