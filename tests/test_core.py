"""Unit tests for the platform core. Run with:  python -m unittest discover -s tests -v"""
import io
import os
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from platform_core import cleaning, eda, filtering, loader, preprocessing, profiling, reporting, visualization  # noqa: E402
from platform_core.utils import parse_number, smart_to_numeric  # noqa: E402


def make_dirty_frame(n=400, seed=1):
    """A small dataset that contains every kind of problem the platform has to handle."""
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({
        "id": [f"R{i:04d}" for i in range(n)],
        "country": rng.choice(["Egypt", "Germany", "Canada"], n),
        "level": rng.choice(["Low", "Medium", "High"], n),
        "age": rng.integers(18, 60, n).astype(float),
        "salary": rng.normal(5000, 800, n).round(0),
        "score": rng.choice(["7", "8", "9", "10"], n).astype(object),
        "tags": rng.choice(["a;b", "a", "b;c", "c"], n),
    })
    df.loc[0, "country"] = "  EGYPT "
    df.loc[1, "country"] = "egypt"
    df.loc[2, "level"] = "Unknown"
    df.loc[3, "level"] = "N/A"
    df.loc[4, "score"] = "unknown"
    df.loc[5, "score"] = "ninety"
    df.loc[6, "age"] = np.nan
    df.loc[7, "age"] = 999
    df.loc[8, "salary"] = 10_000_000
    df.loc[9, "salary"] = -50
    return pd.concat([df, df.iloc[:10]], ignore_index=True)


class ParsingTests(unittest.TestCase):
    def test_numbers_and_units(self):
        self.assertEqual(parse_number("2.6 GPA"), 2.6)
        self.assertEqual(parse_number("87%"), 87.0)
        self.assertEqual(parse_number("1,234.5"), 1234.5)
        self.assertEqual(parse_number("fifty years"), 50.0)
        self.assertEqual(parse_number("ninety"), 90.0)

    def test_text_and_ranges_are_not_numbers(self):
        for value in ["unknown", "25-34 years old", "Less than 20 employees", "65 years or older", "4+ hours/day", None, True]:
            self.assertTrue(np.isnan(parse_number(value)), value)

    def test_smart_to_numeric(self):
        result = smart_to_numeric(pd.Series(["1", " 2 ", "three", "x", None], dtype=object))
        self.assertEqual(result.tolist()[:3], [1.0, 2.0, 3.0])
        self.assertTrue(result.isna().tolist()[3:] == [True, True])


class LoaderTests(unittest.TestCase):
    def test_csv_delimiter_detection(self):
        data = "a;b;c\n1;2;3\n4;5;6\n".encode("utf-8")
        result = loader.read_dataset(data, "x.csv")
        self.assertEqual(result.df.shape, (2, 3))
        self.assertEqual(result.delimiter, ";")

    def test_excel_roundtrip_and_sheet_choice(self):
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            pd.DataFrame({"note": ["a", "b"]}).to_excel(writer, sheet_name="Notes", index=False)
            pd.DataFrame({"x": range(50), "y": range(50)}).to_excel(writer, sheet_name="Data", index=False)
        result = loader.read_dataset(buffer.getvalue(), "book.xlsx")
        self.assertEqual(result.sheet_used, "Data")
        self.assertEqual(loader.read_dataset(buffer.getvalue(), "book.xlsx", "Notes").df.shape, (2, 1))

    def test_errors_are_friendly(self):
        with self.assertRaises(loader.DatasetLoadError):
            loader.read_dataset(b"", "x.csv")
        with self.assertRaises(loader.DatasetLoadError):
            loader.read_dataset(b"hello", "x.pdf")
        with self.assertRaises(loader.DatasetLoadError):
            loader.read_dataset(b"a,b\n", "x.csv")


class CleaningTests(unittest.TestCase):
    def setUp(self):
        self.df = make_dirty_frame()

    def test_missing_detection(self):
        table = cleaning.detect_missing(self.df)
        # row 6 has a missing age and rows 0-9 are duplicated at the end of the frame
        self.assertEqual(int(table.set_index("column").loc["age", "missing"]), 2)

    def test_placeholders_become_nan(self):
        out, _, counts = cleaning.replace_placeholders(self.df)
        self.assertEqual(counts["level"], 4)  # 2 placeholders, both copied by the duplicated rows
        self.assertEqual(int(out["level"].isna().sum()), 4)

    def test_text_standardisation_uses_most_frequent_spelling(self):
        out, _, _ = cleaning.standardize_text(self.df, ["country"])
        self.assertEqual(set(out["country"].dropna().unique()), {"Egypt", "Germany", "Canada"})

    def test_duplicates(self):
        self.assertEqual(cleaning.detect_duplicates(self.df)["count"], 10)
        out, _, removed = cleaning.remove_duplicates(self.df)
        self.assertEqual((removed, len(out)), (10, 400))

    def test_id_suffix_duplicates(self):
        df = pd.DataFrame({"id": ["A1", "A2", "A2_DUP", "A3 (1)", "A3"], "v": [1, 2, 2, 3, 3]})
        mask = cleaning.detect_id_duplicates(df, "id")
        self.assertEqual(mask.tolist(), [False, False, True, True, False])

    def test_near_duplicates_ignore_sparse_rows(self):
        df = pd.DataFrame({"id": [1, 2, 3, 4], "a": [1, 1, np.nan, np.nan], "b": ["x", "x", np.nan, np.nan]})
        self.assertEqual(int(cleaning.detect_near_duplicates(df, ["id"], 0.5).sum()), 1)

    def test_type_conversion_and_suggestions(self):
        suggestions = cleaning.suggest_conversions(self.df)
        self.assertIn("score", suggestions["column"].tolist())
        self.assertNotIn("id", suggestions["column"].tolist())
        out, log = cleaning.convert_columns(self.df, {"score": "numeric"})
        self.assertTrue(pd.api.types.is_float_dtype(out["score"]))
        self.assertEqual(out.loc[5, "score"], 90.0)

    def test_iqr_outliers(self):
        table = cleaning.detect_outliers(self.df, ["salary"]).set_index("column")
        self.assertGreaterEqual(int(table.loc["salary", "outliers"]), 2)
        capped, _, _ = cleaning.handle_outliers(self.df, ["salary"], "cap")
        self.assertLess(capped["salary"].max(), 10_000_000)
        removed, _, count = cleaning.handle_outliers(self.df, ["salary"], "remove")
        self.assertEqual(len(removed), len(self.df) - count)

    def test_range_rules(self):
        out, _, counts = cleaning.apply_range_rules(self.df, {"age": (0, 100), "salary": (0, None)})
        self.assertEqual(counts, {"age": 2, "salary": 2})
        self.assertTrue(out["age"].dropna().le(100).all())

    def test_missing_strategies(self):
        out, _, _ = cleaning.handle_missing(self.df, "median", "mode")
        self.assertEqual(int(out[["age", "country"]].isna().sum().sum()), 0)
        out, _, _ = cleaning.handle_missing(self.df, "constant", "constant", constant_numeric=-1, constant_categorical="?")
        self.assertEqual(out.loc[6, "age"], -1)
        dropped, _, _ = cleaning.handle_missing(self.df, "drop_rows", "none", columns=["age"])
        self.assertEqual(len(dropped), len(self.df) - 2)
        out, _, _ = cleaning.handle_missing(self.df, "knn", "none", columns=["age"])
        self.assertFalse(out["age"].isna().any())

    def test_functions_do_not_modify_their_input(self):
        before = self.df.copy()
        cleaning.auto_clean(self.df)
        pd.testing.assert_frame_equal(self.df, before)

    def test_auto_clean(self):
        out, log = cleaning.auto_clean(self.df)
        self.assertEqual(len(out), 400)
        self.assertTrue(pd.api.types.is_float_dtype(out["score"]))
        self.assertTrue(len(log) >= 3)


class ProfilingTests(unittest.TestCase):
    def test_type_detection(self):
        types = profiling.detect_column_types(make_dirty_frame()).set_index("column")["detected_type"]
        self.assertEqual(types["id"], "identifier")
        self.assertEqual(types["score"], "numeric (stored as text)")
        self.assertEqual(types["tags"], "multi-valued text")
        self.assertEqual(types["country"], "categorical")

    def test_quality_report(self):
        report = profiling.quality_report(make_dirty_frame())
        self.assertLess(report["score"], 100)
        areas = set(report["issues"]["area"])
        self.assertTrue({"Missing values", "Duplicates", "Placeholder values"} <= areas)

    def test_overview(self):
        overview = profiling.dataset_overview(make_dirty_frame())
        self.assertEqual((overview["rows"], overview["columns"]), (410, 7))


class EdaTests(unittest.TestCase):
    def setUp(self):
        self.df, _ = cleaning.auto_clean(make_dirty_frame())

    def test_numeric_summary(self):
        table = eda.numeric_summary(self.df, ["salary"]).iloc[0]
        for key in ["mean", "median", "mode", "std", "min", "max"]:
            self.assertIn(key, table.index)

    def test_frequency_and_multivalue(self):
        self.assertAlmostEqual(eda.frequency_table(self.df, "country")["%"].sum(), 100, delta=0.1)
        multi = eda.multivalue_frequency(self.df, "tags")
        self.assertEqual(set(multi["value"]), {"a", "b", "c"})

    def test_group_aggregate_and_errors(self):
        out = eda.group_aggregate(self.df, ["country"], ["salary"], ["mean", "count"])
        self.assertEqual(out.shape[0], 3)
        with self.assertRaises(ValueError):
            eda.group_aggregate(self.df, [], ["salary"], ["mean"])

    def test_correlation(self):
        corr = eda.correlation_matrix(self.df, ["age", "salary", "score"])
        self.assertEqual(corr.shape, (3, 3))
        self.assertEqual(len(eda.top_correlations(corr, 2)), 2)
        with self.assertRaises(ValueError):
            eda.correlation_matrix(self.df, ["age"])

    def test_relationships_for_every_type_pair(self):
        self.assertEqual(eda.relationship(self.df, "age", "salary")["kind"], "numeric vs numeric")
        self.assertEqual(eda.relationship(self.df, "country", "salary")["kind"], "categorical vs numeric")
        self.assertEqual(eda.relationship(self.df, "country", "level")["kind"], "categorical vs categorical")


class VisualizationTests(unittest.TestCase):
    def setUp(self):
        self.df, _ = cleaning.auto_clean(make_dirty_frame())

    def test_all_chart_types(self):
        options = {
            "Histogram": {"x": "salary"}, "Bar Chart": {"x": "country", "y": "salary", "agg": "mean"},
            "Pie Chart": {"x": "level"}, "Box Plot": {"y": "salary", "x": "country"},
            "Scatter Plot": {"x": "age", "y": "salary", "regression": True}, "Line Chart": {"x": "age", "y": "salary"},
            "Correlation Heatmap": {},
        }
        self.assertEqual(set(options), set(visualization.CHART_TYPES))
        for chart_type, opts in options.items():
            fig = visualization.make_chart(self.df, chart_type, **opts)
            self.assertGreater(len(visualization.fig_to_bytes(fig)), 1000, chart_type)
            import matplotlib.pyplot as plt
            plt.close(fig)

    def test_friendly_errors(self):
        with self.assertRaises(visualization.ChartError):
            visualization.make_chart(self.df, "Scatter Plot", x="country", y="salary")
        with self.assertRaises(visualization.ChartError):
            visualization.make_chart(self.df, "Box Plot", y="country")
        with self.assertRaises(visualization.ChartError):
            visualization.make_chart(self.df, "Line Chart", x="id", y="salary")
        with self.assertRaises(visualization.ChartError):
            visualization.make_chart(self.df, "Unknown chart")


class PreprocessingTests(unittest.TestCase):
    def setUp(self):
        self.df, _ = cleaning.auto_clean(make_dirty_frame())
        self.df, _, _ = cleaning.handle_missing(self.df, "median", "mode")

    def test_label_encoding(self):
        out, _, mapping = preprocessing.label_encode(self.df, ["level"])
        self.assertEqual(set(out["level"].unique()), set(range(self.df["level"].nunique())))
        self.assertEqual(set(mapping["category"]), set(self.df["level"].unique()))

    def test_one_hot(self):
        out, _, created = preprocessing.one_hot_encode(self.df, ["country"], drop_first=True)
        self.assertEqual(len(created), self.df["country"].nunique() - 1)
        self.assertNotIn("country", out.columns)
        limited, _, created = preprocessing.one_hot_encode(self.df, ["country"], max_categories=1)
        self.assertLessEqual(len(created), 2)

    def test_multi_hot(self):
        out, _, top = preprocessing.multi_hot_encode(self.df, "tags", top_n=3)
        self.assertEqual(set(top), {"a", "b", "c"})
        self.assertIn("tags_a", out.columns)

    def test_scalers(self):
        out, _, _ = preprocessing.scale(self.df, ["salary", "age"], "standard")
        self.assertAlmostEqual(out["salary"].mean(), 0, places=6)
        self.assertAlmostEqual(out["salary"].std(ddof=0), 1, places=6)
        out, _, _ = preprocessing.scale(self.df, ["salary"], "minmax")
        self.assertAlmostEqual(out["salary"].min(), 0)
        self.assertAlmostEqual(out["salary"].max(), 1)
        with self.assertRaises(ValueError):
            preprocessing.scale(self.df, ["country"], "standard")

    def test_pipeline(self):
        out, log = preprocessing.run_pipeline(self.df, {
            "label_columns": ["level"], "onehot_columns": ["country"], "scale_columns": ["salary"], "scale_method": "minmax"})
        self.assertEqual(len(log), 3)
        self.assertEqual(len(out), len(self.df))


class FilteringAndReportingTests(unittest.TestCase):
    def setUp(self):
        self.df, _ = cleaning.auto_clean(make_dirty_frame())

    def test_filters(self):
        out = filtering.apply_filters(self.df, [{"column": "country", "type": "values", "values": ["Egypt"]},
                                                {"column": "age", "type": "range", "min": 30, "max": 40}])
        self.assertTrue((out["country"] == "Egypt").all())
        self.assertTrue(out["age"].between(30, 40).all())
        self.assertEqual(len(filtering.apply_filters(self.df, [])), len(self.df))

    def test_exports(self):
        csv = reporting.csv_bytes(self.df)
        self.assertEqual(pd.read_csv(io.BytesIO(csv)).shape[0], len(self.df))
        xlsx = reporting.excel_bytes(self.df)
        self.assertEqual(pd.read_excel(io.BytesIO(xlsx)).shape[0], len(self.df))

    def test_reports(self):
        sections = reporting.build_analysis_sections(make_dirty_frame(), self.df, ["step 1"], [], "note", "test.csv")
        self.assertTrue(reporting.render_pdf("Report", sections).startswith(b"%PDF"))
        self.assertIn("<html", reporting.render_html("Report", sections))
        self.assertIn("# Report", reporting.render_markdown("Report", sections))


if __name__ == "__main__":
    unittest.main()
