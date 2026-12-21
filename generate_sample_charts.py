"""Create one example of each chart type from the cleaned survey data (docs/sample_charts/*.png).

These are real outputs of platform_core.visualization - the same figures the Visualization page draws.
Usage:  python generate_sample_charts.py [dataset] [output folder]
"""
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

import matplotlib.pyplot as plt  # noqa: E402

from platform_core import loader, survey_questions, visualization  # noqa: E402

CHARTS = {
    "01_histogram": ("Histogram", {"x": "WorkExp", "bins": 30, "kde": True}),
    "02_bar_chart": ("Bar Chart", {"x": "Country", "top_n": 8}),
    "03_pie_chart": ("Pie Chart", {"x": "Employment", "top_n": 5}),
    "04_box_plot": ("Box Plot", {"y": "JobSat", "x": "Employment", "top_n": 5}),
    "05_scatter_plot": ("Scatter Plot", {"x": "WorkExp", "y": "YearsCode", "regression": True}),
    "06_line_chart": ("Line Chart", {"x": "WorkExp", "y": "JobSat", "agg": "mean"}),
    "07_correlation_heatmap": ("Correlation Heatmap", {"columns": ["WorkExp", "YearsCode", "ConvertedCompYearly", "JobSat"]}),
}


def main():
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("sample_data/StackOverflow_Developer_Survey_2026_Dataset.xlsx")
    target = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("docs/sample_charts")
    target.mkdir(parents=True, exist_ok=True)
    raw = loader.read_dataset(source.read_bytes(), source.name).df
    cleaned, _, _ = survey_questions.clean_survey(raw)
    for name, (chart_type, options) in CHARTS.items():
        fig = visualization.make_chart(cleaned, chart_type, **options)
        (target / f"{name}.png").write_bytes(visualization.fig_to_bytes(fig, "png", 110))
        plt.close(fig)
    print(f"Saved {len(CHARTS)} charts to {target}")


if __name__ == "__main__":
    main()
