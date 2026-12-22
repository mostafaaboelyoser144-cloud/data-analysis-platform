# Automated Data Analysis & Visualization Platform

A dynamic **Streamlit** web application that lets a user upload any CSV or Excel dataset and automatically
explore, clean, analyse, visualise, preprocess and export it - **without changing the source code**.

It was built for the *Stack Overflow Developer Survey 2026* project (data in `sample_data/`), and tested on
three datasets that were not used during development, all in `sample_data/`: a retail CSV
(`new_dataset_retail_sales.csv`), an HR CSV with `;` separator and Latin-1 encoding (`new_dataset_hr_semicolon_latin1.csv`)
and a wine Excel file (`new_dataset_wine.xlsx`). Upload any of them from the sidebar.

## Quick start

```bash
pip install -r requirements.txt
streamlit run app.py
```

Open http://localhost:8501, upload a file from the sidebar (or press **Load sample dataset**).
Everything runs locally - no internet connection is needed after the installation.

## Sections of the application

| Section | What it does |
|---|---|
| **Dashboard** | KPIs, automatic data quality score, issue list, automatic insights, missing-value and type charts |
| **Data Explorer** | Dimensions, column names / data types (+ automatic semantic type), first and last rows, numeric and categorical column lists, descriptive statistics, single-column inspector |
| **Data Cleaning** | Missing values (10 strategies, incl. KNN), duplicates (exact, by columns, ID copies, near-duplicates), data type conversion, text standardisation, placeholders (`Unknown`, `N/A`...), IQR outliers, range rules, one-click auto-clean |
| **Exploratory Data Analysis** | Mean / median / mode / std / min / max, frequency distributions (also multi-select columns), group-by + aggregation, correlation (Pearson / Spearman / Kendall), relationship analysis with statistical tests |
| **Visualization** | Histogram, Bar, Pie, Box, Scatter, Line, Correlation Heatmap - the user picks the chart type and the columns; PNG / SVG download |
| **Data Preprocessing** | Missing data, Label Encoding, One-Hot Encoding (+ multi-select columns), StandardScaler, MinMaxScaler - all configurable |
| **Export & Download** | Cleaned / preprocessed / original data as CSV or Excel, analysis report (PDF / HTML / Markdown), quality issue list, all charts as ZIP |
| **Survey Q&A** | Answers to the 22 questions of the Stack Overflow survey, computed from the data (only for that dataset) |

Bonus features: automatic data quality report, PDF report generation, advanced interactive filtering (sidebar),
modular architecture, automatic data type detection, improved error handling.

## Charts produced by the platform

The seven chart types of the Visualization page - Histogram, Bar Chart, Pie Chart, Box Plot, Scatter Plot,
Line Chart and Correlation Heatmap - drawn from the cleaned survey data (`python generate_sample_charts.py`):

| | |
|---|---|
| ![Histogram](docs/sample_charts/01_histogram.png) | ![Bar chart](docs/sample_charts/02_bar_chart.png) |
| ![Pie chart](docs/sample_charts/03_pie_chart.png) | ![Box plot](docs/sample_charts/04_box_plot.png) |
| ![Scatter plot](docs/sample_charts/05_scatter_plot.png) | ![Line chart](docs/sample_charts/06_line_chart.png) |
| ![Correlation heatmap](docs/sample_charts/07_correlation_heatmap.png) | |

## Screenshots

Screenshots of the running app are in `docs/screenshots/` (`01_dashboard.png` ... `08_export.png`).

## Preprocessing options

Label Encoding, One-Hot Encoding (and multi-hot for multi-select columns), StandardScaler, MinMaxScaler and
missing-data handling are all configurable in the **Data Preprocessing** page.

## Project structure

```
app.py                      Streamlit user interface (pages only - no analysis logic)
platform_core/              UI-independent logic (importable and unit-tested)
    loader.py               CSV / Excel loading: encoding, delimiter and sheet detection, friendly errors
    profiling.py            overview, automatic type detection, statistics, data quality report, insights
    cleaning.py             missing values, duplicates, types, text, placeholders, outliers, range rules
    eda.py                  statistics, frequencies, group-by, correlation, relationship tests
    visualization.py        the 7 chart types (matplotlib / seaborn figures)
    preprocessing.py        label / one-hot / multi-hot encoding, standard / min-max scaling
    filtering.py            advanced filtering rules
    reporting.py            CSV / Excel export, report builders (Markdown, HTML, PDF), figure ZIP
    survey_questions.py     the 22 analysis questions of the survey dataset
    utils.py                number parsing ("fifty years", "87%"), shared helpers
tests/                      40 automated tests (unit tests + UI smoke tests)
sample_data/                survey dataset + a new retail dataset for testing
docs/                       documentation, architecture, answers to the survey questions
generate_survey_answers.py  creates docs/Survey_Questions_Answers.pdf from the dataset
generate_sample_charts.py   draws one example of each chart type into docs/sample_charts/
```

## Testing

```bash
python -m unittest discover -s tests -v        # 40 tests, about 20 seconds
python generate_survey_answers.py              # regenerates the 22 answers (PDF + Markdown)
```

* `tests/test_core.py` - 36 unit tests for every module of `platform_core`.
* `tests/test_ui_smoke.py` - drives every page of `app.py` with a stand-in for Streamlit, on the survey dataset and
  on a new dataset: cleaning, all 7 charts, encoding, scaling and the PDF / HTML / Markdown report.

### Testing with a new dataset

Upload any CSV / Excel file. Try `sample_data/new_dataset_retail_sales.csv` (semicolon separated, dates,
`10%` stored as text, mixed-case categories, duplicates, outliers): the app detects the delimiter, the date column,
the numeric-looking text and the problems by itself.

## Publishing on GitHub

```bash
git init
git add .
git commit -m "Automated Data Analysis & Visualization Platform"
git branch -M main
git remote add origin https://github.com/<your-user>/<your-repo>.git
git push -u origin main
```

The app can be deployed for free on Streamlit Community Cloud (select the repository and `app.py`).

## Notes and limits

* Charts are rendered with matplotlib / seaborn (static images with full control and PNG / SVG download).
* KNN imputation is limited to 30,000 rows (median is used above that).
* Excel export of a 100,000 x 44 table takes about 25 seconds; CSV is instant.
