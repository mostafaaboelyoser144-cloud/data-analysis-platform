"""UI smoke test: drives app.py page by page with a stand-in for Streamlit (see ui_stub.py).

It loads two different datasets (the survey and a brand-new retail dataset), opens every page, clicks the main
buttons (cleaning, charts, preprocessing, report export) and fails if the app raised an error or showed st.error.
Run with:  python -m unittest tests.test_ui_smoke -v
"""
import os
import sys
import unittest
import warnings

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import ui_stub  # noqa: E402

stub = ui_stub.install()
import app  # noqa: E402

SAMPLES = os.path.join(ROOT, "sample_data")
PAGES = ["Dashboard", "Data Explorer", "Data Cleaning", "Exploratory Data Analysis", "Visualization",
         "Data Preprocessing", "Export & Download", "Survey Q&A"]


def run(page, pressed=(), values=None):
    """Run the app script once (plus the reruns the app asks for) and return the st.error messages."""
    stub.pressed = set(pressed)
    stub.values.update(values or {})
    stub.values["page"] = page
    stub.errors.clear()
    for _ in range(6):
        try:
            app.main()
            break
        except ui_stub.Rerun:
            stub.pressed = set()
    return list(stub.errors)


def load(filename):
    stub.reset()
    path = os.path.join(SAMPLES, filename)
    with open(path, "rb") as handle:
        stub.upload = ui_stub.FakeUpload(filename, handle.read())
    return stub.session_state


class UiSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        warnings.filterwarnings("ignore")

    def test_every_page_renders_for_a_new_dataset(self):
        state = load("new_dataset_retail_sales.csv")
        self.assertEqual(run("Dashboard"), [])
        self.assertEqual(state.df.shape, (3025, 9))
        for page in PAGES:
            self.assertEqual(run(page), [], page)

    def test_cleaning_visualization_preprocessing_and_export_flow(self):
        state = load("new_dataset_retail_sales.csv")
        run("Dashboard")
        self.assertEqual(run("Data Cleaning", ["auto_clean"]), [])
        self.assertEqual(len(state.df), 3000)  # 25 exact duplicates removed
        self.assertEqual(run("Data Cleaning", ["cl_apply_missing"], {"cl_num": "median", "cl_cat": "mode"}), [])
        self.assertEqual(int(state.df.isna().sum().sum()), 0)
        for chart in ["Histogram", "Bar Chart", "Pie Chart", "Box Plot", "Scatter Plot", "Line Chart", "Correlation Heatmap"]:
            self.assertEqual(run("Visualization", [], {"v_type": chart}), [], chart)
        numeric = list(state.df.select_dtypes("number").columns)
        text = [c for c in state.df.columns if c not in numeric and c not in ("order_id", "order_date", "tags")]
        self.assertEqual(run("Data Preprocessing", ["le_apply"], {"le_cols": text[:1]}), [])
        self.assertEqual(run("Data Preprocessing", ["oh_apply"], {"oh_cols": text[1:2], "oh_drop": True}), [])
        self.assertEqual(run("Data Preprocessing", ["sc_apply"], {"sc_cols": numeric[:2], "sc_method": "MinMaxScaler"}), [])
        for fmt in ["PDF", "HTML", "Markdown"]:
            self.assertEqual(run("Export & Download", ["ex_generate"], {"ex_fmt": fmt}), [], fmt)
            self.assertGreater(len(state.report[0]), 1000)

    def test_survey_dataset_answers_22_questions(self):
        state = load("StackOverflow_Developer_Survey_2026_Dataset.xlsx")
        run("Dashboard")
        self.assertEqual(run("Survey Q&A", ["sv_run"]), [])
        self.assertEqual(len(state.survey.items), 22)
        self.assertEqual(len(state.survey.cleaned), 10000)

    def test_bad_file_is_reported_not_crashed(self):
        stub.reset()
        stub.upload = ui_stub.FakeUpload("notes.pdf", b"%PDF-1.4 nothing to analyse")
        run("Dashboard")
        self.assertIsNone(stub.session_state.df)


if __name__ == "__main__":
    unittest.main()
