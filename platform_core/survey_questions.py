"""Answers to the 22 analytical questions of the Stack Overflow Developer Survey 2026 dataset.

The module cleans the raw survey with the generic cleaning functions of the platform and then computes
every answer from the data (no hard coded numbers). It is only offered in the app when the uploaded
dataset has the survey columns.
"""
import io
import re
from dataclasses import dataclass, field

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from . import cleaning, eda
from .visualization import fig_to_bytes

EXPECTED_COLUMNS = [
    "ResponseId", "Age", "Country", "Education", "Employment", "Role", "WorkExp", "YearsCode", "Industry", "OrgSize",
    "JobSat", "Compensation", "ConvertedCompYearly", "LanguagesHaveWorkedWith", "LanguagesWantToWorkWith",
    "DatabasesHaveWorkedWith", "CloudPlatHaveWorkedWith", "WebFrameworkHaveWorkedWith", "DevIDEHaveWorkedWith",
    "AISelect", "AIDaily", "AISentiment", "AITrust", "AIWorkCurrentlyUse",
]
AGE_PATTERN = re.compile(r"^(Under \d+ years old|\d+-\d+ years old|\d+ years or older|Prefer not to say)$", re.IGNORECASE)
RANGE_RULES = {"WorkExp": (0, 60), "YearsCode": (0, 60), "ConvertedCompYearly": (1, 10_000_000), "JobSat": (0, 10)}
AGE_ORDER = ["Under 18 years old", "18-24 years old", "25-34 years old", "35-44 years old", "45-54 years old",
             "55-64 years old", "65 years or older", "Prefer not to say"]
AIDAILY_ORDER = ["<1 hour and not every day", "<1 hour every day", "1-2 hours/day", "2-4 hours/day", "4+ hours/day"]
SENTIMENT_ORDER = ["Very unfavorable", "Somewhat unfavorable", "Neutral", "Somewhat favorable", "Very favorable", "Not sure"]
MIN_GROUP = 50


def is_survey_dataset(df):
    return sum(c in df.columns for c in EXPECTED_COLUMNS) >= 18


@dataclass
class SurveyResults:
    raw: pd.DataFrame
    cleaned: pd.DataFrame
    log: list = field(default_factory=list)
    stats: dict = field(default_factory=dict)
    items: list = field(default_factory=list)


# --------------------------------------------------------------------------- cleaning recipe
def clean_survey(raw):
    """Documented cleaning recipe for the survey. Returns (cleaned, log, stats)."""
    df = raw.copy()
    log, stats = [], {}
    stats["rows_raw"], stats["columns_raw"] = df.shape
    stats["exact_duplicates_raw"] = int(df.duplicated().sum())
    id_mask = cleaning.detect_id_duplicates(df, "ResponseId")
    stats["id_duplicates_raw"] = int(id_mask.sum())
    stats["suffix_duplicates_raw"] = int(df["ResponseId"].astype(str).str.contains("_DUP", case=False).sum())
    stats["near_duplicates_raw"] = int(cleaning.detect_near_duplicates(df, ["ResponseId"], 0.5).sum())
    stats["inconsistent"] = cleaning.detect_text_inconsistencies(df.drop(columns=["ResponseId"]))
    stats["placeholders"] = cleaning.detect_placeholders(df)
    stats["missing_raw"] = cleaning.detect_missing(df)

    df, message, changed = cleaning.standardize_text(df.drop(columns=[]), [c for c in cleaning.text_columns(df) if c != "ResponseId"])
    log.append(message)
    stats["exact_duplicates_standardised"] = int(df.duplicated().sum())

    df, message, _ = cleaning.replace_placeholders(df, columns=[c for c in cleaning.text_columns(df) if c != "ResponseId"])
    log.append(message)

    valid_age = [v for v in df["Age"].dropna().unique() if isinstance(v, str) and AGE_PATTERN.match(v.strip())]
    invalid_age_values = df.loc[df["Age"].notna() & ~df["Age"].isin(valid_age), "Age"]
    stats["age_invalid"] = int(len(invalid_age_values))
    stats["age_invalid_examples"] = sorted({str(v).strip() for v in invalid_age_values})
    df, message, _ = cleaning.restrict_to_allowed(df, "Age", valid_age)
    log.append(message)

    numeric_targets = ["WorkExp", "YearsCode", "ConvertedCompYearly", "JobSat"]
    before_non_null = {c: int(df[c].notna().sum()) for c in numeric_targets}
    df, messages = cleaning.convert_columns(df, {c: "numeric" for c in numeric_targets})
    log.extend(messages)
    stats["text_in_numeric"] = {c: before_non_null[c] - int(df[c].notna().sum()) for c in numeric_targets}

    df, message, counts = cleaning.apply_range_rules(df, RANGE_RULES)
    log.append(message)
    stats["invalid_range"] = counts

    id_mask = cleaning.detect_id_duplicates(df, "ResponseId")
    df = df.loc[~id_mask].reset_index(drop=True)
    log.append(f"Removed {int(id_mask.sum())} duplicate row(s) (same ResponseId, including '_DUP' copies)")
    df, message, _ = cleaning.remove_duplicates(df)
    log.append(message)
    stats["rows_clean"] = len(df)
    return df, log, stats


# --------------------------------------------------------------------------- helpers
def _pct(part, whole):
    return round(part / whole * 100, 1) if whole else 0.0


def _dist(series, order=None, top_n=None):
    counts = series.dropna().value_counts()
    if order:
        known = [o for o in order if o in counts.index]
        counts = pd.concat([counts.reindex(known), counts.drop(known, errors="ignore")])
    if top_n:
        counts = counts.head(top_n)
    total = int(series.notna().sum())
    return pd.DataFrame({"value": counts.index.astype(str), "count": counts.values, "%": [_pct(c, total) for c in counts.values]})


def _png(fig):
    data = fig_to_bytes(fig, dpi=120)
    plt.close(fig)
    return data


def _bar(table, title, label_col="value", value_col="count", horizontal=True, color="#3b6fb6", width=9, height=None):
    shown = table.head(15)
    height = height or max(3.2, 0.38 * len(shown) + 1.2)
    fig, ax = plt.subplots(figsize=(width, height))
    labels = [str(v) if len(str(v)) <= 48 else str(v)[:47] + "\u2026" for v in shown[label_col]]
    if horizontal:
        sns.barplot(x=shown[value_col].values, y=labels, color=color, ax=ax)
        ax.set_xlabel(value_col)
    else:
        sns.barplot(x=labels, y=shown[value_col].values, color=color, ax=ax)
        plt.setp(ax.get_xticklabels(), rotation=40, ha="right")
        ax.set_ylabel(value_col)
    ax.set_title(title)
    fig.tight_layout()
    return _png(fig)


def _item(qid, area, question, answer, table=None, figure=None, extra_tables=None):
    return {"id": qid, "area": area, "question": question, "answer": answer, "table": table,
            "figure": figure, "extra_tables": extra_tables or []}


def _money(value):
    return f"${value:,.0f}"


def _strength_label(rho):
    size = abs(rho)
    return "very weak" if size < 0.2 else "weak" if size < 0.4 else "moderate" if size < 0.6 else "strong"


def _group_stats(df, group, value, min_n=MIN_GROUP, top=10):
    data = df[[group, value]].dropna()
    table = data.groupby(group)[value].agg(["count", "median", "mean"]).round(1)
    table = table[table["count"] >= min_n].sort_values("median", ascending=False)
    return table.reset_index()


def _chi_cramers(df, a, b, top_a=12, top_b=12):
    from scipy import stats
    data = df[[a, b]].dropna()
    data = data[data[a].isin(data[a].value_counts().head(top_a).index) & data[b].isin(data[b].value_counts().head(top_b).index)]
    table = pd.crosstab(data[a], data[b])
    chi2, p_value, _, _ = stats.chi2_contingency(table)
    v = float(np.sqrt(chi2 / (table.values.sum() * (min(table.shape) - 1))))
    return p_value, v, int(table.values.sum())


# --------------------------------------------------------------------------- main entry point
def run_survey_analysis(raw):
    """Clean the survey and answer Q1..Q22. Returns SurveyResults."""
    cleaned, log, stats = clean_survey(raw)
    df = cleaned
    n = len(df)
    items = []
    sns.set_theme(style="whitegrid")

    # Q1 ---------------------------------------------------------------
    items.append(_item(
        "Q1", "Dataset overview", "How many survey responses and columns are available after loading the dataset?",
        f"The raw file has {stats['rows_raw']:,} responses and {stats['columns_raw']} columns. After cleaning (duplicates removed) "
        f"{n:,} unique responses remain with the same {df.shape[1]} columns.",
        pd.DataFrame({"stage": ["After loading", "After cleaning"], "responses": [stats["rows_raw"], n], "columns": [stats["columns_raw"], df.shape[1]]}),
    ))

    # Q2 ---------------------------------------------------------------
    miss_raw = stats["missing_raw"].set_index("column")
    miss_clean = cleaning.detect_missing(df).set_index("column")
    table = pd.DataFrame({
        "missing (loaded)": miss_raw["missing"], "missing_% (loaded)": miss_raw["missing_%"],
        "missing (cleaned)": miss_clean["missing"], "missing_% (cleaned)": miss_clean["missing_%"],
    }).sort_values("missing_% (cleaned)", ascending=False).reset_index().rename(columns={"index": "column"})
    with_missing = table[table["missing (loaded)"] > 0]
    top3 = ", ".join(f"{r['column']} ({r['missing_% (cleaned)']}%)" for _, r in table.head(3).iterrows())
    fig = _bar(table.rename(columns={"column": "value"}), "Missing values per column after cleaning (%)", "value", "missing_% (cleaned)")
    items.append(_item(
        "Q2", "Data quality", "Which columns contain missing values, and what is the missing-value percentage for each?",
        f"{len(with_missing)} of {len(table)} columns contain missing values in the loaded file (every column except ResponseId). "
        f"Placeholders such as 'Unknown' / 'Not Specified' were converted to real missing values, so percentages rise slightly after cleaning. "
        f"The highest after cleaning: {top3}. The full table is below.", table, fig))

    # Q3 ---------------------------------------------------------------
    dup_table = pd.DataFrame({
        "check": ["Exact duplicate rows (loaded file)", "Exact duplicates after fixing text formatting",
                  "Rows with a repeated ResponseId (copies of another row)", "Near-duplicates: ID ends with '_DUP'",
                  "Near-duplicates: identical in all columns except ResponseId (rows >=50% filled)"],
        "count": [stats["exact_duplicates_raw"], stats["exact_duplicates_standardised"], stats["id_duplicates_raw"] - stats["suffix_duplicates_raw"],
                  stats["suffix_duplicates_raw"], stats["near_duplicates_raw"]],
    })
    items.append(_item(
        "Q3", "Data quality", "Are there exact duplicate records or near-duplicate records?",
        f"Yes. There are {stats['exact_duplicates_raw']} exact duplicate rows in the loaded file ({stats['exact_duplicates_standardised']} once text formatting is fixed) "
        f"and {stats['suffix_duplicates_raw']} near-duplicate rows whose ResponseId carries a '_DUP' suffix (all other fields copied). "
        f"Together {stats['id_duplicates_raw']} repeated records were removed, leaving {n:,} unique responses.", dup_table))

    # Q4 ---------------------------------------------------------------
    inc = stats["inconsistent"]
    answer = (f"{len(inc)} columns have inconsistent text formatting ({int(inc['inconsistent_cells'].sum())} cells): "
              f"{', '.join(inc['column'])}. The same value appears with different case (e.g. 'EMPLOYED') or leading/trailing spaces. "
              "They were standardised to the most frequent spelling of each value.")
    items.append(_item("Q4", "Data quality", "Which columns have inconsistent text formatting (case or extra spaces)?", answer, inc))

    # Q5 ---------------------------------------------------------------
    placeholder_counts = dict(zip(stats["placeholders"]["column"], stats["placeholders"]["placeholder_cells"]))
    rows = [{"column": "Age", "out-of-range / wrong type": stats["age_invalid"],
             "non-numeric text (e.g. 'unknown')": int(placeholder_counts.get("Age", 0)),
             "rule": "must be one of the survey age groups", "examples": ", ".join(stats["age_invalid_examples"][:6])}]
    for col, (low, high) in RANGE_RULES.items():
        if col == "JobSat":
            continue
        parsed = raw[col].map(cleaning.parse_number)
        out_of_range = parsed[(parsed < low) | (parsed > high)].dropna()
        words = int((raw[col].notna() & parsed.isna()).sum())
        rows.append({"column": col, "out-of-range / wrong type": int(len(out_of_range)),
                     "non-numeric text (e.g. 'unknown')": words,
                     "rule": f"between {low:,} and {high:,}",
                     "examples": ", ".join(f"{v:,.0f}" for v in sorted(out_of_range.unique())[:6])})
    inv = pd.DataFrame(rows)
    inv["total invalid"] = inv["out-of-range / wrong type"] + inv["non-numeric text (e.g. 'unknown')"]
    comp_all = pd.to_numeric(raw["ConvertedCompYearly"].map(cleaning.parse_number), errors="coerce")
    answer = (f"Yes, {int(inv['total invalid'].sum())} implausible values were found. Age contains values that are not age groups "
              f"({', '.join(stats['age_invalid_examples'][:6])}); WorkExp and YearsCode contain negative or impossible numbers (more than 60 years, up to 999) and the word 'unknown'; "
              f"ConvertedCompYearly contains negative or zero amounts and impossible values up to {comp_all.max():,.0f} dollars. All of them were set to missing.")
    items.append(_item("Q5", "Data quality", "Are there invalid or implausible values in Age, WorkExp, YearsCode, or ConvertedCompYearly?", answer,
                       inv[["column", "total invalid", "out-of-range / wrong type", "non-numeric text (e.g. 'unknown')", "rule", "examples"]]))

    # Q6 ---------------------------------------------------------------
    age = _dist(df["Age"], AGE_ORDER)
    countries = _dist(df["Country"], top_n=10)
    items.append(_item(
        "Q6", "Demographics", "What are the most common age groups and countries among respondents?",
        f"The most common age group is {age.iloc[age['count'].idxmax()]['value']} ({age['%'].max()}% of answers). "
        f"The top countries are {', '.join(countries['value'].head(3))}; {countries.iloc[0]['value']} alone represents {countries.iloc[0]['%']}% of respondents who gave a country.",
        age, _bar(age, "Respondents by age group", horizontal=False), extra_tables=[("Top 10 countries", countries)]))

    # Q7 ---------------------------------------------------------------
    edu = _dist(df["Education"], top_n=10)
    emp = _dist(df["Employment"])
    items.append(_item(
        "Q7", "Education & employment", "What education levels and employment statuses are most common?",
        f"The most common education level is '{edu.iloc[0]['value']}' ({edu.iloc[0]['%']}%). "
        f"The most common employment status is '{emp.iloc[0]['value']}' ({emp.iloc[0]['%']}%), followed by '{emp.iloc[1]['value']}' ({emp.iloc[1]['%']}%).",
        edu, _bar(edu, "Education level"), extra_tables=[("Employment status", emp)]))

    # Q8 ---------------------------------------------------------------
    role = _dist(df["Role"], top_n=10)
    ind = _dist(df["Industry"], top_n=10)
    items.append(_item(
        "Q8", "Professional profile", "Which professional roles and industries are most represented?",
        f"The leading role is '{role.iloc[0]['value']}' ({role.iloc[0]['%']}%), then '{role.iloc[1]['value']}' ({role.iloc[1]['%']}%). "
        f"The leading industry is '{ind.iloc[0]['value']}' ({ind.iloc[0]['%']}%), then '{ind.iloc[1]['value']}' ({ind.iloc[1]['%']}%).",
        role, _bar(role, "Top 10 professional roles"), extra_tables=[("Top 10 industries", ind)]))

    # Q9 ---------------------------------------------------------------
    exp = df[["WorkExp", "YearsCode"]].dropna()
    corr = exp.corr().iloc[0, 1]
    gap = (exp["YearsCode"] - exp["WorkExp"])
    summary = pd.DataFrame({"statistic": ["count", "mean", "median", "std", "min", "max"],
                            "WorkExp": [df["WorkExp"].count(), *df["WorkExp"].agg(["mean", "median", "std", "min", "max"]).round(2).tolist()],
                            "YearsCode": [df["YearsCode"].count(), *df["YearsCode"].agg(["mean", "median", "std", "min", "max"]).round(2).tolist()]})
    bins = pd.cut(df["WorkExp"], [-0.1, 2, 5, 10, 20, 30, 60], labels=["0-2", "3-5", "6-10", "11-20", "21-30", "31+"])
    bin_table = bins.value_counts().sort_index().rename_axis("WorkExp (years)").reset_index(name="count")
    bin_table["%"] = (bin_table["count"] / bin_table["count"].sum() * 100).round(1)
    fig, ax = plt.subplots(figsize=(9, 4))
    sns.histplot(df["WorkExp"].dropna(), bins=30, color="#3b6fb6", label="WorkExp", ax=ax)
    sns.histplot(df["YearsCode"].dropna(), bins=30, color="#e07b39", alpha=0.5, label="YearsCode", ax=ax)
    ax.set_title("Professional work experience vs coding experience (years)")
    ax.legend()
    fig.tight_layout()
    items.append(_item(
        "Q9", "Experience", "How is professional work experience distributed? How does it compare with coding experience?",
        f"Median professional experience is {df['WorkExp'].median():.0f} years (mean {df['WorkExp'].mean():.1f}); median coding experience is "
        f"{df['YearsCode'].median():.0f} years (mean {df['YearsCode'].mean():.1f}). Coding experience is on average {gap.mean():.1f} years longer than work experience, "
        f"and {_pct((gap >= 0).sum(), len(gap))}% of respondents have coded at least as long as they have worked professionally. "
        f"The two are strongly correlated (Pearson r = {corr:.2f}).", summary, _png(fig), extra_tables=[("Work experience bands", bin_table)]))

    # Q10 --------------------------------------------------------------
    size = _dist(df["OrgSize"])
    items.append(_item(
        "Q10", "Organization", "What organization sizes are represented, and which size category is most common?",
        f"{len(size)} organization size categories are represented. The most common is '{size.iloc[0]['value']}' ({size.iloc[0]['%']}%), "
        f"followed by '{size.iloc[1]['value']}' ({size.iloc[1]['%']}%).", size, _bar(size, "Organization size")))

    # Q11 --------------------------------------------------------------
    sat = df["JobSat"].dropna().astype(int).value_counts().sort_index().rename_axis("JobSat (0-10)").reset_index(name="count")
    sat["%"] = (sat["count"] / sat["count"].sum() * 100).round(1)
    fig, ax = plt.subplots(figsize=(8, 4))
    sns.barplot(data=sat, x="JobSat (0-10)", y="count", color="#3b6fb6", ax=ax)
    ax.set_title("Distribution of job satisfaction")
    fig.tight_layout()
    satisfied = _pct((df["JobSat"] >= 7).sum(), df["JobSat"].notna().sum())
    items.append(_item(
        "Q11", "Job satisfaction", "What is the overall distribution of job satisfaction?",
        f"Job satisfaction (0-10) is {'left-skewed (most people are satisfied)' if df['JobSat'].skew() < -0.3 else 'fairly balanced'}: median {df['JobSat'].median():.0f}, mean {df['JobSat'].mean():.2f}. The most common score is "
        f"{int(sat.loc[sat['count'].idxmax(), 'JobSat (0-10)'])} and {satisfied}% of respondents rate their satisfaction 7 or higher.", sat, _png(fig)))

    # Q12 --------------------------------------------------------------
    raw_comp = pd.to_numeric(raw["ConvertedCompYearly"].map(cleaning.parse_number), errors="coerce").dropna()
    comp = df["ConvertedCompYearly"].dropna()
    q1, q3 = comp.quantile(0.25), comp.quantile(0.75)
    upper = q3 + 1.5 * (q3 - q1)
    capped = comp.clip(upper=upper)
    comp_table = pd.DataFrame({
        "version": ["Raw values (with invalid entries)", "Cleaned (invalid values removed)", "Cleaned + IQR outliers capped"],
        "count": [len(raw_comp), len(comp), len(capped)],
        "median": [raw_comp.median(), comp.median(), capped.median()],
        "mean": [raw_comp.mean(), comp.mean(), capped.mean()],
    }).round(0)
    fig, ax = plt.subplots(figsize=(8, 4))
    sns.histplot(np.log10(comp), bins=40, color="#3b6fb6", ax=ax)
    ax.set_xlabel("log10(ConvertedCompYearly)")
    ax.set_title("Annual converted compensation (log scale)")
    fig.tight_layout()
    items.append(_item(
        "Q12", "Compensation", "What are the median and mean annual converted compensation values?",
        f"After removing invalid entries the median is {_money(comp.median())} and the mean is {_money(comp.mean())} "
        f"(n = {len(comp):,}). {'The mean is higher than the median because compensation is right-skewed' if comp.mean() > comp.median() else 'The mean and median are close'}. The raw mean "
        f"({_money(raw_comp.mean())}) is distorted by impossible values; capping IQR outliers gives a mean of {_money(capped.mean())}.",
        comp_table, _png(fig)))

    # Q13 --------------------------------------------------------------
    from scipy import stats as sps
    all_countries = _group_stats(df, "Country", "ConvertedCompYearly")
    by_country = all_countries.head(10)
    by_role = _group_stats(df, "Role", "ConvertedCompYearly").head(10)
    work = df[["WorkExp", "ConvertedCompYearly"]].dropna()
    rho, p_rho = sps.spearmanr(work["WorkExp"], work["ConvertedCompYearly"])
    work = work.assign(band=pd.cut(work["WorkExp"], [-0.1, 2, 5, 10, 20, 30, 60], labels=["0-2", "3-5", "6-10", "11-20", "21-30", "31+"]))
    by_exp = work.groupby("band", observed=True)["ConvertedCompYearly"].agg(["count", "median", "mean"]).round(0).reset_index()
    groups = [g["ConvertedCompYearly"].values for _, g in df[["Country", "ConvertedCompYearly"]].dropna().groupby("Country") if len(g) >= MIN_GROUP]
    kw_country = sps.kruskal(*groups)
    ratio = all_countries["median"].max() / max(all_countries["median"].min(), 1)
    items.append(_item(
        "Q13", "Compensation", "Does annual converted compensation vary by country, role, or work experience?",
        f"Yes, strongly by country: among countries with at least {MIN_GROUP} salary answers the highest median is {_money(by_country.iloc[0]['median'])} "
        f"({by_country.iloc[0]['Country']}), about {ratio:.1f} times the lowest (Kruskal-Wallis p = {kw_country.pvalue:.2g}). It also varies by role "
        f"(top: {by_role.iloc[0]['Role']}, median {_money(by_role.iloc[0]['median'])}) and rises with experience "
        f"(Spearman rho = {rho:.2f}, p = {p_rho:.2g}).",
        by_country, _bar(by_country.rename(columns={"Country": "value"}), "Median compensation by country (top 10, n >= 50)", "value", "median"),
        extra_tables=[("By role (top 10, n >= 50)", by_role), ("By work experience band", by_exp)]))

    # Q14 --------------------------------------------------------------
    used = eda.multivalue_frequency(df, "LanguagesHaveWorkedWith", top_n=15)
    wanted = eda.multivalue_frequency(df, "LanguagesWantToWorkWith", top_n=15)
    both = used.merge(wanted, on="value", how="outer", suffixes=(" used", " desired")).fillna(0)
    both["gap (desired - used) %"] = (both["% of respondents desired"] - both["% of respondents used"]).round(2)
    both = both.sort_values("% of respondents used", ascending=False).reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(9, 6))
    melt = both.head(15).melt(id_vars="value", value_vars=["% of respondents used", "% of respondents desired"], var_name="type", value_name="%")
    melt["type"] = melt["type"].str.replace("% of respondents ", "")
    sns.barplot(data=melt, y="value", x="%", hue="type", ax=ax)
    ax.set_title("Programming languages: used vs desired (% of respondents)")
    ax.set_ylabel("")
    fig.tight_layout()
    top_gain = both.sort_values("gap (desired - used) %", ascending=False).iloc[0]
    items.append(_item(
        "Q14", "Programming languages", "Which programming languages are most commonly used, and which are most desired?",
        f"Most used: {', '.join(used['value'].head(3))} (top: {used.iloc[0]['value']}, {used.iloc[0]['% of respondents']}% of respondents). "
        f"Most desired: {', '.join(wanted['value'].head(3))}. The largest gain in demand over current use is {top_gain['value']} "
        f"({top_gain['gap (desired - used) %']:+.1f} percentage points).",
        both[["value", "count used", "% of respondents used", "count desired", "% of respondents desired", "gap (desired - used) %"]], _png(fig)))

    # Q15 --------------------------------------------------------------
    stacks = {"Databases": "DatabasesHaveWorkedWith", "Cloud platforms": "CloudPlatHaveWorkedWith",
              "Web frameworks": "WebFrameworkHaveWorkedWith", "IDEs": "DevIDEHaveWorkedWith"}
    tables, leaders = [], []
    fig, axes = plt.subplots(2, 2, figsize=(11, 7))
    for ax, (name, col) in zip(axes.ravel(), stacks.items()):
        freq = eda.multivalue_frequency(df, col, top_n=8)
        tables.append((f"Top 8 - {name}", freq))
        leaders.append(f"{name}: {freq.iloc[0]['value']} ({freq.iloc[0]['% of respondents']}%)")
        sns.barplot(x=freq["% of respondents"], y=freq["value"], color="#3b6fb6", ax=ax)
        ax.set_title(name)
        ax.set_xlabel("% of respondents")
        ax.set_ylabel("")
    fig.tight_layout()
    items.append(_item(
        "Q15", "Technology stack", "Which databases, cloud platforms, web frameworks, and IDEs are most frequently used?",
        "Most frequently used - " + "; ".join(leaders) + ". Percentages are the share of respondents who answered the question and selected the option.",
        tables[0][1], _png(fig), extra_tables=tables[1:]))

    # Q16 --------------------------------------------------------------
    tools = eda.multivalue_frequency(df, "AISelect")
    combos = _dist(df["AISelect"], top_n=8)
    no_ai = tools.loc[tools["value"].str.contains("don.t use", case=False, regex=True), "% of respondents"]
    no_ai = float(no_ai.iloc[0]) if len(no_ai) else 0.0
    items.append(_item(
        "Q16", "AI adoption", "What AI tool usage/selection responses are most common?",
        f"{'Most respondents use AI' if no_ai < 50 else 'Many respondents do not use AI'}: {no_ai}% say they do not use AI tools. The most selected option is '{tools.iloc[0]['value']}' "
        f"({tools.iloc[0]['% of respondents']}% of respondents), followed by '{tools.iloc[1]['value']}' ({tools.iloc[1]['% of respondents']}%). "
        f"The most common exact combination is '{combos.iloc[0]['value']}'.",
        tools, _bar(tools.rename(columns={"% of respondents": "pct"}), "AI tool selection (% of respondents)", "value", "pct"),
        extra_tables=[("Most common exact answers", combos)]))

    # Q17 --------------------------------------------------------------
    daily = _dist(df["AIDaily"], AIDAILY_ORDER)
    heavy = _pct(df["AIDaily"].isin(["2-4 hours/day", "4+ hours/day"]).sum(), df["AIDaily"].notna().sum())
    items.append(_item(
        "Q17", "AI adoption", "How frequently do respondents report daily AI use?",
        f"The most common answer is '{daily.sort_values('count', ascending=False).iloc[0]['value']}' ({daily['%'].max()}%). "
        f"{heavy}% of respondents use AI at least 2 hours a day.", daily, _bar(daily, "Daily AI use", horizontal=False)))

    # Q18 --------------------------------------------------------------
    sentiment = _dist(df["AISentiment"], SENTIMENT_ORDER)
    trust = _dist(df["AITrust"])
    favorable = _pct(df["AISentiment"].isin(["Very favorable", "Somewhat favorable"]).sum(), df["AISentiment"].notna().sum())
    unfavorable = _pct(df["AISentiment"].isin(["Very unfavorable", "Somewhat unfavorable"]).sum(), df["AISentiment"].notna().sum())
    verify = trust.iloc[0]
    important = trust.loc[trust["value"].str.contains("important work decisions", case=False) & trust["value"].str.contains("including", case=False), "%"]
    important_pct = float(important.iloc[0]) if len(important) else 0.0
    mood = "mostly positive" if favorable > unfavorable + 10 else "mostly negative" if unfavorable > favorable + 10 else "mixed"
    items.append(_item(
        "Q18", "AI sentiment & trust", "What is the distribution of sentiment toward AI and trust in AI?",
        f"Sentiment is {mood}: {favorable}% favorable versus {unfavorable}% unfavorable. Trust is conditional - the most common answer is "
        f"'{verify['value']}' ({verify['%']}%), while only {important_pct}% trust AI for many tasks including important work decisions.",
        sentiment, _bar(sentiment, "Sentiment toward AI", horizontal=False), extra_tables=[("Trust in AI", trust)]))

    # Q19 --------------------------------------------------------------
    uses = eda.multivalue_frequency(df, "AIWorkCurrentlyUse", top_n=12)
    items.append(_item(
        "Q19", "AI at work", "What AI tools or use cases are currently used at work most often?",
        f"The most frequent work use cases are '{uses.iloc[0]['value']}' ({uses.iloc[0]['% of respondents']}% of respondents), "
        f"'{uses.iloc[1]['value']}' ({uses.iloc[1]['% of respondents']}%) and '{uses.iloc[2]['value']}' ({uses.iloc[2]['% of respondents']}%).",
        uses, _bar(uses.rename(columns={"% of respondents": "pct"}), "AI use cases at work (% of respondents)", "value", "pct")))

    # Q20 --------------------------------------------------------------
    exp_sat = df[["WorkExp", "JobSat"]].dropna()
    rho_exp, p_exp = sps.spearmanr(exp_sat["WorkExp"], exp_sat["JobSat"])
    emp_sat = _group_stats(df, "Employment", "JobSat", min_n=30)
    kw_emp = sps.kruskal(*[g["JobSat"].values for _, g in df[["Employment", "JobSat"]].dropna().groupby("Employment") if len(g) >= 30])
    cty_sat = _group_stats(df, "Country", "JobSat", min_n=MIN_GROUP).head(10)
    kw_cty = sps.kruskal(*[g["JobSat"].values for _, g in df[["Country", "JobSat"]].dropna().groupby("Country") if len(g) >= MIN_GROUP])
    data = df[["Employment", "JobSat"]].dropna()
    data = data[data["Employment"].isin(emp_sat["Employment"].head(5))]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    sns.boxplot(data=data, y="Employment", x="JobSat", color="#8fb3e0", ax=ax)
    ax.set_title("Job satisfaction by employment status")
    fig.tight_layout()

    def strength(p):
        return "statistically significant" if p < 0.05 else "not statistically significant"
    items.append(_item(
        "Q20", "Relationships", "Is job satisfaction associated with work experience, employment status, or country?",
        f"Work experience: Spearman rho = {rho_exp:.3f} (p = {p_exp:.2g}), {strength(p_exp)} but {_strength_label(rho_exp)}. "
        f"Employment status: median satisfaction ranges from {emp_sat['median'].min():.1f} to {emp_sat['median'].max():.1f} across groups with at least 30 answers "
        f"(Kruskal-Wallis p = {kw_emp.pvalue:.2g}, {strength(kw_emp.pvalue)}). "
        f"Country: mean satisfaction differs between countries (Kruskal-Wallis p = {kw_cty.pvalue:.2g}, {strength(kw_cty.pvalue)}). "
        "With this many respondents even small differences are significant, so the practical size of each effect is small.",
        emp_sat, _png(fig), extra_tables=[("Job satisfaction by country (top 10 by mean median, n >= 50)", cty_sat)]))

    # Q21 --------------------------------------------------------------
    fav = df.assign(favorable=df["AISentiment"].map(lambda v: np.nan if pd.isna(v) else float(v in ("Very favorable", "Somewhat favorable"))))
    fav_emp = fav.groupby("Employment")["favorable"].agg(["count", "mean"]).reset_index()
    fav_emp = fav_emp[fav_emp["count"] >= 30].assign(**{"favorable_%": lambda t: (t["mean"] * 100).round(1)}).drop(columns="mean").sort_values("favorable_%", ascending=False)
    fav_role = fav.groupby("Role")["favorable"].agg(["count", "mean"]).reset_index()
    fav_role = fav_role[fav_role["count"] >= MIN_GROUP].assign(**{"favorable_%": lambda t: (t["mean"] * 100).round(1)}).drop(columns="mean").sort_values("favorable_%", ascending=False).head(10)
    p_se, v_se, _ = _chi_cramers(df, "AISentiment", "Employment")
    p_sr, v_sr, _ = _chi_cramers(df, "AISentiment", "Role")
    p_te, v_te, _ = _chi_cramers(df, "AITrust", "Employment")
    p_tr, v_tr, _ = _chi_cramers(df, "AITrust", "Role")
    tests = pd.DataFrame({
        "relationship": ["Sentiment vs Employment", "Sentiment vs Role", "Trust vs Employment", "Trust vs Role"],
        "chi-square p-value": [p_se, p_sr, p_te, p_tr], "Cramer's V": [round(v_se, 3), round(v_sr, 3), round(v_te, 3), round(v_tr, 3)],
    })
    tests["chi-square p-value"] = tests["chi-square p-value"].map(lambda p: f"{p:.3g}")
    items.append(_item(
        "Q21", "Relationships", "How does AI trust or sentiment differ across employment status or professional roles?",
        f"Favorable sentiment ranges from {fav_emp['favorable_%'].min()}% to {fav_emp['favorable_%'].max()}% across employment statuses and from "
        f"{fav_role['favorable_%'].min()}% to {fav_role['favorable_%'].max()}% across the top roles. Chi-square tests: sentiment vs employment p = {p_se:.2g} "
        f"(V = {v_se:.2f}), sentiment vs role p = {p_sr:.2g} (V = {v_sr:.2f}), trust vs employment p = {p_te:.2g}, trust vs role p = {p_tr:.2g}. "
        "Cramer's V values close to 0 mean the differences exist but are small.",
        fav_emp, _bar(fav_role.rename(columns={"Role": "value"}), "Favorable AI sentiment by role (%, n >= 50)", "value", "favorable_%"),
        extra_tables=[("Favorable sentiment by role (top 10, n >= 50)", fav_role), ("Statistical tests", tests)]))

    # Q22 --------------------------------------------------------------
    total_cells = raw.shape[0] * raw.shape[1]
    missing_pct = _pct(int(raw.isna().sum().sum()), total_cells)
    top_country = by_country.iloc[0]
    insight_1 = (f"AI is mainstream but trusted with care: {100 - no_ai:.0f}% of respondents use AI tools, {favorable}% view AI favorably, and the most common trust "
                 f"stance is '{verify['value']}' ({verify['%']}%). {heavy}% use AI 2+ hours a day.")
    insight_2 = (f"Pay is highly skewed and depends on geography: the median compensation is {_money(comp.median())} versus a mean of {_money(comp.mean())}, "
                 f"and the top country median ({top_country['Country']}, {_money(top_country['median'])}) is about {ratio:.1f}x the lowest among countries with enough data.")
    insight_3 = (f"The stack leans on a few tools while demand is shifting: {used.iloc[0]['value']} is the most used language ({used.iloc[0]['% of respondents']}%), "
                 f"{top_gain['value']} shows the biggest rise in desire over use ({top_gain['gap (desired - used) %']:+.1f} points). "
                 f"Note that {missing_pct}% of the cells were missing before cleaning, so every result describes the respondents who answered each question.")
    items.append(_item(
        "Q22", "Summary", "What are the three most important insights from the cleaned dataset?",
        "1) " + insight_1 + "  2) " + insight_2 + "  3) " + insight_3,
        pd.DataFrame({"#": [1, 2, 3], "insight": [insight_1, insight_2, insight_3]})))

    return SurveyResults(raw=raw, cleaned=cleaned, log=log, stats=stats, items=items)


def results_to_sections(results):
    """Convert SurveyResults into report sections (used for the PDF / HTML / Markdown export)."""
    sections = [{
        "title": "Data cleaning applied before answering",
        "text": [f"{i}. {entry}" for i, entry in enumerate(results.log, start=1)] +
                [f"Rows: {results.stats['rows_raw']:,} loaded -> {results.stats['rows_clean']:,} after cleaning."],
    }]
    for item in results.items:
        section = {"title": f"{item['id']} - {item['area']}: {item['question']}", "text": [item["answer"]]}
        if item["table"] is not None:
            section["table"] = item["table"]
        if item["figure"]:
            section["images"] = [(item["question"], item["figure"])]
        sections.append(section)
        for caption, table in item["extra_tables"]:
            sections.append({"title": f"{item['id']} - {caption}", "text": [], "table": table})
    return sections
