"""Generate the written answers to the 22 survey questions (PDF + Markdown) from the dataset.

Usage:  python generate_survey_answers.py [path to the dataset] [output folder]
"""
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

from platform_core import loader, reporting, survey_questions  # noqa: E402

TITLE = "Stack Overflow Developer Survey 2026 - Answers to the Analysis Questions"


def main():
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("sample_data/StackOverflow_Developer_Survey_2026_Dataset.xlsx")
    target = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("docs")
    target.mkdir(exist_ok=True, parents=True)
    raw = loader.read_dataset(source.read_bytes(), source.name).df
    results = survey_questions.run_survey_analysis(raw)
    sections = survey_questions.results_to_sections(results)
    (target / "Survey_Questions_Answers.pdf").write_bytes(reporting.render_pdf(TITLE, sections))
    (target / "Survey_Questions_Answers.md").write_text(reporting.render_markdown(TITLE, sections), encoding="utf-8")
    results.cleaned.to_csv(target / "survey_cleaned.csv", index=False)
    print(f"Answered {len(results.items)} questions; cleaned dataset has {len(results.cleaned):,} rows.")


if __name__ == "__main__":
    main()
