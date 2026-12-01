"""Tableau-style color schema for PB charts (loaded from color_schema.json)."""

from __future__ import annotations

import json
from pathlib import Path

SCHEMA_PATH = Path(__file__).with_name("color_schema.json")

with SCHEMA_PATH.open(encoding="utf-8") as _fh:
    COLOR_SCHEMA: list[dict[str, object]] = json.load(_fh)

HEX_BY_INDEX: dict[int, str] = {int(row["index"]): str(row["hex"]) for row in COLOR_SCHEMA}
HEX_BY_NAME: dict[str, str] = {str(row["name"]): str(row["hex"]) for row in COLOR_SCHEMA}
PALETTE: list[str] = [str(row["hex"]) for row in COLOR_SCHEMA]


def hex_for(name_or_index: str | int, default: str = "#79706E") -> str:
    """Look up a schema color by display name or 1-based index."""
    if isinstance(name_or_index, int):
        return HEX_BY_INDEX.get(name_or_index, default)
    return HEX_BY_NAME.get(str(name_or_index), default)


# Distinct hues (no paired light/dark of the same family next to each other).
# IV. Net errors and omissions is Red.
CODE_COLOR_NAMES: dict[str, str] = {
    "I.": "Blue",
    "II.": "Orange",
    "III.": "Magenta",
    "IV.": "Red",
    "V.": "Purple",
    "VI.": "Dark Gray",
    "1.": "Light Blue",
    "2.": "Yellow",
    "3.": "Light Orange",
    "4.": "Green",
    "5.": "Teal",
    "6.": "Yellow-Brown",
    "7.": "Brown",
    "1.export": "Light Green",
    "1.import": "Pink",
    "1.1.": "Yellow",
    "1.2.": "Light Teal",
    "1.1.export (FOB)": "Light Green",
    "1.1.import (FOB)": "Pink",
    "1.2.3.1.": "Green",
    "1.2.3.2.": "Light Orange",
}

BOP_CODE_COLOR_NAMES = {k: v for k, v in CODE_COLOR_NAMES.items() if k in {"I.", "II.", "III.", "IV.", "V.", "VI."}}

BOP_CODE_COLORS: dict[str, str] = {
    code: hex_for(name) for code, name in CODE_COLOR_NAMES.items()
}

_FALLBACK_PALETTE = [hex_for(n) for n in (
    "Light Green",
    "Light Teal",
    "Pink",
    "Light Gray",
    "Light Pink",
    "Light Purple",
    "Light Brown",
)]


def hex_map_by_rank(codes: list[str]) -> dict[str, str]:
    """Stable color per code, assigned in rank order from the schema palette."""
    if not PALETTE:
        return {str(c): "#79706E" for c in codes}
    seen: dict[str, str] = {}
    out: dict[str, str] = {}
    i = 0
    for code in codes:
        key = str(code)
        if key in seen:
            out[key] = seen[key]
            continue
        hex_ = PALETTE[i % len(PALETTE)]
        seen[key] = hex_
        out[key] = hex_
        i += 1
    return out


def hex_for_code(code: object, default: str = "#79706E") -> str:
    """Stable unique color for a category_code."""
    key = str(code or "").strip()
    if key in CODE_COLOR_NAMES:
        return hex_for(CODE_COLOR_NAMES[key], default)
    assigned = {hex_for(n) for n in CODE_COLOR_NAMES.values()}
    unused = [h for h in _FALLBACK_PALETTE + PALETTE if h not in assigned]
    if not unused:
        return default
    return unused[sum(ord(ch) for ch in key) % len(unused)]


def color_scale_spec(*frames: object) -> tuple[list[str], list[str]]:
    """Name domain + hex range, unioned across frames, keyed by category_code."""
    import pandas as pd

    parts: list[pd.DataFrame] = []
    for frame in frames:
        if frame is None or getattr(frame, "empty", True):
            continue
        cols = [c for c in ("category_code", "category_name_primary") if c in frame.columns]
        if len(cols) < 2:
            continue
        parts.append(frame[cols].drop_duplicates("category_code"))
    if not parts:
        return [], []
    rows = pd.concat(parts, ignore_index=True).drop_duplicates("category_code")
    rank = {c: i for i, c in enumerate(list(CODE_COLOR_NAMES))}
    rows["_rank"] = rows["category_code"].astype(str).map(lambda c: rank.get(c, 100 + len(c)))
    rows = rows.sort_values("_rank")
    domain = rows["category_name_primary"].astype(str).str.strip().tolist()
    ranges = [hex_for_code(c) for c in rows["category_code"].astype(str).tolist()]
    return domain, ranges
