"""Exploratory data analysis: statistics, frequencies, group-by, correlation and relationships."""
import numpy as np
import pandas as pd

from .utils import is_numeric

MULTI_SEPARATOR = ";"


def numeric_summary(df, columns=None):
    """Mean, median, mode, standard deviation, min, max (+ quartiles, skewness, missing)."""
    columns = columns if columns is not None else [c for c in df.columns if is_numeric(df[c])]
    rows = []
    for col in columns:
        series = df[col].dropna()
        if series.empty:
            continue
        modes = series.mode()
        rows.append({
            "column": col, "count": int(series.size), "missing": int(df[col].isna().sum()),
            "mean": series.mean(), "median": series.median(),
            "mode": modes.iloc[0] if not modes.empty else np.nan,
            "std": series.std(), "min": series.min(), "Q1": series.quantile(0.25),
            "Q3": series.quantile(0.75), "max": series.max(), "skew": series.skew(),
        })
    return pd.DataFrame(rows)


def categorical_summary(df, columns=None):
    columns = columns if columns is not None else [c for c in df.columns if not is_numeric(df[c])]
    rows = []
    for col in columns:
        series = df[col].dropna()
        if series.empty:
            continue
        counts = series.astype(str).value_counts()
        rows.append({
            "column": col, "count": int(series.size), "missing": int(df[col].isna().sum()),
            "unique": int(counts.size), "mode": counts.index[0],
            "mode_freq": int(counts.iloc[0]), "mode_%": round(counts.iloc[0] / series.size * 100, 2),
        })
    return pd.DataFrame(rows)


def frequency_table(df, column, top_n=None, include_missing=False):
    """Frequency distribution of one column (count, %, cumulative %)."""
    counts = df[column].value_counts(dropna=not include_missing)
    if top_n:
        counts = counts.head(top_n)
    total = max(int(df[column].notna().sum() + (df[column].isna().sum() if include_missing else 0)), 1)
    table = pd.DataFrame({"value": counts.index.astype(str), "count": counts.values})
    table["%"] = (table["count"] / total * 100).round(2)
    table["cumulative_%"] = table["%"].cumsum().round(2)
    return table


def multivalue_frequency(df, column, separator=MULTI_SEPARATOR, top_n=None):
    """Frequency of individual choices in a multi-select column ('Python;SQL;Go').

    The percentage is the share of respondents (non-missing rows) who selected the option.
    """
    series = df[column].dropna().astype(str)
    if series.empty:
        return pd.DataFrame(columns=["value", "count", "% of respondents"])
    exploded = series.str.split(separator).explode().str.strip()
    exploded = exploded[exploded != ""]
    counts = exploded.value_counts()
    if top_n:
        counts = counts.head(top_n)
    table = pd.DataFrame({"value": counts.index, "count": counts.values})
    table["% of respondents"] = (table["count"] / len(series) * 100).round(2)
    return table


def is_multivalue(series, separator=MULTI_SEPARATOR, threshold=0.2):
    if is_numeric(series):
        return False
    text = series.dropna().astype(str).head(5000)
    return not text.empty and text.str.contains(separator, regex=False).mean() >= threshold


def group_aggregate(df, group_columns, value_columns, aggregations):
    """Group-by + aggregation (mean, median, sum, count, min, max, std, nunique)."""
    if not group_columns:
        raise ValueError("Select at least one column to group by.")
    if not value_columns:
        raise ValueError("Select at least one numeric column to aggregate.")
    if not aggregations:
        raise ValueError("Select at least one aggregation function.")
    grouped = df.groupby(group_columns, dropna=False)[value_columns].agg(aggregations)
    grouped.columns = ["_".join(map(str, c)) if isinstance(c, tuple) else str(c) for c in grouped.columns]
    return grouped.reset_index()


def correlation_matrix(df, columns=None, method="pearson"):
    columns = columns if columns is not None else [c for c in df.columns if is_numeric(df[c])]
    if len(columns) < 2:
        raise ValueError("At least two numeric columns are needed for correlation analysis.")
    return df[columns].corr(method=method)


def top_correlations(corr, n=10):
    """Strongest column pairs (absolute value), each pair listed once."""
    pairs = []
    cols = list(corr.columns)
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            value = corr.loc[a, b]
            if pd.notna(value):
                pairs.append({"column_1": a, "column_2": b, "correlation": round(float(value), 4), "abs": abs(float(value))})
    table = pd.DataFrame(pairs, columns=["column_1", "column_2", "correlation", "abs"])
    return table.sort_values("abs", ascending=False).drop(columns="abs").head(n).reset_index(drop=True)


def crosstab(df, row, column, normalize=None, top_n=15):
    """Contingency table; normalize in (None, 'index', 'columns', 'all')."""
    rows = df[row].value_counts().head(top_n).index
    cols = df[column].value_counts().head(top_n).index
    subset = df[df[row].isin(rows) & df[column].isin(cols)]
    table = pd.crosstab(subset[row], subset[column], normalize=normalize if normalize else False)
    return (table * 100).round(2) if normalize else table


def relationship(df, x, y):
    """Analyse the relationship between two columns; the method depends on their types.

    numeric-numeric       : Pearson & Spearman correlation, linear fit
    categorical-numeric   : statistics per group + ANOVA / Kruskal-Wallis
    categorical-categorical: contingency table + chi-square + Cramer's V
    """
    from scipy import stats

    x_num, y_num = is_numeric(df[x]), is_numeric(df[y])
    data = df[[x, y]].dropna()
    if len(data) < 3:
        raise ValueError("Not enough complete rows for these two columns.")
    result = {"kind": "", "n": int(len(data)), "summary": {}, "table": None}

    if x_num and y_num:
        result["kind"] = "numeric vs numeric"
        pearson = stats.pearsonr(data[x], data[y])
        spearman = stats.spearmanr(data[x], data[y])
        slope, intercept, r_value, p_value, _ = stats.linregress(data[x], data[y])
        result["summary"] = {
            "Pearson r": round(float(pearson[0]), 4), "Pearson p-value": float(pearson[1]),
            "Spearman rho": round(float(spearman[0]), 4), "Spearman p-value": float(spearman[1]),
            "Linear fit": f"{y} = {slope:.4g} * {x} + {intercept:.4g}", "R-squared": round(float(r_value ** 2), 4),
        }
    elif x_num != y_num:
        category, value = (y, x) if x_num else (x, y)
        result["kind"] = "categorical vs numeric"
        groups = [g[value].values for _, g in data.groupby(category) if len(g) > 1]
        table = data.groupby(category)[value].agg(["count", "mean", "median", "std", "min", "max"]).round(3)
        result["table"] = table.sort_values("count", ascending=False).head(30).reset_index()
        if len(groups) >= 2:
            anova = stats.f_oneway(*groups)
            kruskal = stats.kruskal(*groups)
            result["summary"] = {
                "ANOVA F": round(float(anova.statistic), 4), "ANOVA p-value": float(anova.pvalue),
                "Kruskal-Wallis H": round(float(kruskal.statistic), 4), "Kruskal-Wallis p-value": float(kruskal.pvalue),
                "Groups": len(groups),
            }
    else:
        result["kind"] = "categorical vs categorical"
        top_x = data[x].value_counts().head(30).index
        top_y = data[y].value_counts().head(30).index
        subset = data[data[x].isin(top_x) & data[y].isin(top_y)]
        table = pd.crosstab(subset[x], subset[y])
        result["table"] = table.reset_index()
        if table.shape[0] > 1 and table.shape[1] > 1:
            chi2, p_value, dof, _ = stats.chi2_contingency(table)
            n = table.values.sum()
            cramers_v = float(np.sqrt(chi2 / (n * (min(table.shape) - 1)))) if n else float("nan")
            result["summary"] = {
                "Chi-square": round(float(chi2), 4), "p-value": float(p_value),
                "Degrees of freedom": int(dof), "Cramer's V": round(cramers_v, 4),
            }
    return result
