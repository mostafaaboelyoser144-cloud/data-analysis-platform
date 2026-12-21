# Screenshots of the running application

Take these screenshots from your own run (`streamlit run app.py`, then **Load sample dataset**) and save them in this
folder with the file names below. Use the browser at full width and press `Win + Shift + S` to capture.

| File name | Page | What to show |
|---|---|---|
| `01_dashboard.png` | Dashboard | KPIs, quality score and the issues table after loading the sample dataset |
| `02_data_explorer.png` | Data Explorer | the *Columns & types* tab (detected types) |
| `03_cleaning_missing.png` | Data Cleaning | the *Missing values* tab with a strategy selected |
| `04_cleaning_duplicates_outliers.png` | Data Cleaning | the *Duplicates* tab or the *Outliers* table (IQR) |
| `05_eda_relationships.png` | Exploratory Data Analysis | a relationship or correlation result |
| `06_visualization.png` | Visualization | any chart with the column selectors visible |
| `07_preprocessing.png` | Data Preprocessing | One-Hot / Label Encoding or the scaler tab after applying |
| `08_export.png` | Export & Download | the report generated and the download buttons |
| `09_survey_qa.png` | Survey Q&A | the 22 answers list |

After saving them, add this to `README.md` so that GitHub shows them:

```markdown
![Dashboard](docs/screenshots/01_dashboard.png)
![Visualization](docs/screenshots/06_visualization.png)
```

`docs/sample_charts/` already contains one real chart of each of the seven types, drawn by the platform
(`python generate_sample_charts.py` recreates them).
