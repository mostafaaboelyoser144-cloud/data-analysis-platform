"""Configurable preprocessing: missing data, Label / One-Hot encoding, StandardScaler / MinMaxScaler."""
import numpy as np
import pandas as pd
from sklearn.preprocessing import LabelEncoder, MinMaxScaler, StandardScaler

from . import cleaning
from .utils import is_numeric

HIGH_CARDINALITY_WARNING = 50


def label_encode(df, columns, keep_missing=True):
    """Label Encoding: every category becomes an integer (alphabetical order).

    Missing values stay NaN (keep_missing=True) or become -1.
    """
    out = df.copy()
    mappings = {}
    for col in columns:
        non_null = out[col].dropna()
        if non_null.empty:
            continue
        encoder = LabelEncoder().fit(non_null.astype(str))
        lookup = {cls: i for i, cls in enumerate(encoder.classes_)}
        encoded = out[col].map(lambda v: lookup.get(str(v), np.nan) if pd.notna(v) else np.nan)
        if not keep_missing:
            encoded = encoded.fillna(-1).astype(int)
        elif encoded.notna().all():
            encoded = encoded.astype(int)
        out[col] = encoded
        mappings[col] = lookup
    table = pd.DataFrame(
        [{"column": c, "category": k, "code": v} for c, m in mappings.items() for k, v in m.items()],
        columns=["column", "category", "code"],
    )
    return out, f"Label encoded {len(mappings)} column(s)", table


def one_hot_encode(df, columns, drop_first=False, max_categories=None, dummy_na=False, prefix_sep="_"):
    """One-Hot Encoding. With max_categories the rarest categories are grouped as 'Other'."""
    out = df.copy()
    created = []
    for col in columns:
        series = out[col]
        if max_categories:
            keep = series.value_counts().head(max_categories).index
            series = series.where(series.isin(keep) | series.isna(), "Other")
        dummies = pd.get_dummies(series, prefix=col, prefix_sep=prefix_sep, drop_first=drop_first, dummy_na=dummy_na, dtype=int)
        position = out.columns.get_loc(col)
        out = out.drop(columns=col)
        for offset, name in enumerate(dummies.columns):
            out.insert(position + offset, name, dummies[name].values)
        created.extend(dummies.columns.tolist())
    return out, f"One-Hot encoded {len(columns)} column(s) into {len(created)} new column(s)", created


def multi_hot_encode(df, column, separator=";", top_n=15, prefix=None, drop_original=True):
    """One-Hot encoding for multi-select columns such as 'Python;SQL;Go' (top_n most common choices)."""
    out = df.copy()
    series = out[column].fillna("").astype(str)
    exploded = series.str.split(separator).explode().str.strip()
    top = exploded[exploded != ""].value_counts().head(top_n).index
    prefix = prefix or column
    for choice in top:
        out[f"{prefix}_{choice}"] = series.map(lambda v: int(choice in [p.strip() for p in v.split(separator)])).astype(int)
    if drop_original:
        out = out.drop(columns=column)
    return out, f"Multi-hot encoded '{column}' into {len(top)} column(s)", list(top)


def scale(df, columns, method="standard", feature_range=(0, 1)):
    """StandardScaler (mean 0, std 1) or MinMaxScaler (range). NaN values are kept as NaN."""
    columns = [c for c in columns if c in df.columns]
    bad = [c for c in columns if not is_numeric(df[c])]
    if bad:
        raise ValueError(f"These columns are not numeric and cannot be scaled: {', '.join(map(str, bad))}")
    if not columns:
        raise ValueError("Select at least one numeric column to scale.")
    out = df.copy()
    scaler = StandardScaler() if method == "standard" else MinMaxScaler(feature_range=feature_range)
    out[columns] = scaler.fit_transform(out[columns])
    if method == "standard":
        params = pd.DataFrame({"column": columns, "mean": scaler.mean_, "std": scaler.scale_})
    else:
        params = pd.DataFrame({"column": columns, "data_min": scaler.data_min_, "data_max": scaler.data_max_})
    name = "StandardScaler" if method == "standard" else f"MinMaxScaler{feature_range}"
    return out, f"{name} applied to {len(columns)} column(s)", params


def run_pipeline(df, config):
    """Apply a configurable preprocessing pipeline.

    config keys (all optional):
      missing: dict of arguments for cleaning.handle_missing
      label_columns: list            (Label Encoding)
      onehot_columns: list, onehot_drop_first: bool, onehot_max_categories: int
      scale_columns: list, scale_method: 'standard' | 'minmax'
    Returns (DataFrame, log list)
    """
    log = []
    out = df.copy()
    if config.get("missing"):
        out, messages, _ = cleaning.handle_missing(out, **config["missing"])
        log.extend(messages)
    if config.get("label_columns"):
        out, message, _ = label_encode(out, config["label_columns"], config.get("label_keep_missing", True))
        log.append(message)
    if config.get("onehot_columns"):
        out, message, _ = one_hot_encode(out, config["onehot_columns"], config.get("onehot_drop_first", False),
                                         config.get("onehot_max_categories"))
        log.append(message)
    if config.get("scale_columns"):
        out, message, _ = scale(out, config["scale_columns"], config.get("scale_method", "standard"))
        log.append(message)
    return out, log
