"""Automated Data Analysis & Visualization Platform (Streamlit).

Run with:  streamlit run app.py
The app works with any CSV / Excel dataset - no source code change is needed.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from platform_core import (
    cleaning, eda, filtering, loader, preprocessing, profiling, reporting, survey_questions, visualization,
)
from platform_core.utils import is_numeric, looks_like_identifier

APP_DIR = Path(__file__).parent
SAMPLE_DIR = APP_DIR / "sample_data"
PAGES = [
    "Dashboard", "Data Explorer", "Data Cleaning", "Exploratory Data Analysis",
    "Visualization", "Data Preprocessing", "Export & Download", "Survey Q&A",
]
NUMERIC_STRATEGIES = ["median", "mean", "mode", "constant", "ffill", "bfill", "interpolate", "knn", "drop_rows", "none"]
CATEGORICAL_STRATEGIES = ["mode", "constant", "ffill", "bfill", "drop_rows", "none"]


# =========================================================================== state helpers
def init_state():
    defaults = {
        "df_raw": None, "df": None, "df_prep": None, "log": [], "prep_log": [], "figures": [],
        "file_sig": None, "filename": "", "version": 0, "dataset_id": 0, "flash": [],
        "survey": None, "report": None, "load_warnings": [],
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def rerun():
    if hasattr(st, "rerun"):
        st.rerun()
    else:
        st.experimental_rerun()


def set_dataset(df, filename, warnings=None):
    state = st.session_state
    state.df_raw = df.copy()
    state.df = df.copy()
    state.df_prep = None
    state.log, state.prep_log, state.figures = [], [], []
    state.survey, state.report = None, None
    state.filename = filename
    state.load_warnings = warnings or []
    state.version += 1
    state.dataset_id += 1


def commit(df, messages):
    """Store a new version of the working dataset and remember what was done."""
    state = st.session_state
    state.df = df
    messages = messages if isinstance(messages, list) else [messages]
    state.log.extend(messages)
    state.flash.extend(messages)
    state.report = None
    state.version += 1
    rerun()


def show_flash():
    for message in st.session_state.flash:
        st.success(message)
    st.session_state.flash = []


def pick_columns(label, options, default=None, key=None):
    """st.multiselect that ignores stale selections (e.g. columns that no longer exist after an operation)."""
    options = list(options)
    chosen = st.multiselect(label, options, default=default, key=key)
    allowed = set(options)
    return [c for c in chosen if c in allowed]


def need_data():
    if st.session_state.df is None:
        st.info("Upload a CSV or Excel file from the sidebar (or load the sample dataset) to start.")
        return True
    return False


# =========================================================================== cached computations
@st.cache_data(show_spinner="Analysing data quality...")
def cached_quality(_df, version):
    return profiling.quality_report(_df)


@st.cache_data(show_spinner=False)
def cached_column_info(_df, version):
    return profiling.column_info(_df)


@st.cache_data(show_spinner=False)
def cached_insights(_df, version):
    return profiling.auto_insights(_df, profiling.quality_report(_df))


def show_figure(fig, key, title=None, allow_report=True):
    """Display a figure with download / add-to-report buttons."""
    st.pyplot(fig)
    png = visualization.fig_to_bytes(fig, "png", 150)
    svg = visualization.fig_to_bytes(fig, "svg")
    plt.close(fig)
    columns = st.columns(3)
    columns[0].download_button("Download PNG", png, f"{key}.png", "image/png", key=f"png_{key}")
    columns[1].download_button("Download SVG", svg, f"{key}.svg", "image/svg+xml", key=f"svg_{key}")
    if allow_report and columns[2].button("Add to report", key=f"add_{key}"):
        st.session_state.figures.append((title or key, png))
        st.success(f"Added to the report ({len(st.session_state.figures)} figure(s) so far).")


# =========================================================================== sidebar
def sidebar_data_loading():
    state = st.session_state
    st.sidebar.title("Data Analysis Platform")
    uploaded = st.sidebar.file_uploader("Upload a dataset", type=["csv", "tsv", "txt", "xlsx", "xls"])
    if uploaded is not None:
        data = uploaded.getvalue()
        sheet_choice = None
        try:
            sheets = loader.get_sheet_names(data, uploaded.name)
        except loader.DatasetLoadError as exc:
            st.sidebar.error(str(exc))
            return
        if len(sheets) > 1:
            choice = st.sidebar.selectbox("Excel sheet", ["(auto-detect)"] + sheets)
            sheet_choice = None if choice == "(auto-detect)" else choice
        signature = (uploaded.name, len(data), sheet_choice)
        if signature != state.file_sig:
            try:
                result = loader.read_dataset(data, uploaded.name, sheet_choice)
            except loader.DatasetLoadError as exc:
                st.sidebar.error(str(exc))
                return
            state.file_sig = signature
            set_dataset(result.df, uploaded.name, result.warnings)
            rerun()
    samples = sorted(SAMPLE_DIR.glob("*.xlsx")) + sorted(SAMPLE_DIR.glob("*.csv")) if SAMPLE_DIR.exists() else []
    if samples and st.sidebar.button("Load sample dataset"):
        try:
            result = loader.read_dataset(samples[0].read_bytes(), samples[0].name)
        except loader.DatasetLoadError as exc:
            st.sidebar.error(str(exc))
        else:
            state.file_sig = ("sample", samples[0].name)
            set_dataset(result.df, samples[0].name, result.warnings)
            rerun()
    if state.df is not None:
        st.sidebar.caption(f"Dataset: {state.filename}  |  {state.df.shape[0]:,} rows x {state.df.shape[1]} columns")
        if st.sidebar.button("Reset to the original data"):
            raw = state.df_raw.copy()
            state.df = raw
            state.df_prep = None
            state.log, state.prep_log = [], []
            state.report = None
            state.version += 1
            state.flash.append("Data reset to the original upload.")
            rerun()


def sidebar_filters(df):
    """Advanced interactive filtering - returns the list of filter rules."""
    state = st.session_state
    rules = []
    with st.sidebar.expander("Advanced filtering"):
        st.caption("Filters apply to Data Explorer, Exploratory Data Analysis and Visualization.")
        columns = pick_columns("Columns to filter", list(df.columns), key=f"filter_columns_{state.dataset_id}")
        for col in columns[:8]:
            key = f"filter_{state.dataset_id}_{col}"
            if is_numeric(df[col]) and df[col].notna().any():
                low, high = float(df[col].min()), float(df[col].max())
                if low < high:
                    chosen = st.slider(str(col), low, high, (low, high), key=key)
                    if chosen != (low, high):
                        rules.append({"column": col, "type": "range", "min": chosen[0], "max": chosen[1]})
            else:
                options = df[col].dropna().value_counts().head(100).index.tolist()
                chosen = pick_columns(str(col), options, key=key)
                if chosen:
                    rules.append({"column": col, "type": "values", "values": chosen})
    return rules


# =========================================================================== pages
def page_dashboard(df, df_view):
    state = st.session_state
    st.title("Dashboard")
    show_flash()
    if state.df is None:
        st.markdown(
            "### Welcome\n"
            "This platform analyses **any** CSV or Excel dataset without changing the code.\n\n"
            "1. Upload a file from the sidebar.\n2. Explore it in **Data Explorer**.\n3. Fix problems in **Data Cleaning**.\n"
            "4. Analyse it in **Exploratory Data Analysis** and **Visualization**.\n5. Prepare it for modelling in **Data Preprocessing**.\n"
            "6. Download the data, the report and the charts from **Export & Download**."
        )
        return
    for warning in state.load_warnings:
        st.warning(warning)
    overview = profiling.dataset_overview(df)
    quality = cached_quality(df, state.version)
    row = st.columns(6)
    row[0].metric("Rows", f"{overview['rows']:,}")
    row[1].metric("Columns", overview["columns"])
    row[2].metric("Missing cells", f"{overview['missing_pct']}%")
    row[3].metric("Duplicate rows", overview["duplicate_rows"])
    row[4].metric("Numeric / Categorical", f"{overview['numeric_columns']} / {overview['categorical_columns']}")
    row[5].metric("Data quality score", f"{quality['score']} / 100")

    left, right = st.columns(2)
    with left:
        st.subheader("Data quality components")
        st.dataframe(pd.DataFrame({"component": list(quality["components"].keys()), "score (0-100)": list(quality["components"].values())}))
        st.subheader("Automatic insights")
        for note in cached_insights(df, state.version):
            st.markdown(f"- {note}")
    with right:
        st.subheader("Missing values (top 15 columns)")
        missing = quality["missing"]
        missing = missing[missing["missing"] > 0].head(15)
        if missing.empty:
            st.success("No missing values.")
        else:
            st.bar_chart(missing.set_index("column")["missing_%"])
        st.subheader("Detected column types")
        types = cached_column_info(df, state.version)["detected_type"].value_counts()
        st.bar_chart(types)

    st.subheader("Data quality report - issues found")
    issues = quality["issues"]
    if issues.empty:
        st.success("No quality issues were detected.")
    else:
        st.dataframe(issues)
    if state.log:
        with st.expander("Operations applied so far"):
            for index, entry in enumerate(state.log, start=1):
                st.write(f"{index}. {entry}")


def page_explorer(df, df_view):
    st.title("Data Explorer")
    if need_data():
        return
    show_flash()
    if len(df_view) != len(df):
        st.caption(f"Filters are active: showing {len(df_view):,} of {len(df):,} rows.")
    overview = profiling.dataset_overview(df_view)
    row = st.columns(4)
    row[0].metric("Rows", f"{overview['rows']:,}")
    row[1].metric("Columns", overview["columns"])
    row[2].metric("Memory (MB)", overview["memory_mb"])
    row[3].metric("Missing cells", f"{overview['missing_pct']}%")
    tabs = st.tabs(["Preview", "Columns & types", "Statistics", "Column lists", "Column inspector"])
    with tabs[0]:
        count = st.slider("Rows to show", 5, 100, 10, key="explorer_rows")
        st.subheader("First rows")
        st.dataframe(df_view.head(count))
        st.subheader("Last rows")
        st.dataframe(df_view.tail(count))
    with tabs[1]:
        info = cached_column_info(df, st.session_state.version) if len(df_view) == len(df) else profiling.column_info(df_view)
        search = st.text_input("Search a column name", key="explorer_search")
        if search:
            info = info[info["column"].astype(str).str.contains(search, case=False, regex=False)]
        st.dataframe(info)
        st.caption("detected_type is found automatically: e.g. 'numeric (stored as text)', 'multi-valued text', 'identifier'.")
    with tabs[2]:
        st.subheader("Numeric columns")
        numeric = profiling.describe_numeric(df_view)
        if numeric.empty:
            st.info("No numeric columns.")
        else:
            st.dataframe(numeric)
        st.subheader("Categorical columns")
        categorical = profiling.describe_categorical(df_view)
        if categorical.empty:
            st.info("No categorical columns.")
        else:
            st.dataframe(categorical)
    with tabs[3]:
        columns = st.columns(3)
        columns[0].markdown("**Numerical columns**")
        columns[0].write(profiling.numeric_columns(df_view) or "none")
        columns[1].markdown("**Categorical columns**")
        columns[1].write(profiling.categorical_columns(df_view) or "none")
        columns[2].markdown("**Datetime columns**")
        columns[2].write(profiling.datetime_columns(df_view) or "none")
    with tabs[4]:
        col = st.selectbox("Column", list(df_view.columns), key="inspect_column")
        series = df_view[col]
        row = st.columns(4)
        row[0].metric("Non-null", f"{series.notna().sum():,}")
        row[1].metric("Missing", f"{series.isna().sum():,}")
        row[2].metric("Unique", f"{series.nunique():,}")
        row[3].metric("Type", str(series.dtype))
        st.dataframe(eda.frequency_table(df_view, col, top_n=25))


def page_cleaning(df, df_view):
    state = st.session_state
    st.title("Data Cleaning")
    if need_data():
        return
    show_flash()
    st.caption("Choose the operations you need. Each operation changes the working dataset and is recorded in the log.")
    tabs = st.tabs(["Overview & auto-clean", "Missing values", "Duplicates", "Data types", "Text & placeholders", "Outliers & invalid values"])

    with tabs[0]:
        quality = cached_quality(df, state.version)
        st.metric("Data quality score", f"{quality['score']} / 100")
        st.dataframe(quality["issues"])
        st.markdown("**One-click auto-clean** fixes text formatting, converts placeholders such as 'Unknown' / 'N/A' to missing values, "
                    "converts numeric-looking text to numbers and removes exact duplicates.")
        if st.button("Run auto-clean", key="auto_clean"):
            try:
                cleaned, log = cleaning.auto_clean(df)
            except Exception as exc:
                st.error(f"Auto-clean failed: {exc}")
            else:
                commit(cleaned, log)

    with tabs[1]:
        missing = cleaning.detect_missing(df)
        st.dataframe(missing[missing["missing"] > 0])
        with_missing = missing.loc[missing["missing"] > 0, "column"].tolist()
        if not with_missing:
            st.success("No missing values to handle.")
        else:
            row = st.columns(2)
            numeric_strategy = row[0].selectbox("Strategy for numeric columns", NUMERIC_STRATEGIES, key="cl_num")
            categorical_strategy = row[1].selectbox("Strategy for categorical columns", CATEGORICAL_STRATEGIES, key="cl_cat")
            columns = pick_columns("Columns to handle", with_missing, default=with_missing, key="cl_cols")
            row = st.columns(2)
            constant_numeric = row[0].number_input("Constant for numeric columns", value=0.0, key="cl_const_num")
            constant_categorical = row[1].text_input("Constant for categorical columns", value="Unknown", key="cl_const_cat")
            row = st.columns(2)
            use_col_threshold = row[0].checkbox("Drop columns with too many missing values", key="cl_use_col")
            col_threshold = row[0].slider("Drop columns above (% missing)", 10, 100, 60, key="cl_col_thr")
            use_row_threshold = row[1].checkbox("Drop rows with too many missing values", key="cl_use_row")
            row_threshold = row[1].slider("Drop rows above (% missing in selected columns)", 10, 100, 50, key="cl_row_thr")
            overrides = pick_columns("Use a different strategy for these columns (optional)", columns, key="cl_override_cols")
            override_strategy = st.selectbox("Strategy for the columns above", sorted(set(NUMERIC_STRATEGIES + CATEGORICAL_STRATEGIES)), key="cl_override")
            if st.button("Apply missing value handling", key="cl_apply_missing"):
                try:
                    cleaned, log, _ = cleaning.handle_missing(
                        df, numeric_strategy, categorical_strategy, columns,
                        {c: override_strategy for c in overrides}, constant_numeric, constant_categorical,
                        row_threshold if use_row_threshold else None, col_threshold if use_col_threshold else None)
                except Exception as exc:
                    st.error(f"Could not handle missing values: {exc}")
                else:
                    commit(cleaned, log)

    with tabs[2]:
        exact = cleaning.detect_duplicates(df)
        row = st.columns(3)
        row[0].metric("Exact duplicate rows", exact["count"])
        row[1].metric("Share of rows", f"{exact['pct']}%")
        if exact["count"]:
            st.dataframe(df[exact["mask"]].head(20))
        subset = pick_columns("Detect duplicates using only these columns (optional)", list(df.columns), key="dup_subset")
        if subset:
            by_subset = cleaning.detect_duplicates(df, subset)
            st.write(f"Duplicates by {', '.join(map(str, subset))}: {by_subset['count']}")
        id_column = st.selectbox("ID column for near-duplicate detection (optional)", ["(none)"] + list(df.columns), key="dup_id")
        masks = {}
        if id_column != "(none)":
            masks["Copies of the same ID (suffixes like _DUP or (1) are ignored)"] = cleaning.detect_id_duplicates(df, id_column)
            masks["Identical in every column except the ID (rows at least 50% filled)"] = cleaning.detect_near_duplicates(df, [id_column], 0.5)
            st.dataframe(pd.DataFrame({"check": list(masks.keys()), "rows": [int(m.sum()) for m in masks.values()]}))
        choices = ["Exact duplicates"] + (["Duplicates by the selected columns"] if subset else []) + list(masks.keys())
        selected = pick_columns("What should be removed?", choices, default=["Exact duplicates"], key="dup_choices")
        if st.button("Remove duplicates", key="dup_apply"):
            remove = pd.Series(False, index=df.index)
            if "Exact duplicates" in selected:
                remove |= df.duplicated()
            if "Duplicates by the selected columns" in selected:
                remove |= df.duplicated(subset=subset)
            for name, mask in masks.items():
                if name in selected:
                    remove |= mask
            commit(df.loc[~remove].reset_index(drop=True), f"Removed {int(remove.sum())} duplicate row(s)")

    with tabs[3]:
        suggestions = cleaning.suggest_conversions(df)
        st.markdown("**Suggested conversions**")
        if suggestions.empty:
            st.success("No text column looks numeric or datetime.")
        else:
            st.dataframe(suggestions)
            if st.button("Apply all suggestions", key="dt_apply_all"):
                cleaned, log = cleaning.convert_columns(df, dict(zip(suggestions["column"], suggestions["suggested_type"])))
                commit(cleaned, log)
        mixed = cleaning.detect_mixed_types(df)
        if not mixed.empty:
            st.markdown("**Columns that mix numbers and text**")
            st.dataframe(mixed)
        st.markdown("**Manual conversion**")
        columns = pick_columns("Columns", list(df.columns), key="dt_cols")
        target = st.selectbox("Convert to", ["numeric", "integer", "float", "text", "category", "datetime", "boolean"], key="dt_target")
        if st.button("Convert", key="dt_convert") and columns:
            cleaned, log = cleaning.convert_columns(df, {c: target for c in columns})
            commit(cleaned, log)

    with tabs[4]:
        inconsistencies = cleaning.detect_text_inconsistencies(df)
        st.markdown("**Inconsistent text formatting (case / extra spaces)**")
        if inconsistencies.empty:
            st.success("Text formatting is consistent.")
        else:
            st.dataframe(inconsistencies)
        text_cols = cleaning.text_columns(df)
        columns = pick_columns("Columns to standardise", text_cols, default=inconsistencies["column"].tolist() if not inconsistencies.empty else [], key="tx_cols")
        mode = st.selectbox("Mode", ["canonical", "lower", "upper", "title", "strip"], key="tx_mode",
                            help="canonical keeps the most frequent spelling of every value")
        if st.button("Standardise text", key="tx_apply") and columns:
            cleaned, log, _ = cleaning.standardize_text(df, columns, mode)
            commit(cleaned, log)
        st.markdown("**Placeholder values meaning 'missing'**")
        tokens_text = st.text_area("Placeholders (one per line, case-insensitive)", "\n".join(t for t in cleaning.DEFAULT_PLACEHOLDERS if t), key="ph_tokens")
        tokens = [line.strip() for line in tokens_text.splitlines()] + [""]
        found = cleaning.detect_placeholders(df, tokens)
        if found.empty:
            st.success("No placeholder values found.")
        else:
            st.dataframe(found)
            if st.button("Replace placeholders with missing values", key="ph_apply"):
                cleaned, log, _ = cleaning.replace_placeholders(df, tokens)
                commit(cleaned, log)

    with tabs[5]:
        numeric = profiling.numeric_columns(df)
        st.markdown("**Outliers (IQR method)**")
        if not numeric:
            st.info("No numeric columns.")
        else:
            k = st.slider("IQR multiplier (k)", 1.0, 3.0, 1.5, 0.5, key="out_k")
            st.dataframe(cleaning.detect_outliers(df, numeric, k))
            columns = pick_columns("Columns to treat", numeric, key="out_cols")
            action = st.selectbox("Action", ["cap", "remove", "nan"], key="out_action",
                                  format_func=lambda a: {"cap": "Cap to the IQR bounds", "remove": "Remove the rows", "nan": "Set to missing"}[a])
            if st.button("Apply outlier treatment", key="out_apply") and columns:
                cleaned, log, _ = cleaning.handle_outliers(df, columns, action, k)
                commit(cleaned, [log])
            st.markdown("**Invalid values (range rule)**")
            col = st.selectbox("Column", numeric, key="rule_col")
            row = st.columns(2)
            use_min = row[0].checkbox("Set a minimum", key="rule_use_min")
            minimum = row[0].number_input("Minimum", value=0.0, key="rule_min")
            use_max = row[1].checkbox("Set a maximum", key="rule_use_max")
            maximum = row[1].number_input("Maximum", value=float(df[col].max()) if df[col].notna().any() else 0.0, key="rule_max")
            if st.button("Set values outside the range to missing", key="rule_apply") and (use_min or use_max):
                cleaned, log, _ = cleaning.apply_range_rules(df, {col: (minimum if use_min else None, maximum if use_max else None)})
                commit(cleaned, [log])


def page_eda(df, df_view):
    st.title("Exploratory Data Analysis")
    if need_data():
        return
    if len(df_view) != len(df):
        st.caption(f"Filters are active: analysing {len(df_view):,} of {len(df):,} rows.")
    numeric = profiling.numeric_columns(df_view)
    categorical = profiling.categorical_columns(df_view)
    tabs = st.tabs(["Descriptive statistics", "Frequency distributions", "Group-by & aggregation", "Correlation", "Relationships"])

    with tabs[0]:
        st.subheader("Numeric columns: mean, median, mode, standard deviation, minimum, maximum")
        selected = pick_columns("Numeric columns", numeric, default=numeric[:10], key="eda_num")
        table = eda.numeric_summary(df_view, selected)
        if table.empty:
            st.info("Select at least one numeric column.")
        else:
            st.dataframe(table)
        st.subheader("Categorical columns")
        selected = pick_columns("Categorical columns", categorical, default=categorical[:10], key="eda_cat")
        table = eda.categorical_summary(df_view, selected)
        if table.empty:
            st.info("Select at least one categorical column.")
        else:
            st.dataframe(table)

    with tabs[1]:
        col = st.selectbox("Column", list(df_view.columns), key="freq_col")
        top_n = st.slider("Show top N values", 5, 50, 15, key="freq_top")
        if eda.is_multivalue(df_view[col]):
            st.caption("This column contains several choices separated by ';'. Each choice is counted separately.")
            table = eda.multivalue_frequency(df_view, col, top_n=top_n)
            chart_value = "% of respondents"
        else:
            table = eda.frequency_table(df_view, col, top_n=top_n)
            chart_value = "count"
        st.dataframe(table)
        if not table.empty:
            st.bar_chart(table.set_index("value")[chart_value])

    with tabs[2]:
        groups = pick_columns("Group by", list(df_view.columns), key="gb_groups")
        values = pick_columns("Numeric columns to aggregate", numeric, key="gb_values")
        aggs = pick_columns("Aggregations", ["mean", "median", "sum", "count", "min", "max", "std", "nunique"], default=["mean", "count"], key="gb_aggs")
        if groups and values and aggs:
            try:
                result = eda.group_aggregate(df_view, groups, values, aggs)
            except Exception as exc:
                st.error(f"Could not aggregate: {exc}")
            else:
                sort_col = st.selectbox("Sort by", list(result.columns), index=min(len(groups), len(result.columns) - 1), key="gb_sort")
                st.dataframe(result.sort_values(sort_col, ascending=False).head(500))
        else:
            st.info("Choose at least one grouping column, one numeric column and one aggregation.")

    with tabs[3]:
        if len(numeric) < 2:
            st.info("At least two numeric columns are needed.")
        else:
            method = st.selectbox("Method", ["pearson", "spearman", "kendall"], key="corr_method")
            columns = pick_columns("Columns", numeric, default=numeric[:12], key="corr_cols")
            if len(columns) >= 2:
                corr = eda.correlation_matrix(df_view, columns, method)
                st.dataframe(corr.round(3))
                st.markdown("**Strongest pairs**")
                st.dataframe(eda.top_correlations(corr, 10))
                try:
                    show_figure(visualization.correlation_heatmap(df_view, columns, method), "eda_correlation", "Correlation heatmap")
                except visualization.ChartError as exc:
                    st.warning(str(exc))

    with tabs[4]:
        row = st.columns(2)
        x = row[0].selectbox("Column 1", list(df_view.columns), key="rel_x")
        y = row[1].selectbox("Column 2", list(df_view.columns), index=min(1, df_view.shape[1] - 1), key="rel_y")
        if x == y:
            st.info("Select two different columns.")
        else:
            try:
                result = eda.relationship(df_view, x, y)
            except Exception as exc:
                st.warning(f"Could not analyse this pair: {exc}")
            else:
                st.markdown(f"**{result['kind']}** (n = {result['n']:,})")
                if result["summary"]:
                    st.dataframe(pd.DataFrame({"statistic": list(result["summary"].keys()), "value": [str(v) for v in result["summary"].values()]}))
                if result["table"] is not None:
                    st.dataframe(result["table"])
                try:
                    kind = result["kind"]
                    if kind == "numeric vs numeric":
                        fig = visualization.scatter_plot(df_view, x, y, regression=True)
                    elif kind == "categorical vs numeric":
                        category, value = (y, x) if is_numeric(df_view[x]) else (x, y)
                        fig = visualization.box_plot(df_view, value, category)
                    else:
                        fig = visualization.bar_chart(df_view, x, hue=y, top_n=8)
                    show_figure(fig, "eda_relationship", f"Relationship: {x} and {y}")
                except visualization.ChartError as exc:
                    st.warning(str(exc))


def _chart_options(df, chart_type):
    """Widgets for the chosen chart type -> options dict."""
    columns = list(df.columns)
    numeric = profiling.numeric_columns(df)
    low_card = [c for c in columns if df[c].nunique(dropna=True) <= 30]
    options = {}
    if chart_type == "Histogram":
        options["x"] = st.selectbox("Column", columns, key="v_hist_x")
        row = st.columns(3)
        options["bins"] = row[0].slider("Bins", 5, 100, 30, key="v_hist_bins")
        options["kde"] = row[1].checkbox("Show density curve", True, key="v_hist_kde")
        hue = row[2].selectbox("Colour by (optional)", ["(none)"] + low_card, key="v_hist_hue")
        options["hue"] = None if hue == "(none)" else hue
    elif chart_type == "Bar Chart":
        row = st.columns(3)
        options["x"] = row[0].selectbox("Categories (X)", columns, key="v_bar_x")
        y = row[1].selectbox("Values (Y, optional)", ["(count)"] + numeric, key="v_bar_y")
        options["y"] = None if y == "(count)" else y
        options["agg"] = row[2].selectbox("Aggregation", visualization.AGGREGATIONS, key="v_bar_agg")
        row = st.columns(3)
        options["top_n"] = row[0].slider("Top categories", 3, 40, 15, key="v_bar_top")
        options["horizontal"] = row[1].checkbox("Horizontal", key="v_bar_h")
        hue = row[2].selectbox("Split by (optional)", ["(none)"] + low_card, key="v_bar_hue")
        options["hue"] = None if hue == "(none)" else hue
    elif chart_type == "Pie Chart":
        row = st.columns(2)
        options["x"] = row[0].selectbox("Category", columns, key="v_pie_x")
        options["top_n"] = row[1].slider("Top categories", 2, 15, 8, key="v_pie_top")
    elif chart_type == "Box Plot":
        row = st.columns(3)
        options["y"] = row[0].selectbox("Numeric column", numeric, key="v_box_y") if numeric else None
        x = row[1].selectbox("Group by (optional)", ["(none)"] + low_card, key="v_box_x")
        options["x"] = None if x == "(none)" else x
        options["top_n"] = row[2].slider("Top categories", 2, 20, 10, key="v_box_top")
    elif chart_type == "Scatter Plot":
        row = st.columns(3)
        if len(numeric) >= 2:
            options["x"] = row[0].selectbox("X (numeric)", numeric, key="v_sc_x")
            options["y"] = row[1].selectbox("Y (numeric)", numeric, index=1, key="v_sc_y")
        hue = row[2].selectbox("Colour by (optional)", ["(none)"] + low_card, key="v_sc_hue")
        options["hue"] = None if hue == "(none)" else hue
        row = st.columns(2)
        options["sample"] = row[0].slider("Max points", 500, 20000, 5000, 500, key="v_sc_sample")
        options["regression"] = row[1].checkbox("Show regression line", key="v_sc_reg")
    elif chart_type == "Line Chart":
        row = st.columns(4)
        preferred = profiling.datetime_columns(df) + [c for c in numeric if not looks_like_identifier(df[c], c)]
        options["x"] = row[0].selectbox("X", preferred + [c for c in columns if c not in preferred], key="v_ln_x")
        options["y"] = row[1].selectbox("Y (numeric)", numeric, key="v_ln_y") if numeric else None
        options["agg"] = row[2].selectbox("Aggregation", ["mean", "median", "sum", "min", "max"], key="v_ln_agg")
        hue = row[3].selectbox("Split by (optional)", ["(none)"] + low_card, key="v_ln_hue")
        options["hue"] = None if hue == "(none)" else hue
    elif chart_type == "Correlation Heatmap":
        row = st.columns(2)
        chosen = row[0].multiselect("Numeric columns", numeric, default=numeric[:12], key="v_hm_cols")
        options["columns"] = [c for c in chosen if c in numeric]
        options["method"] = row[1].selectbox("Method", ["pearson", "spearman", "kendall"], key="v_hm_method")
    return options


def page_visualization(df, df_view):
    state = st.session_state
    st.title("Visualization")
    if need_data():
        return
    if len(df_view) != len(df):
        st.caption(f"Filters are active: plotting {len(df_view):,} of {len(df):,} rows.")
    chart_type = st.selectbox("Chart type", visualization.CHART_TYPES, key="v_type")
    options = _chart_options(df_view, chart_type)
    try:
        fig = visualization.make_chart(df_view, chart_type, **options)
    except visualization.ChartError as exc:
        st.warning(str(exc))
        return
    except Exception as exc:
        st.error(f"The chart could not be drawn: {exc}")
        return
    title = st.text_input("Figure title for the report", f"{chart_type}", key="v_title")
    show_figure(fig, f"chart_{chart_type.replace(' ', '_').lower()}", title)
    if state.figures:
        st.caption(f"{len(state.figures)} figure(s) are waiting in the report. Manage them in Export & Download.")


def page_preprocessing(df, df_view):
    state = st.session_state
    st.title("Data Preprocessing")
    if need_data():
        return
    show_flash()
    st.caption("Preprocessing works on a separate copy of the cleaned data, so the cleaned dataset stays untouched.")
    if state.df_prep is None:
        state.df_prep = df.copy()
    prep = state.df_prep
    row = st.columns(3)
    row[0].metric("Rows", f"{prep.shape[0]:,}")
    row[1].metric("Columns", prep.shape[1])
    row[2].metric("Missing cells", int(prep.isna().sum().sum()))
    if st.button("Start again from the current cleaned data", key="prep_reset"):
        state.df_prep = df.copy()
        state.prep_log = []
        rerun()

    def apply_prep(new_df, messages):
        state.df_prep = new_df
        state.prep_log.extend(messages if isinstance(messages, list) else [messages])
        state.flash.extend(messages if isinstance(messages, list) else [messages])
        state.report = None
        rerun()

    tabs = st.tabs(["Missing data", "Label Encoding", "One-Hot Encoding", "Scaling", "Result"])
    numeric = profiling.numeric_columns(prep)
    categorical = [c for c in prep.columns if not is_numeric(prep[c])]

    with tabs[0]:
        with_missing = prep.columns[prep.isna().any()].tolist()
        if not with_missing:
            st.success("No missing values in the preprocessing dataset.")
        else:
            st.dataframe(cleaning.detect_missing(prep).query("missing > 0"))
            row = st.columns(2)
            numeric_strategy = row[0].selectbox("Numeric strategy", NUMERIC_STRATEGIES, key="pp_num")
            categorical_strategy = row[1].selectbox("Categorical strategy", CATEGORICAL_STRATEGIES, key="pp_cat")
            columns = pick_columns("Columns", with_missing, default=with_missing, key="pp_cols")
            if st.button("Apply", key="pp_apply_missing"):
                try:
                    new_df, log, _ = cleaning.handle_missing(prep, numeric_strategy, categorical_strategy, columns)
                except Exception as exc:
                    st.error(f"Could not handle missing values: {exc}")
                else:
                    apply_prep(new_df, log)

    with tabs[1]:
        columns = pick_columns("Categorical columns to label-encode", categorical, key="le_cols")
        keep_missing = st.checkbox("Keep missing values as NaN (otherwise they become -1)", True, key="le_keep")
        if st.button("Apply Label Encoding", key="le_apply") and columns:
            new_df, message, mapping = preprocessing.label_encode(prep, columns, keep_missing)
            state.last_mapping = mapping
            apply_prep(new_df, message)
        mapping = getattr(state, "last_mapping", None)
        if mapping is not None and not mapping.empty:
            with st.expander("Last label mapping"):
                st.dataframe(mapping)

    with tabs[2]:
        columns = pick_columns("Categorical columns to one-hot encode", categorical, key="oh_cols")
        row = st.columns(3)
        drop_first = row[0].checkbox("Drop the first category", key="oh_drop")
        dummy_na = row[1].checkbox("Add a column for missing values", key="oh_na")
        limit = row[2].number_input("Keep only the N most common categories (0 = all)", 0, 200, 0, key="oh_limit")
        for col in columns:
            if prep[col].nunique() > preprocessing.HIGH_CARDINALITY_WARNING and not limit:
                st.warning(f"'{col}' has {prep[col].nunique()} categories - consider limiting the categories.")
        if st.button("Apply One-Hot Encoding", key="oh_apply") and columns:
            new_df, message, _ = preprocessing.one_hot_encode(prep, columns, drop_first, int(limit) or None, dummy_na)
            apply_prep(new_df, message)
        st.markdown("**Multi-select columns (values separated by ';')**")
        multi = [c for c in categorical if eda.is_multivalue(prep[c])]
        if multi:
            row = st.columns(3)
            multi_col = row[0].selectbox("Column", multi, key="mh_col")
            top_n = row[1].number_input("Number of choices", 2, 60, 15, key="mh_top")
            drop_original = row[2].checkbox("Drop the original column", True, key="mh_drop")
            if st.button("Apply multi-hot encoding", key="mh_apply"):
                new_df, message, _ = preprocessing.multi_hot_encode(prep, multi_col, ";", int(top_n), drop_original=drop_original)
                apply_prep(new_df, message)
        else:
            st.caption("No multi-valued text columns were detected.")

    with tabs[3]:
        method = st.radio("Scaler", ["StandardScaler", "MinMaxScaler"], key="sc_method", horizontal=True)
        columns = pick_columns("Numeric columns to scale", numeric, key="sc_cols")
        feature_range = (0.0, 1.0)
        if method == "MinMaxScaler":
            row = st.columns(2)
            feature_range = (row[0].number_input("Range minimum", value=0.0, key="sc_min"), row[1].number_input("Range maximum", value=1.0, key="sc_max"))
        if prep[columns].isna().any().any() if columns else False:
            st.warning("Some selected columns contain missing values. They are ignored when fitting and stay missing.")
        if st.button("Apply scaling", key="sc_apply") and columns:
            try:
                new_df, message, params = preprocessing.scale(prep, columns, "standard" if method == "StandardScaler" else "minmax", feature_range)
            except Exception as exc:
                st.error(str(exc))
            else:
                state.last_scaling = params
                apply_prep(new_df, message)
        params = getattr(state, "last_scaling", None)
        if params is not None:
            with st.expander("Last scaler parameters"):
                st.dataframe(params)

    with tabs[4]:
        st.dataframe(prep.head(50))
        if state.prep_log:
            for index, entry in enumerate(state.prep_log, start=1):
                st.write(f"{index}. {entry}")
        st.caption("Download the preprocessed dataset from Export & Download.")


def page_export(df, df_view):
    state = st.session_state
    st.title("Export & Download")
    if need_data():
        return
    st.subheader("1. Dataset")
    choices = ["Cleaned dataset", "Original dataset"]
    if state.df_prep is not None:
        choices.insert(1, "Preprocessed dataset")
    which = st.selectbox("Dataset to export", choices, key="ex_which")
    export_df = {"Cleaned dataset": state.df, "Preprocessed dataset": state.df_prep, "Original dataset": state.df_raw}[which]
    st.caption(f"{export_df.shape[0]:,} rows x {export_df.shape[1]} columns")
    base = Path(state.filename).stem or "dataset"
    suffix = which.split()[0].lower()
    cache = state.setdefault("exports", {})
    row = st.columns(2)
    for column, label, extension, mime in [
        (row[0], "CSV", "csv", "text/csv"),
        (row[1], "Excel", "xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ]:
        cache_key = (which, state.version, state.dataset_id, extension)
        if extension == "xlsx" and export_df.shape[0] > 1_000_000:
            column.info("Excel supports at most about 1,000,000 rows - use CSV.")
        elif cache_key in cache:
            column.download_button(f"Download {label}", cache[cache_key], f"{base}_{suffix}.{extension}", mime, key=f"dl_{extension}")
        elif column.button(f"Prepare {label} file", key=f"prep_{extension}"):
            with st.spinner(f"Creating the {label} file..."):
                cache[cache_key] = reporting.csv_bytes(export_df) if extension == "csv" else reporting.excel_bytes(export_df)
            rerun()

    st.subheader("2. Analysis report")
    notes = st.text_area("Notes to include in the report (optional)", key="ex_notes")
    fmt = st.radio("Report format", ["PDF", "HTML", "Markdown"], horizontal=True, key="ex_fmt")
    if st.button("Generate report", key="ex_generate"):
        with st.spinner("Building the report..."):
            try:
                log = state.log + state.prep_log
                sections = reporting.build_analysis_sections(state.df_raw, state.df, log, state.figures, notes, state.filename)
                title = f"Data Analysis Report - {state.filename}"
                if fmt == "PDF":
                    state.report = (reporting.render_pdf(title, sections), f"{base}_report.pdf", "application/pdf")
                elif fmt == "HTML":
                    state.report = (reporting.render_html(title, sections).encode("utf-8"), f"{base}_report.html", "text/html")
                else:
                    state.report = (reporting.render_markdown(title, sections).encode("utf-8"), f"{base}_report.md", "text/markdown")
            except Exception as exc:
                st.error(f"The report could not be generated: {exc}")
    if state.report:
        data, name, mime = state.report
        st.download_button(f"Download {name}", data, name, mime, key="dl_report")

    st.subheader("3. Data quality report")
    quality = cached_quality(state.df, state.version)
    st.write(f"Quality score of the current cleaned data: **{quality['score']} / 100**")
    st.download_button("Download issues list (CSV)", reporting.csv_bytes(quality["issues"]), f"{base}_quality_issues.csv", "text/csv", key="dl_quality")

    st.subheader("4. Visualizations")
    if not state.figures:
        st.info("No figure was added yet. Use 'Add to report' on the Visualization page.")
    else:
        for index, (title, png) in enumerate(state.figures):
            with st.expander(f"{index + 1}. {title}"):
                st.image(png)
                if st.button("Remove", key=f"rm_fig_{index}"):
                    state.figures.pop(index)
                    state.report = None
                    rerun()
        st.download_button("Download all figures (ZIP)", reporting.figures_zip(state.figures), f"{base}_figures.zip", "application/zip", key="dl_figs")


def page_survey(df, df_view):
    state = st.session_state
    st.title("Survey Q&A - Stack Overflow Developer Survey 2026")
    if need_data():
        return
    if not survey_questions.is_survey_dataset(state.df_raw):
        st.info("This page answers the 22 analysis questions of the Stack Overflow Developer Survey dataset. "
                "Load that dataset (use 'Load sample dataset') to see the answers. The other pages work with any dataset.")
        return
    st.caption("The survey is cleaned with the platform's own cleaning functions and every answer is computed from the data.")
    if st.button("Run the 22-question analysis", key="sv_run") or state.survey is not None:
        if state.survey is None:
            with st.spinner("Cleaning the survey and computing the answers..."):
                try:
                    state.survey = survey_questions.run_survey_analysis(state.df_raw)
                except Exception as exc:
                    st.error(f"The analysis failed: {exc}")
                    return
        results = state.survey
        with st.expander("Cleaning applied before answering"):
            for index, entry in enumerate(results.log, start=1):
                st.write(f"{index}. {entry}")
            st.write(f"Rows: {results.stats['rows_raw']:,} loaded -> {results.stats['rows_clean']:,} after cleaning.")
        if st.button("Use the cleaned survey as the working dataset", key="sv_use"):
            commit(results.cleaned.copy(), ["Applied the survey cleaning recipe (" + "; ".join(results.log[:3]) + "; ...)"])
        for item in results.items:
            with st.expander(f"{item['id']} - {item['question']}"):
                st.markdown(f"**Answer.** {item['answer']}")
                if item["table"] is not None:
                    st.dataframe(item["table"])
                if item["figure"]:
                    st.image(item["figure"])
                for caption, table in item["extra_tables"]:
                    st.markdown(f"*{caption}*")
                    st.dataframe(table)
        if st.button("Prepare the Q&A report (PDF)", key="sv_pdf"):
            with st.spinner("Building the PDF..."):
                sections = survey_questions.results_to_sections(results)
                state.survey_pdf = reporting.render_pdf("Stack Overflow Developer Survey 2026 - Answers to the Analysis Questions", sections)
        if getattr(state, "survey_pdf", None):
            st.download_button("Download the Q&A report", state.survey_pdf, "Survey_Questions_Answers.pdf", "application/pdf", key="sv_dl")


# =========================================================================== main
def main():
    st.set_page_config(page_title="Data Analysis Platform", layout="wide")
    init_state()
    sidebar_data_loading()
    state = st.session_state
    page = st.sidebar.radio("Section", PAGES, key="page")
    df = state.df
    rules = sidebar_filters(df) if df is not None else []
    df_view = filtering.apply_filters(df, rules) if df is not None else None
    handlers = {
        "Dashboard": page_dashboard, "Data Explorer": page_explorer, "Data Cleaning": page_cleaning,
        "Exploratory Data Analysis": page_eda, "Visualization": page_visualization,
        "Data Preprocessing": page_preprocessing, "Export & Download": page_export, "Survey Q&A": page_survey,
    }
    handlers[page](df, df_view)


if __name__ == "__main__":
    main()
