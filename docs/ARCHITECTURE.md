# Architecture

```
            +---------------------------------------------------------+
            |  app.py  (Streamlit UI: 8 pages, sidebar, session state) |
            +---------------------------+-----------------------------+
                                        | calls pure functions
   +-----------+-----------+------------+-----------+------------+-----------+
   | loader    | profiling | cleaning   | eda        | visualization | preprocessing |
   +-----------+-----------+------------+-----------+------------+-----------+
   | filtering | reporting | survey_questions | utils (shared parsing helpers)  |
   +-----------+-----------+------------------------------------------------+
```

## Design rules

1. **No Streamlit import inside `platform_core`.** Every function takes a DataFrame and returns a new one
   (plus a log), so it can be unit-tested and reused in a notebook or another UI.
2. **No hard-coded column names** in the generic modules. Types are detected from the data
   (`profiling.detect_column_types`), so a new dataset needs no code change.
   Only `survey_questions.py` knows the survey columns, and the page that uses it is shown only for that dataset.
3. **Operations are explicit and logged.** Every cleaning / preprocessing step appends a line to the operation log
   that appears on the Dashboard and in the exported report.
4. **Friendly errors.** `DatasetLoadError` and `ChartError` carry messages written for the user; the UI shows them
   with `st.error` / `st.warning` instead of a stack trace.
5. **Performance.** Slow per-cell Python loops are replaced by work on distinct values (`utils.map_unique`);
   expensive reports are cached with `st.cache_data`, keyed by a data version counter.

## Data flow

```
upload -> loader.read_dataset -> session_state.df_raw (never modified)
                              -> session_state.df     (working copy: Data Cleaning changes it)
                              -> session_state.df_prep (copy used by Data Preprocessing)
sidebar filters -> df_view -> Explorer / EDA / Visualization
Export page: df / df_prep / df_raw -> CSV, Excel ; reporting.build_analysis_sections -> PDF / HTML / Markdown
```
