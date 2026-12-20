"""Exports: CSV / Excel files, the analysis report (Markdown, HTML, PDF) and figure archives."""
import base64
import datetime as dt
import html as html_lib
import io
import zipfile
from xml.sax.saxutils import escape

import numpy as np
import pandas as pd

from . import cleaning, eda, profiling

MAX_TABLE_ROWS = 40
MAX_PDF_COLUMNS = 9
MAX_CELL_CHARS = 42


# --------------------------------------------------------------------------- data files
def csv_bytes(df):
    return df.to_csv(index=False).encode("utf-8-sig")


def _excel_value(value):
    if value is None or (isinstance(value, float) and np.isnan(value)) or value is pd.NaT or value is pd.NA:
        return None
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    return value


def excel_bytes(df, sheet_name="data"):
    """Excel file; openpyxl write-only mode keeps large tables (100k rows x 40 columns) fast."""
    from openpyxl import Workbook

    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet(title=sheet_name[:31])
    sheet.append([str(c) for c in df.columns])
    for row in df.itertuples(index=False, name=None):
        sheet.append([_excel_value(v) for v in row])
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def figures_zip(figures):
    """figures: list of (title, png_bytes) -> zip archive bytes."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for index, (title, data) in enumerate(figures, start=1):
            safe = "".join(ch if ch.isalnum() or ch in "-_ " else "_" for ch in title).strip().replace(" ", "_")[:60] or "figure"
            archive.writestr(f"{index:02d}_{safe}.png", data)
    return buffer.getvalue()


# --------------------------------------------------------------------------- report content
def _fmt(value):
    if isinstance(value, (float, np.floating)):
        if np.isnan(value):
            return ""
        if abs(value) >= 1000 or (value != 0 and abs(value) < 0.01):
            return f"{value:,.4g}" if abs(value) < 1000 else f"{value:,.0f}"
        return f"{value:.3f}".rstrip("0").rstrip(".")
    if isinstance(value, (int, np.integer)):
        return f"{int(value):,}" if abs(int(value)) >= 10000 else str(int(value))
    return "" if value is None else str(value)


def build_analysis_sections(df_original, df_current, log=None, figures=None, notes="", dataset_name="dataset"):
    """Assemble the sections of the analysis report from the current state of the app."""
    overview_before = profiling.dataset_overview(df_original)
    overview_now = profiling.dataset_overview(df_current)
    quality_before = profiling.quality_report(df_original)
    quality_now = profiling.quality_report(df_current)
    sections = []

    sections.append({
        "title": "1. Dataset overview",
        "text": [f"Dataset: {dataset_name}. Report generated on {dt.datetime.now():%Y-%m-%d %H:%M}."],
        "table": pd.DataFrame({
            "metric": ["Rows", "Columns", "Numeric columns", "Categorical columns", "Datetime columns",
                       "Missing cells", "Missing %", "Duplicate rows", "Memory (MB)"],
            "original": [overview_before[k] for k in ["rows", "columns", "numeric_columns", "categorical_columns",
                                                      "datetime_columns", "missing_cells", "missing_pct", "duplicate_rows", "memory_mb"]],
            "current": [overview_now[k] for k in ["rows", "columns", "numeric_columns", "categorical_columns",
                                                  "datetime_columns", "missing_cells", "missing_pct", "duplicate_rows", "memory_mb"]],
        }),
    })

    sections.append({
        "title": "2. Data quality report",
        "text": [
            f"Overall data quality score: {quality_before['score']} / 100 for the original data and {quality_now['score']} / 100 for the current data.",
            "Score = 40% completeness + 20% uniqueness + 20% consistency + 20% validity.",
        ],
        "table": pd.DataFrame({
            "component": list(quality_before["components"].keys()),
            "original": list(quality_before["components"].values()),
            "current": [quality_now["components"][k] for k in quality_before["components"]],
        }),
    })
    issues = quality_before["issues"]
    if not issues.empty:
        sections.append({
            "title": "2.1 Issues found in the original data",
            "text": [f"{len(issues)} issue(s) were detected. The most important ones are listed below."],
            "table": issues.head(MAX_TABLE_ROWS),
        })

    sections.append({
        "title": "3. Cleaning and preprocessing log",
        "text": [f"{i}. {entry}" for i, entry in enumerate(log, start=1)] if log else ["No cleaning or preprocessing operation was applied."],
    })

    numeric = eda.numeric_summary(df_current)
    if not numeric.empty:
        sections.append({"title": "4. Descriptive statistics (numeric columns)", "text": [], "table": numeric.head(MAX_TABLE_ROWS)})
    categorical = eda.categorical_summary(df_current)
    if not categorical.empty:
        sections.append({"title": "5. Descriptive statistics (categorical columns)", "text": [], "table": categorical.head(MAX_TABLE_ROWS)})

    numeric_cols = [c for c in df_current.columns if pd.api.types.is_numeric_dtype(df_current[c]) and not pd.api.types.is_bool_dtype(df_current[c])]
    if len(numeric_cols) >= 2:
        corr = eda.correlation_matrix(df_current, numeric_cols[:40])
        top = eda.top_correlations(corr, 10)
        if not top.empty:
            sections.append({"title": "6. Strongest correlations", "text": ["Pearson correlation between numeric columns."], "table": top})

    if figures:
        sections.append({
            "title": "7. Visualizations",
            "text": [f"{len(figures)} visualization(s) were added to the report from the Visualization page."],
            "images": figures,
        })
    if notes and notes.strip():
        sections.append({"title": "8. Notes", "text": [notes.strip()]})
    return sections


# --------------------------------------------------------------------------- renderers
def _table_for_text(table, max_rows=MAX_TABLE_ROWS):
    return table.head(max_rows)


def render_markdown(title, sections):
    lines = [f"# {title}", ""]
    for section in sections:
        lines += [f"## {section['title']}", ""]
        for paragraph in section.get("text", []):
            lines += [paragraph, ""]
        table = section.get("table")
        if table is not None and not table.empty:
            shown = _table_for_text(table)
            lines.append("| " + " | ".join(map(str, shown.columns)) + " |")
            lines.append("|" + "---|" * len(shown.columns))
            for _, row in shown.iterrows():
                lines.append("| " + " | ".join(_fmt(v).replace("|", "/") for v in row) + " |")
            lines.append("")
        for caption, _ in section.get("images", []) or []:
            lines += [f"*[Figure: {caption}]*", ""]
    return "\n".join(lines)


def render_html(title, sections):
    css = ("body{font-family:Segoe UI,Arial,sans-serif;max-width:1000px;margin:30px auto;color:#222;line-height:1.5}"
           "h1{color:#0b3d91;border-bottom:3px solid #0b3d91;padding-bottom:6px}h2{color:#0b3d91;margin-top:28px}"
           "table{border-collapse:collapse;font-size:13px;margin:10px 0}th{background:#dfe7f5;text-align:left}"
           "th,td{border:1px solid #c8d0e0;padding:4px 8px}img{max-width:100%;margin:8px 0}")
    parts = [f"<html><head><meta charset='utf-8'><title>{html_lib.escape(title)}</title><style>{css}</style></head><body>",
             f"<h1>{html_lib.escape(title)}</h1>"]
    for section in sections:
        parts.append(f"<h2>{html_lib.escape(section['title'])}</h2>")
        for paragraph in section.get("text", []):
            parts.append(f"<p>{html_lib.escape(paragraph)}</p>")
        table = section.get("table")
        if table is not None and not table.empty:
            shown = _table_for_text(table)
            parts.append("<table><tr>" + "".join(f"<th>{html_lib.escape(str(c))}</th>" for c in shown.columns) + "</tr>")
            for _, row in shown.iterrows():
                parts.append("<tr>" + "".join(f"<td>{html_lib.escape(_fmt(v))}</td>" for v in row) + "</tr>")
            parts.append("</table>")
        for caption, data in section.get("images", []) or []:
            encoded = base64.b64encode(data).decode("ascii")
            parts.append(f"<p><b>{html_lib.escape(caption)}</b><br><img src='data:image/png;base64,{encoded}'></p>")
    parts.append("</body></html>")
    return "\n".join(parts)


def render_pdf(title, sections):
    """Create a PDF report with reportlab (tables are shortened to fit the page)."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.lib.utils import ImageReader
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Title"], textColor=colors.HexColor("#0b3d91"), fontSize=20)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], textColor=colors.HexColor("#0b3d91"), spaceBefore=10)
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=9.5, leading=13)
    cell = ParagraphStyle("cell", parent=styles["BodyText"], fontSize=6.8, leading=8.2)
    head = ParagraphStyle("head", parent=cell, textColor=colors.HexColor("#0b3d91"))
    caption_style = ParagraphStyle("caption", parent=body, fontSize=8.5, textColor=colors.grey)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=1.6 * cm, rightMargin=1.6 * cm, topMargin=1.6 * cm,
                            bottomMargin=1.6 * cm, title=title)
    width = A4[0] - 3.2 * cm
    story = [Paragraph(escape(title), h1), Spacer(1, 0.3 * cm)]

    for section in sections:
        story.append(Paragraph(escape(section["title"]), h2))
        for paragraph in section.get("text", []):
            story.append(Paragraph(escape(paragraph), body))
        table = section.get("table")
        if table is not None and not table.empty:
            shown = _table_for_text(table).iloc[:, :MAX_PDF_COLUMNS]
            data = [[Paragraph(escape(str(c)), head) for c in shown.columns]]
            for _, row in shown.iterrows():
                data.append([Paragraph(escape(_fmt(v)[:MAX_CELL_CHARS]), cell) for v in row])
            col_widths = [width / len(shown.columns)] * len(shown.columns)
            grid = Table(data, colWidths=col_widths, repeatRows=1)
            grid.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dfe7f5")),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#b9c5de")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ]))
            story += [Spacer(1, 0.15 * cm), grid]
            if table.shape[1] > MAX_PDF_COLUMNS:
                story.append(Paragraph(f"Only the first {MAX_PDF_COLUMNS} of {table.shape[1]} columns are shown.", caption_style))
        for caption, data in section.get("images", []) or []:
            reader = ImageReader(io.BytesIO(data))
            iw, ih = reader.getSize()
            scale = min(width / iw, 9.5 * cm / ih * 1.0 if ih > iw else width / iw)
            story += [Spacer(1, 0.2 * cm), Paragraph(escape(caption), caption_style),
                      Image(io.BytesIO(data), width=iw * scale, height=ih * scale)]
        story.append(Spacer(1, 0.2 * cm))

    doc.build(story)
    return buffer.getvalue()
