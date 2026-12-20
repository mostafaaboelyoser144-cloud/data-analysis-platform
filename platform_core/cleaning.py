"""Data cleaning operations.

Every function is pure: it receives a DataFrame and returns a NEW DataFrame
(plus a human readable log / summary). Nothing here depends on Streamlit.
"""
import re
import warnings

import numpy as np
import pandas as pd

from .utils import (
    DEFAULT_PLACEHOLDERS, is_numeric, is_text_like, looks_like_identifier, map_unique, normalise_key,
    numeric_success_rate, parse_number, smart_to_numeric, string_mask,
)

CANONICAL_UNIQUE_LIMIT = 5000
ID_SUFFIX_PATTERN = r"[\s_\-]*(?:dup|duplicate|copy)\d*$|\s*\(\d+\)$"


def text_columns(df):
    return [c for c in df.columns if is_text_like(df[c])]


def numeric_columns(df):
    return [c for c in df.columns if is_numeric(df[c])]


# --------------------------------------------------------------------------- missing values
def detect_missing(df):
    """Missing count and percentage per column (sorted, only columns with missing values listed first)."""
    counts = df.isna().sum()
    out = pd.DataFrame({
        "column": counts.index,
        "missing": counts.values,
        "missing_%": (counts.values / max(len(df), 1) * 100).round(2),
    })
    return out.sort_values(["missing", "column"], ascending=[False, True]).reset_index(drop=True)


def detect_placeholders(df, tokens=None, columns=None):
    """Count text cells equal to one of the placeholder tokens (e.g. 'Unknown', 'N/A')."""
    tokens = {normalise_key(t) for t in (tokens if tokens is not None else DEFAULT_PLACEHOLDERS)}
    rows = []
    for col in (columns if columns is not None else text_columns(df)):
        series = df[col].dropna()
        if series.empty:
            continue
        keys = map_unique(series, lambda v: normalise_key(v) if isinstance(v, str) else None)
        count = int(keys.isin(tokens).sum())
        if count:
            rows.append({"column": col, "placeholder_cells": count})
    return pd.DataFrame(rows, columns=["column", "placeholder_cells"])


def replace_placeholders(df, tokens=None, columns=None):
    """Replace placeholder text (case/space insensitive) with real missing values."""
    out = df.copy()
    token_set = {normalise_key(t) for t in (tokens if tokens is not None else DEFAULT_PLACEHOLDERS)}
    replaced = {}
    for col in (columns if columns is not None else text_columns(out)):
        series = out[col]
        mask = map_unique(series, lambda v: isinstance(v, str) and normalise_key(v) in token_set).fillna(False).astype(bool)
        if mask.any():
            out[col] = series.mask(mask, np.nan)
            replaced[col] = int(mask.sum())
    log = (f"Replaced {sum(replaced.values())} placeholder values with NaN in {len(replaced)} column(s)"
           if replaced else "No placeholder values found")
    return out, log, replaced


def handle_missing(df, numeric_strategy="median", categorical_strategy="mode", columns=None,
                   per_column=None, constant_numeric=0.0, constant_categorical="Unknown",
                   drop_rows_threshold=None, drop_cols_threshold=None, knn_neighbors=5):
    """Handle missing values with a strategy per column type (with optional per-column overrides).

    numeric strategies    : none, drop_rows, mean, median, mode, constant, ffill, bfill, interpolate, knn
    categorical strategies: none, drop_rows, mode, constant, ffill, bfill
    """
    out = df.copy()
    log, details = [], []
    per_column = per_column or {}

    if drop_cols_threshold is not None:
        pct = out.isna().mean() * 100
        to_drop = [c for c in out.columns if pct[c] > drop_cols_threshold]
        if to_drop:
            out = out.drop(columns=to_drop)
            log.append(f"Dropped {len(to_drop)} column(s) with more than {drop_cols_threshold}% missing: {', '.join(map(str, to_drop))}")

    targets = [c for c in (columns if columns is not None else out.columns) if c in out.columns]

    if drop_rows_threshold is not None and targets:
        share = out[targets].isna().mean(axis=1) * 100
        mask = share > drop_rows_threshold
        if mask.any():
            out = out.loc[~mask]
            log.append(f"Dropped {int(mask.sum())} row(s) with more than {drop_rows_threshold}% missing values")
        targets = [c for c in targets if c in out.columns]

    knn_columns = []
    for col in targets:
        if not out[col].isna().any():
            continue
        numeric = is_numeric(out[col])
        strategy = per_column.get(col, numeric_strategy if numeric else categorical_strategy)
        before = int(out[col].isna().sum())
        value_used = ""
        if strategy == "none":
            continue
        if strategy == "drop_rows":
            out = out.loc[out[col].notna()]
            log.append(f"[{col}] dropped {before} row(s) with missing values")
            details.append({"column": col, "strategy": strategy, "cells_handled": before, "value": ""})
            continue
        if strategy == "knn" and numeric:
            knn_columns.append(col)
            continue
        if strategy in ("mean", "median") and numeric:
            value_used = out[col].mean() if strategy == "mean" else out[col].median()
            out[col] = out[col].fillna(value_used)
        elif strategy == "mode":
            modes = out[col].mode(dropna=True)
            if modes.empty:
                continue
            value_used = modes.iloc[0]
            out[col] = out[col].fillna(value_used)
        elif strategy == "constant":
            value_used = constant_numeric if numeric else constant_categorical
            out[col] = out[col].fillna(value_used)
        elif strategy == "ffill":
            out[col] = out[col].ffill()
        elif strategy == "bfill":
            out[col] = out[col].bfill()
        elif strategy == "interpolate" and numeric:
            out[col] = out[col].interpolate(limit_direction="both")
        else:
            log.append(f"[{col}] strategy '{strategy}' is not valid for this column type - skipped")
            continue
        handled = before - int(out[col].isna().sum())
        details.append({"column": col, "strategy": strategy, "cells_handled": handled, "value": value_used})
        log.append(f"[{col}] filled {handled} value(s) using {strategy}" + (f" ({value_used})" if value_used != "" else ""))

    if knn_columns:
        if len(out) > 30000:
            for col in knn_columns:
                value_used = out[col].median()
                before = int(out[col].isna().sum())
                out[col] = out[col].fillna(value_used)
                details.append({"column": col, "strategy": "median (knn skipped: >30,000 rows)", "cells_handled": before, "value": value_used})
            log.append("KNN imputation is limited to 30,000 rows - median was used instead")
        else:
            from sklearn.impute import KNNImputer
            numeric_all = [c for c in numeric_columns(out) if not out[c].isna().all()]
            filled = KNNImputer(n_neighbors=knn_neighbors).fit_transform(out[numeric_all])
            filled = pd.DataFrame(filled, columns=numeric_all, index=out.index)
            for col in knn_columns:
                before = int(out[col].isna().sum())
                out[col] = filled[col]
                details.append({"column": col, "strategy": "knn", "cells_handled": before, "value": f"k={knn_neighbors}"})
                log.append(f"[{col}] filled {before} value(s) using KNN (k={knn_neighbors})")

    out = out.reset_index(drop=True)
    summary = pd.DataFrame(details, columns=["column", "strategy", "cells_handled", "value"])
    if summary["value"].map(lambda v: not isinstance(v, str)).any():
        summary["value"] = summary["value"].astype(str)
    if not log:
        log.append("No missing values were handled")
    return out, log, summary


# --------------------------------------------------------------------------- text formatting
def _canonical_map(series):
    """Map every spelling of a value (case / spaces) to its most frequent spelling."""
    strings = series[string_mask(series)]
    stripped = strings.str.strip().str.replace(r"\s+", " ", regex=True)
    counts = stripped.value_counts()
    table = pd.DataFrame({"value": counts.index, "count": counts.values})
    table["key"] = table["value"].str.lower()
    best = table.loc[table.groupby("key")["count"].idxmax()].set_index("key")["value"]
    return stripped, best


def detect_text_inconsistencies(df, columns=None):
    """Columns where the same value is written with different case or extra spaces."""
    rows = []
    for col in (columns if columns is not None else text_columns(df)):
        series = df[col]
        strings = series[string_mask(series)]
        if strings.empty or strings.nunique() > CANONICAL_UNIQUE_LIMIT:
            continue
        stripped, best = _canonical_map(series)
        canonical = stripped.str.lower().map(best)
        differs = (strings != canonical.reindex(strings.index))
        count = int(differs.sum())
        if count:
            examples = strings[differs].drop_duplicates().head(3).map(repr).tolist()
            rows.append({"column": col, "inconsistent_cells": count, "examples": ", ".join(examples)})
    return pd.DataFrame(rows, columns=["column", "inconsistent_cells", "examples"])


def standardize_text(df, columns=None, mode="canonical"):
    """Fix extra spaces and inconsistent case.

    mode: canonical (keep the most frequent spelling) | lower | upper | title | strip
    """
    out = df.copy()
    changed = {}
    for col in (columns if columns is not None else text_columns(out)):
        series = out[col]
        is_str = string_mask(series)
        if not is_str.any():
            continue
        original = series.copy()
        stripped = series.where(~is_str, series.str.strip().str.replace(r"\s+", " ", regex=True))
        if mode == "canonical":
            if series.dropna().nunique() <= CANONICAL_UNIQUE_LIMIT:
                _, best = _canonical_map(series)
                keys = stripped.where(is_str).str.lower()
                mapped = keys.map(best)
                stripped = stripped.where(~is_str, mapped.where(mapped.notna(), stripped))
        elif mode == "lower":
            stripped = stripped.where(~is_str, stripped.str.lower())
        elif mode == "upper":
            stripped = stripped.where(~is_str, stripped.str.upper())
        elif mode == "title":
            stripped = stripped.where(~is_str, stripped.str.title())
        out[col] = stripped
        n = int((original.astype(object).fillna("<NA>") != stripped.astype(object).fillna("<NA>")).sum())
        if n:
            changed[col] = n
    log = (f"Standardised text formatting: {sum(changed.values())} cell(s) fixed in {len(changed)} column(s)"
           if changed else "Text formatting is already consistent")
    return out, log, changed


# --------------------------------------------------------------------------- data types
def detect_mixed_types(df):
    """Text columns that mix numbers and words (e.g. 'unknown' inside a numeric column)."""
    rows = []
    for col in text_columns(df):
        series = df[col].dropna()
        if len(series) == 0:
            continue
        is_num = map_unique(series, lambda v: not np.isnan(parse_number(v))).astype(bool)
        n_num = int(is_num.sum())
        n_text = len(series) - n_num
        if n_num == 0 or n_text == 0:
            continue
        minority_is_numeric = n_num < n_text
        minority = series[is_num] if minority_is_numeric else series[~is_num]
        rows.append({
            "column": col,
            "main_type": "text" if minority_is_numeric else "numeric",
            "minority_values": min(n_num, n_text),
            "examples": ", ".join(map(repr, minority.astype(str).str.strip().drop_duplicates().head(4).tolist())),
        })
    return pd.DataFrame(rows, columns=["column", "main_type", "minority_values", "examples"])


def suggest_conversions(df, threshold=0.9):
    """Text columns that look numeric or datetime and could be converted."""
    suggestions = []
    for col in text_columns(df):
        series = df[col].dropna()
        if series.empty or looks_like_identifier(df[col], col):
            continue
        rate = numeric_success_rate(df[col])
        if rate >= threshold:
            suggestions.append({"column": col, "suggested_type": "numeric", "match_%": round(rate * 100, 2)})
            continue
        sample = series.astype(str).head(2000)
        if sample.str.contains(r"\d").mean() > 0.9 and sample.str.contains(r"[-/:]").mean() > 0.9:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                parsed = pd.to_datetime(sample, errors="coerce")
            if parsed.notna().mean() >= threshold:
                suggestions.append({"column": col, "suggested_type": "datetime", "match_%": round(parsed.notna().mean() * 100, 2)})
    return pd.DataFrame(suggestions, columns=["column", "suggested_type", "match_%"])


def convert_columns(df, conversions):
    """conversions: {column: target} with target in numeric|integer|float|text|category|datetime|boolean."""
    out = df.copy()
    log = []
    for col, target in conversions.items():
        if col not in out.columns or target in (None, "", "keep"):
            continue
        before_missing = int(out[col].isna().sum())
        try:
            if target in ("numeric", "float", "integer"):
                converted = smart_to_numeric(out[col])
                if target == "integer":
                    converted = converted.round().astype("Int64")
                out[col] = converted
            elif target == "text":
                out[col] = out[col].astype(object).where(out[col].isna(), out[col].astype(str))
            elif target == "category":
                out[col] = out[col].astype("category")
            elif target == "datetime":
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    out[col] = pd.to_datetime(out[col], errors="coerce")
            elif target == "boolean":
                lookup = {"true": True, "yes": True, "y": True, "1": True, "false": False, "no": False, "n": False, "0": False}
                out[col] = out[col].map(lambda v: lookup.get(normalise_key(v)) if pd.notna(v) else np.nan)
            else:
                log.append(f"[{col}] unknown target type '{target}' - skipped")
                continue
        except Exception as exc:
            log.append(f"[{col}] conversion to {target} failed: {exc}")
            continue
        created = int(out[col].isna().sum()) - before_missing
        log.append(f"[{col}] converted to {target}" + (f" ({created} value(s) could not be converted -> NaN)" if created > 0 else ""))
    return out, log or ["No conversions applied"]


# --------------------------------------------------------------------------- duplicates
def detect_duplicates(df, subset=None, keep="first"):
    """Number and share of duplicated rows (exact, or by a subset of columns)."""
    mask = df.duplicated(subset=subset, keep=keep)
    return {"count": int(mask.sum()), "pct": round(float(mask.mean() * 100), 3), "mask": mask}


def remove_duplicates(df, subset=None, keep="first"):
    mask = df.duplicated(subset=subset, keep=keep)
    out = df.loc[~mask].reset_index(drop=True)
    scope = "exact" if not subset else f"by {', '.join(map(str, subset))}"
    return out, f"Removed {int(mask.sum())} duplicate row(s) ({scope})", int(mask.sum())


def detect_id_duplicates(df, id_column, pattern=ID_SUFFIX_PATTERN):
    """Rows whose ID is only a copy of another ID with a suffix such as '_DUP' or '(1)'."""
    raw = df[id_column].astype(str).str.strip()
    normalised = raw.str.replace(pattern, "", regex=True, flags=re.IGNORECASE)
    suffixed = raw != normalised
    order = pd.DataFrame({"norm": normalised, "suffixed": suffixed}).sort_values("suffixed", kind="stable")
    duplicate_sorted = order["norm"].duplicated(keep="first")
    mask = duplicate_sorted.reindex(df.index).fillna(False).astype(bool)
    return mask


def detect_near_duplicates(df, ignore_columns, min_filled_fraction=0.5):
    """Rows identical to an earlier row in every column except `ignore_columns`.

    Rows that are almost empty are skipped (they are naturally similar), so only real copies are reported.
    """
    subset = [c for c in df.columns if c not in set(ignore_columns)]
    if not subset:
        return pd.Series(False, index=df.index)
    filled = df[subset].notna().mean(axis=1) >= min_filled_fraction
    mask = pd.Series(False, index=df.index)
    mask.loc[filled] = df.loc[filled].duplicated(subset=subset, keep="first")
    return mask


# --------------------------------------------------------------------------- outliers & ranges
def iqr_bounds(series, k=1.5):
    values = series.dropna()
    q1, q3 = values.quantile(0.25), values.quantile(0.75)
    iqr = q3 - q1
    return q1, q3, iqr, q1 - k * iqr, q3 + k * iqr


def detect_outliers(df, columns=None, k=1.5):
    """IQR method: values below Q1-k*IQR or above Q3+k*IQR."""
    rows = []
    for col in (columns if columns is not None else numeric_columns(df)):
        series = df[col].dropna()
        if series.empty:
            continue
        q1, q3, iqr, lower, upper = iqr_bounds(series, k)
        count = int(((series < lower) | (series > upper)).sum())
        rows.append({
            "column": col, "Q1": q1, "Q3": q3, "IQR": iqr, "lower_bound": lower, "upper_bound": upper,
            "outliers": count, "outlier_%": round(count / len(series) * 100, 2),
            "min": series.min(), "max": series.max(),
        })
    return pd.DataFrame(rows, columns=["column", "Q1", "Q3", "IQR", "lower_bound", "upper_bound", "outliers", "outlier_%", "min", "max"])


def handle_outliers(df, columns, action="cap", k=1.5):
    """action: remove (drop rows) | cap (clip to the IQR bounds) | nan (set to missing)."""
    out = df.copy()
    total = 0
    remove_mask = pd.Series(False, index=out.index)
    for col in columns:
        if col not in out.columns or not is_numeric(out[col]):
            continue
        _, _, _, lower, upper = iqr_bounds(out[col], k)
        mask = (out[col] < lower) | (out[col] > upper)
        count = int(mask.sum())
        total += count
        if action == "cap":
            out[col] = out[col].clip(lower, upper)
        elif action == "nan":
            out[col] = out[col].mask(mask, np.nan)
        elif action == "remove":
            remove_mask |= mask.fillna(False)
    if action == "remove":
        total = int(remove_mask.sum())
        out = out.loc[~remove_mask]
    verb = {"cap": "capped", "nan": "set to NaN", "remove": "rows removed"}.get(action, action)
    return out.reset_index(drop=True), f"IQR outliers ({verb}): {total} in {len(columns)} column(s), k={k}", total


def apply_range_rules(df, rules):
    """rules: {column: (min or None, max or None)}. Values outside the range become NaN."""
    out = df.copy()
    counts = {}
    for col, (low, high) in rules.items():
        if col not in out.columns:
            continue
        values = smart_to_numeric(out[col]) if not is_numeric(out[col]) else out[col]
        mask = pd.Series(False, index=out.index)
        if low is not None:
            mask |= values < low
        if high is not None:
            mask |= values > high
        mask = mask.fillna(False)
        out[col] = values.mask(mask, np.nan)
        counts[col] = int(mask.sum())
    log = f"Range rules: {sum(counts.values())} invalid value(s) set to NaN in {sum(1 for v in counts.values() if v)} column(s)"
    return out, log, counts


def restrict_to_allowed(df, column, allowed):
    """Values of a categorical column that are not in `allowed` become NaN."""
    out = df.copy()
    allowed = set(allowed)
    mask = out[column].notna() & ~out[column].isin(allowed)
    out[column] = out[column].mask(mask, np.nan)
    return out, f"[{column}] {int(mask.sum())} value(s) outside the allowed list set to NaN", int(mask.sum())


# --------------------------------------------------------------------------- one-click recipe
def auto_clean(df, placeholders=None, remove_duplicate_rows=True, convert_numeric=True):
    """Safe default cleaning: text formatting, placeholders -> NaN, numeric / date-like text -> numbers / dates, exact duplicates."""
    out = df.copy()
    log = []
    out, message, _ = standardize_text(out)
    log.append(message)
    out, message, _ = replace_placeholders(out, tokens=placeholders)
    log.append(message)
    if convert_numeric:
        suggestions = suggest_conversions(out)
        if not suggestions.empty:
            out, messages = convert_columns(out, dict(zip(suggestions["column"], suggestions["suggested_type"])))
            log.extend(messages)
    if remove_duplicate_rows:
        out, message, _ = remove_duplicates(out)
        log.append(message)
    return out, log
