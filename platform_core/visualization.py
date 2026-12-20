"""Chart factory: every supported chart type returns a matplotlib Figure."""
import io

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from .utils import is_numeric

CHART_TYPES = ["Histogram", "Bar Chart", "Pie Chart", "Box Plot", "Scatter Plot", "Line Chart", "Correlation Heatmap"]
AGGREGATIONS = ["count", "mean", "median", "sum", "min", "max"]
PALETTE = "viridis"
MAX_LINE_CATEGORIES = 100


class ChartError(ValueError):
    """A chart cannot be drawn with the chosen columns / options (message is user friendly)."""


def _new_figure(width=9, height=5):
    sns.set_theme(style="whitegrid", font_scale=1.0)
    return plt.subplots(figsize=(width, height))


def _short(text, limit=28):
    text = str(text)
    return text if len(text) <= limit else text[: limit - 1] + "\u2026"


def _top_categories(series, top_n):
    return series.value_counts().head(top_n).index


def fig_to_bytes(fig, fmt="png", dpi=150):
    buffer = io.BytesIO()
    fig.savefig(buffer, format=fmt, dpi=dpi, bbox_inches="tight")
    return buffer.getvalue()


def _need(condition, message):
    if not condition:
        raise ChartError(message)


def histogram(df, x, bins=30, kde=True, hue=None, top_n=8):
    _need(x, "Select a column for the histogram.")
    fig, ax = _new_figure()
    if is_numeric(df[x]):
        data = df[[x] + ([hue] if hue else [])].dropna()
        _need(len(data) > 0, f"Column '{x}' has no values to plot.")
        if hue:
            data = data[data[hue].isin(_top_categories(data[hue], top_n))]
        sns.histplot(data=data, x=x, bins=bins, kde=kde, hue=hue, ax=ax)
        ax.set_ylabel("Frequency")
    else:
        counts = df[x].value_counts().head(30)
        _need(len(counts) > 0, f"Column '{x}' has no values to plot.")
        sns.barplot(x=counts.index.astype(str).map(_short), y=counts.values, ax=ax, color="#3b6fb6")
        ax.set_ylabel("Frequency")
        plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
    ax.set_title(f"Distribution of {x}")
    fig.tight_layout()
    return fig


def bar_chart(df, x, y=None, agg="count", top_n=15, horizontal=False, hue=None, sort=True):
    _need(x, "Select the column for the categories (X axis).")
    if y and not is_numeric(df[y]) and agg != "count":
        raise ChartError(f"'{agg}' needs a numeric Y column, but '{y}' is not numeric.")
    fig, ax = _new_figure()
    categories = _top_categories(df[x].dropna(), top_n)
    data = df[df[x].isin(categories)]
    if not y or agg == "count":
        if hue:
            plot_data = data.groupby([x, hue], dropna=True).size().reset_index(name="count")
        else:
            plot_data = data.groupby(x).size().reset_index(name="count")
        value = "count"
    else:
        if hue:
            plot_data = data.groupby([x, hue])[y].agg(agg).reset_index()
        else:
            plot_data = data.groupby(x)[y].agg(agg).reset_index()
        value = y
    _need(len(plot_data) > 0, "No data to plot for this selection.")
    if sort and not hue:
        plot_data = plot_data.sort_values(value, ascending=False)
    plot_data[x] = plot_data[x].astype(str).map(_short)
    order = plot_data[x].tolist() if not hue else None
    if horizontal:
        sns.barplot(data=plot_data, y=x, x=value, hue=hue, order=order, ax=ax, **({} if hue else {"color": "#3b6fb6"}))
    else:
        sns.barplot(data=plot_data, x=x, y=value, hue=hue, order=order, ax=ax, **({} if hue else {"color": "#3b6fb6"}))
        plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
    label = "count" if value == "count" else f"{agg} of {y}"
    ax.set_title(f"{label} by {x}")
    if horizontal:
        ax.set_xlabel(label)
    else:
        ax.set_ylabel(label)
    fig.tight_layout()
    return fig


def pie_chart(df, x, top_n=8):
    _need(x, "Select a categorical column for the pie chart.")
    counts = df[x].dropna().astype(str).value_counts()
    _need(len(counts) > 0, f"Column '{x}' has no values to plot.")
    if len(counts) > top_n:
        other = counts.iloc[top_n:].sum()
        counts = pd.concat([counts.head(top_n), pd.Series({"Other": other})])
    fig, ax = _new_figure(7, 6)
    labels = [_short(i, 30) for i in counts.index]
    ax.pie(counts.values, labels=labels, autopct="%1.1f%%", startangle=90, pctdistance=0.8,
           colors=sns.color_palette(PALETTE, len(counts)), wedgeprops={"linewidth": 1, "edgecolor": "white"})
    ax.set_title(f"Share of {x}")
    ax.axis("equal")
    fig.tight_layout()
    return fig


def box_plot(df, y, x=None, top_n=10, horizontal=False):
    _need(y, "Select a numeric column for the box plot.")
    _need(is_numeric(df[y]), f"Box plots need a numeric column, but '{y}' is not numeric.")
    data = df[[y] + ([x] if x else [])].dropna()
    _need(len(data) > 0, "No data to plot for this selection.")
    fig, ax = _new_figure()
    if x:
        data = data[data[x].isin(_top_categories(data[x], top_n))].copy()
        data[x] = data[x].astype(str).map(_short)
        if horizontal:
            sns.boxplot(data=data, y=x, x=y, ax=ax, color="#8fb3e0")
        else:
            sns.boxplot(data=data, x=x, y=y, ax=ax, color="#8fb3e0")
            plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
        ax.set_title(f"{y} by {x}")
    else:
        sns.boxplot(data=data, y=y, ax=ax, color="#8fb3e0")
        ax.set_title(f"Box plot of {y}")
    fig.tight_layout()
    return fig


def scatter_plot(df, x, y, hue=None, sample=5000, regression=False, top_n=8):
    _need(x and y, "Select both X and Y columns.")
    _need(x != y, "X and Y must be two different columns.")
    _need(is_numeric(df[x]) and is_numeric(df[y]), "Scatter plots need two numeric columns.")
    data = df[[x, y] + ([hue] if hue else [])].dropna()
    _need(len(data) > 0, "No complete rows for these columns.")
    if hue:
        data = data[data[hue].isin(_top_categories(data[hue], top_n))]
    if len(data) > sample:
        data = data.sample(sample, random_state=42)
    fig, ax = _new_figure()
    sns.scatterplot(data=data, x=x, y=y, hue=hue, alpha=0.5, ax=ax)
    if regression:
        sns.regplot(data=data, x=x, y=y, scatter=False, color="crimson", ax=ax)
    ax.set_title(f"{y} vs {x}" + (f" (sample of {len(data):,})" if len(df) > sample else ""))
    fig.tight_layout()
    return fig


def line_chart(df, x, y, agg="mean", hue=None, top_n=6):
    _need(x and y, "Select both X and Y columns.")
    _need(x != y, "X and Y must be two different columns.")
    _need(is_numeric(df[y]), f"The Y column must be numeric, but '{y}' is not.")
    data = df[[x, y] + ([hue] if hue else [])].dropna()
    _need(len(data) > 0, "No complete rows for these columns.")
    if hue:
        data = data[data[hue].isin(_top_categories(data[hue], top_n))]
    x_is_numeric = is_numeric(data[x])
    x_is_date = pd.api.types.is_datetime64_any_dtype(data[x])
    _need(x_is_numeric or x_is_date or data[x].nunique() <= MAX_LINE_CATEGORIES,
          f"'{x}' has {data[x].nunique():,} distinct text values - choose a numeric or date column, or one with fewer values.")
    x_label = x
    if x_is_date and data[x].nunique() > 500:
        data = data.assign(**{x: data[x].dt.to_period("M").dt.to_timestamp()})
        x_label = f"{x} (monthly)"
    elif x_is_numeric and data[x].nunique() > 1000:
        binned = pd.qcut(data[x], 100, duplicates="drop")
        data = data.assign(**{x: data.groupby(binned, observed=True)[x].transform("mean")})
        x_label = f"{x} (100 quantile bins)"
    keys = [x] + ([hue] if hue else [])
    plot_data = data.groupby(keys)[y].agg(agg if agg != "count" else "size").reset_index()
    if not (x_is_numeric or x_is_date):
        plot_data[x] = plot_data[x].astype(str)
    plot_data = plot_data.sort_values(x)
    fig, ax = _new_figure()
    sns.lineplot(data=plot_data, x=x, y=y, hue=hue, marker="o" if len(plot_data) <= 60 else None, ax=ax)
    ax.set_xlabel(x_label)
    if not (x_is_numeric or x_is_date):
        plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
    ax.set_title(f"{agg} of {y} by {x}")
    fig.tight_layout()
    return fig


def correlation_heatmap(df, columns=None, method="pearson", annotate=True):
    columns = columns if columns else [c for c in df.columns if is_numeric(df[c])]
    _need(len(columns) >= 2, "Select at least two numeric columns for the correlation heatmap.")
    corr = df[columns].corr(method=method)
    size = max(6, min(14, 0.8 * len(columns) + 2))
    fig, ax = _new_figure(size, size * 0.85)
    sns.heatmap(corr, annot=annotate and len(columns) <= 15, fmt=".2f", cmap="coolwarm", center=0, vmin=-1, vmax=1,
                square=True, linewidths=0.5, ax=ax, annot_kws={"size": 8})
    ax.set_title(f"Correlation heatmap ({method})")
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
    fig.tight_layout()
    return fig


def make_chart(df, chart_type, **options):
    """Dispatch by chart type; unknown options are ignored."""
    def pick(*names):
        return {n: options[n] for n in names if n in options and options[n] not in (None, "")}

    if chart_type == "Histogram":
        return histogram(df, options.get("x"), **pick("bins", "kde", "hue", "top_n"))
    if chart_type == "Bar Chart":
        return bar_chart(df, options.get("x"), **pick("y", "agg", "top_n", "horizontal", "hue", "sort"))
    if chart_type == "Pie Chart":
        return pie_chart(df, options.get("x"), **pick("top_n"))
    if chart_type == "Box Plot":
        return box_plot(df, options.get("y"), **pick("x", "top_n", "horizontal"))
    if chart_type == "Scatter Plot":
        return scatter_plot(df, options.get("x"), options.get("y"), **pick("hue", "sample", "regression", "top_n"))
    if chart_type == "Line Chart":
        return line_chart(df, options.get("x"), options.get("y"), **pick("agg", "hue", "top_n"))
    if chart_type == "Correlation Heatmap":
        return correlation_heatmap(df, **pick("columns", "method", "annotate"))
    raise ChartError(f"Unknown chart type: {chart_type}")
