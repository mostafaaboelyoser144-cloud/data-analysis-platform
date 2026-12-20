"""Advanced interactive filtering (bonus): range filters for numbers, value filters for categories."""
import pandas as pd

from .utils import is_numeric


def apply_filters(df, filters):
    """filters: list of dicts
         {"column": c, "type": "range",  "min": a, "max": b}   numeric / datetime range
         {"column": c, "type": "values", "values": [...]}       categorical selection
         {"column": c, "type": "text",   "contains": "abc"}     case-insensitive text search
    Rows with a missing value in a filtered column are removed only when the filter is active.
    """
    mask = pd.Series(True, index=df.index)
    for rule in filters or []:
        col = rule.get("column")
        if col not in df.columns:
            continue
        kind = rule.get("type")
        if kind == "range":
            low, high = rule.get("min"), rule.get("max")
            if low is not None:
                mask &= df[col] >= low
            if high is not None:
                mask &= df[col] <= high
        elif kind == "values":
            values = rule.get("values")
            if values:
                mask &= df[col].isin(values)
        elif kind == "text":
            needle = (rule.get("contains") or "").strip()
            if needle:
                mask &= df[col].astype(str).str.contains(needle, case=False, regex=False, na=False)
    return df.loc[mask.fillna(False)]


def describe_filters(filters):
    parts = []
    for rule in filters or []:
        if rule.get("type") == "range":
            parts.append(f"{rule['column']} in [{rule.get('min')}, {rule.get('max')}]")
        elif rule.get("type") == "values" and rule.get("values"):
            parts.append(f"{rule['column']} in {len(rule['values'])} selected value(s)")
        elif rule.get("type") == "text" and (rule.get("contains") or "").strip():
            parts.append(f"{rule['column']} contains '{rule['contains']}'")
    return parts
