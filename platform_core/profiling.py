"""Dataset profiling: overview, automatic type detection, statistics and the data quality report."""
import warnings

import numpy as np
import pandas as pd

from . import cleaning
from .utils import is_numeric, is_text_like, numeric_success_rate

ID_UNIQUE_RATIO = 0.95
MULTIVALUE_SEPARATOR = ";"


def numeric_columns(df):
    return [c for c in df.columns if is_numeric(df[c])]


def categorical_columns(df):
    return [c for c in df.columns if not is_numeric(df[c]) and not pd.api.types.is_datetime64_any_dtype(df[c])]


def datetime_columns(df):
    return [c for c in df.columns if pd.api.types.is_datetime64_any_dtype(df[c])]


def dataset_overview(df):
    cells = df.shape[0] * df.shape[1]
    missing = int(df.isna().sum().sum())
    return {
        "rows": df.shape[0],
        "columns": df.shape[1],
        "memory_mb": round(float(df.memory_usage(deep=True).sum()) / 1024 ** 2, 2),
        "missing_cells": missing,
        "missing_pct": round(missing / cells * 100, 2) if cells else 0.0,
        "duplicate_rows": int(df.duplicated().sum()),
        "numeric_columns": len(numeric_columns(df)),
        "categorical_columns": len(categorical_columns(df)),
        "datetime_columns": len(datetime_columns(df)),
    }


def detect_column_types(df, sample_size=5000):
    """Automatic semantic type detection for every column."""
    rows = []
    n_rows = len(df)
    for col in df.columns:
        series = df[col]
        non_null = series.dropna()
        if non_null.empty:
            kind = "empty"
        elif pd.api.types.is_bool_dtype(series):
            kind = "boolean"
        elif pd.api.types.is_datetime64_any_dtype(series):
            kind = "datetime"
        elif is_numeric(series):
            unique = non_null.nunique()
            integer_like = bool((non_null % 1 == 0).all())
            if integer_like and unique / len(non_null) >= ID_UNIQUE_RATIO and "id" in str(col).lower():
                kind = "identifier"
            elif unique <= 2 and set(non_null.unique()) <= {0, 1}:
                kind = "boolean"
            elif unique <= 10 and integer_like:
                kind = "numeric (discrete)"
            else:
                kind = "numeric"
        else:
            sample = non_null.head(sample_size)
            text = sample.astype(str)
            unique_ratio = non_null.nunique() / len(non_null)
            rate = numeric_success_rate(series)
            if unique_ratio >= ID_UNIQUE_RATIO and "id" in str(col).lower():
                kind = "identifier"
            elif rate >= 0.9:
                kind = "numeric (stored as text)"
            elif text.str.contains(r"\d").mean() > 0.9 and text.str.contains(r"[-/:]").mean() > 0.9 and _looks_like_dates(text):
                kind = "datetime (stored as text)"
            elif unique_ratio >= ID_UNIQUE_RATIO and ("id" in str(col).lower() or non_null.astype(str).str.len().max() <= 40):
                kind = "identifier"
            elif text.str.contains(MULTIVALUE_SEPARATOR, regex=False).mean() >= 0.2:
                kind = "multi-valued text"
            elif text.str.len().mean() > 60 and unique_ratio > 0.5:
                kind = "free text"
            elif non_null.nunique() <= max(50, int(0.05 * n_rows)):
                kind = "categorical"
            else:
                kind = "text (high cardinality)"
        rows.append({"column": col, "pandas_dtype": str(series.dtype), "detected_type": kind})
    return pd.DataFrame(rows)


def _looks_like_dates(text):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        parsed = pd.to_datetime(text, errors="coerce")
    return parsed.notna().mean() >= 0.9


def column_info(df):
    types = detect_column_types(df).set_index("column")
    rows = []
    for col in df.columns:
        series = df[col]
        non_null = series.dropna()
        rows.append({
            "column": col,
            "pandas_dtype": str(series.dtype),
            "detected_type": types.loc[col, "detected_type"],
            "non_null": int(series.notna().sum()),
            "missing": int(series.isna().sum()),
            "missing_%": round(series.isna().mean() * 100, 2),
            "unique": int(non_null.nunique()),
            "example": "" if non_null.empty else str(non_null.iloc[0])[:60],
        })
    return pd.DataFrame(rows)


def describe_numeric(df, columns=None):
    columns = columns if columns is not None else numeric_columns(df)
    if not columns:
        return pd.DataFrame()
    return df[columns].describe().T


def describe_categorical(df, columns=None):
    columns = columns if columns is not None else categorical_columns(df)
    rows = []
    for col in columns:
        series = df[col].dropna()
        if series.empty:
            rows.append({"column": col, "count": 0, "unique": 0, "top": "", "top_freq": 0, "top_%": 0.0})
            continue
        counts = series.astype(str).value_counts()
        rows.append({
            "column": col, "count": int(len(series)), "unique": int(counts.size),
            "top": counts.index[0], "top_freq": int(counts.iloc[0]),
            "top_%": round(counts.iloc[0] / len(series) * 100, 2),
        })
    return pd.DataFrame(rows)


def quality_report(df):
    """Automatic data quality report: scores, issue table and detailed findings."""
    n_rows, n_cols = df.shape
    cells = max(n_rows * n_cols, 1)
    missing = cleaning.detect_missing(df)
    missing_cells = int(df.isna().sum().sum())
    duplicates = int(df.duplicated().sum())
    inconsistent = cleaning.detect_text_inconsistencies(df)
    placeholders = cleaning.detect_placeholders(df)
    mixed = cleaning.detect_mixed_types(df)
    outliers = cleaning.detect_outliers(df)
    outliers = outliers[outliers["outliers"] > 0] if not outliers.empty else outliers
    constant = [c for c in df.columns if df[c].nunique(dropna=True) <= 1]
    high_card = [c for c in categorical_columns(df) if df[c].nunique(dropna=True) > 0.5 * max(df[c].notna().sum(), 1) and df[c].nunique() > 50]

    inconsistent_cells = int(inconsistent["inconsistent_cells"].sum()) if not inconsistent.empty else 0
    placeholder_cells = int(placeholders["placeholder_cells"].sum()) if not placeholders.empty else 0
    mixed_cells = int(mixed["minority_values"].sum()) if not mixed.empty else 0

    completeness = 100 - missing_cells / cells * 100
    uniqueness = 100 - duplicates / max(n_rows, 1) * 100
    consistency = 100 - inconsistent_cells / cells * 100
    validity = 100 - (placeholder_cells + mixed_cells) / cells * 100
    score = 0.4 * completeness + 0.2 * uniqueness + 0.2 * consistency + 0.2 * validity

    issues = []
    for _, row in missing[missing["missing"] > 0].iterrows():
        severity = "High" if row["missing_%"] >= 30 else "Medium" if row["missing_%"] >= 5 else "Low"
        issues.append({"severity": severity, "area": "Missing values", "column": row["column"],
                       "detail": f"{int(row['missing'])} missing ({row['missing_%']}%)"})
    if duplicates:
        issues.append({"severity": "Medium", "area": "Duplicates", "column": "(all)", "detail": f"{duplicates} exact duplicate row(s)"})
    for _, row in inconsistent.iterrows():
        issues.append({"severity": "Low", "area": "Text formatting", "column": row["column"],
                       "detail": f"{row['inconsistent_cells']} cell(s) with different case / spaces"})
    for _, row in placeholders.iterrows():
        issues.append({"severity": "Medium", "area": "Placeholder values", "column": row["column"],
                       "detail": f"{row['placeholder_cells']} cell(s) such as 'Unknown' / 'N/A'"})
    for _, row in mixed.iterrows():
        issues.append({"severity": "Medium", "area": "Mixed types", "column": row["column"],
                       "detail": f"{row['minority_values']} {row['main_type']}-column value(s) of another type: {row['examples']}"})
    for _, row in outliers.iterrows():
        issues.append({"severity": "Low", "area": "Outliers (IQR)", "column": row["column"],
                       "detail": f"{row['outliers']} outlier(s) ({row['outlier_%']}%)"})
    for col in constant:
        issues.append({"severity": "Low", "area": "Constant column", "column": col, "detail": "Only one distinct value"})
    for col in high_card:
        issues.append({"severity": "Low", "area": "High cardinality", "column": col, "detail": "Almost every value is different"})
    issue_table = pd.DataFrame(issues, columns=["severity", "area", "column", "detail"])
    if not issue_table.empty:
        order = {"High": 0, "Medium": 1, "Low": 2}
        issue_table = issue_table.sort_values("severity", key=lambda s: s.map(order), kind="stable").reset_index(drop=True)

    return {
        "score": round(score, 1),
        "components": {
            "Completeness": round(completeness, 1), "Uniqueness": round(uniqueness, 1),
            "Consistency": round(consistency, 1), "Validity": round(validity, 1),
        },
        "missing": missing, "duplicates": duplicates, "inconsistent": inconsistent,
        "placeholders": placeholders, "mixed_types": mixed, "outliers": outliers,
        "constant_columns": constant, "high_cardinality": high_card, "issues": issue_table,
    }


def auto_insights(df, quality=None, max_items=8):
    """Short automatic observations about a dataset (used on the dashboard and in reports)."""
    from . import eda  # local import: eda does not depend on profiling

    quality = quality or quality_report(df)
    notes = []
    overview = dataset_overview(df)
    notes.append(f"The dataset has {overview['rows']:,} rows and {overview['columns']} columns "
                 f"({overview['numeric_columns']} numeric, {overview['categorical_columns']} categorical, {overview['datetime_columns']} datetime).")
    missing = quality["missing"]
    with_missing = missing[missing["missing"] > 0]
    if with_missing.empty:
        notes.append("There are no missing values.")
    else:
        top = with_missing.iloc[0]
        heavy = int((with_missing["missing_%"] >= 30).sum())
        notes.append(f"{len(with_missing)} column(s) have missing values; the highest is '{top['column']}' with {top['missing_%']}% missing"
                     + (f", and {heavy} column(s) are missing 30% or more." if heavy else "."))
    if quality["duplicates"]:
        notes.append(f"{quality['duplicates']} exact duplicate row(s) were found.")
    outliers = quality["outliers"]
    if not outliers.empty:
        worst = outliers.sort_values("outlier_%", ascending=False).iloc[0]
        notes.append(f"'{worst['column']}' has the most IQR outliers ({worst['outliers']} values, {worst['outlier_%']}%).")
    numeric = numeric_columns(df)
    if numeric:
        skewed = [c for c in numeric if abs(df[c].skew()) > 1]
        if skewed:
            notes.append(f"{len(skewed)} numeric column(s) are strongly skewed (|skew| > 1): {', '.join(map(str, skewed[:4]))}"
                         + ("..." if len(skewed) > 4 else "."))
    if len(numeric) >= 2:
        corr = eda.correlation_matrix(df, numeric[:40])
        top = eda.top_correlations(corr, 1)
        if not top.empty:
            row = top.iloc[0]
            notes.append(f"Strongest numeric correlation: {row['column_1']} and {row['column_2']} (r = {row['correlation']}).")
    low_card = [c for c in categorical_columns(df) if 1 < df[c].nunique() <= 20 and df[c].notna().sum() > 0]
    if low_card:
        col = low_card[0]
        top_value = df[col].value_counts().index[0]
        share = df[col].value_counts(normalize=True).iloc[0] * 100
        notes.append(f"In '{col}', the most common value is '{top_value}' ({share:.1f}% of answers).")
    notes.append(f"Overall data quality score: {quality['score']} / 100.")
    return notes[:max_items]
