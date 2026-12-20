"""Dataset loading: CSV / TSV / Excel with encoding, delimiter and sheet detection."""
import csv
import io
import os
from dataclasses import dataclass, field

import pandas as pd

CSV_EXTENSIONS = {".csv", ".tsv", ".txt"}
EXCEL_EXTENSIONS = {".xlsx", ".xlsm", ".xls"}
SUPPORTED_EXTENSIONS = CSV_EXTENSIONS | EXCEL_EXTENSIONS
ENCODINGS = ["utf-8-sig", "utf-8", "cp1256", "cp1252", "latin-1"]


class DatasetLoadError(Exception):
    """Raised with a user friendly message when a file cannot be loaded."""


@dataclass
class LoadResult:
    df: pd.DataFrame
    filename: str
    file_type: str
    sheet_names: list = field(default_factory=list)
    sheet_used: str = ""
    encoding: str = ""
    delimiter: str = ""
    warnings: list = field(default_factory=list)


def get_sheet_names(file_bytes, filename):
    """Sheet names of an Excel workbook ([] for CSV files)."""
    ext = os.path.splitext(filename)[1].lower()
    if ext not in EXCEL_EXTENSIONS:
        return []
    try:
        return pd.ExcelFile(io.BytesIO(file_bytes)).sheet_names
    except Exception as exc:
        raise DatasetLoadError(f"Could not open the Excel file: {exc}") from exc


def _pick_data_sheet(book):
    """Pick the sheet that looks like the data table (the one with most cells)."""
    best_name, best_size = book.sheet_names[0], -1
    for name in book.sheet_names:
        try:
            frame = book.parse(name, header=None, nrows=2000)
        except Exception:
            continue
        size = frame.shape[0] * frame.shape[1]
        if size > best_size:
            best_name, best_size = name, size
    return best_name


def _decode(file_bytes):
    for encoding in ENCODINGS:
        try:
            return file_bytes.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    raise DatasetLoadError("Could not decode the text file (tried UTF-8, CP1256, CP1252, Latin-1).")


def _detect_delimiter(sample_text, extension):
    if extension == ".tsv":
        return "\t"
    try:
        return csv.Sniffer().sniff(sample_text[:20000], delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def _clean_columns(df, warnings):
    names = [str(c).strip() for c in df.columns]
    seen, unique = {}, []
    for name in names:
        if name in seen:
            seen[name] += 1
            unique.append(f"{name}_{seen[name]}")
        else:
            seen[name] = 0
            unique.append(name)
    if unique != [str(c) for c in df.columns]:
        warnings.append("Column names were trimmed and/or made unique.")
    df.columns = unique
    return df


def read_dataset(file_bytes, filename, sheet_name=None):
    """Load an uploaded file into a DataFrame.

    Raises DatasetLoadError with a readable message for unsupported / empty / broken files.
    """
    if not file_bytes:
        raise DatasetLoadError("The uploaded file is empty.")
    extension = os.path.splitext(filename)[1].lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise DatasetLoadError(
            f"Unsupported file type '{extension or 'unknown'}'. Please upload CSV or Excel (.xlsx / .xls) files."
        )
    warnings = []
    try:
        if extension in EXCEL_EXTENSIONS:
            book = pd.ExcelFile(io.BytesIO(file_bytes))
            used = sheet_name if sheet_name in book.sheet_names else _pick_data_sheet(book)
            df = book.parse(used)
            result = LoadResult(df, filename, "excel", list(book.sheet_names), used)
            if len(book.sheet_names) > 1 and sheet_name is None:
                warnings.append(f"Workbook has {len(book.sheet_names)} sheets; sheet '{used}' was selected automatically.")
        else:
            text, encoding = _decode(file_bytes)
            delimiter = _detect_delimiter(text, extension)
            df = pd.read_csv(io.StringIO(text), sep=delimiter, low_memory=False)
            result = LoadResult(df, filename, "csv", [], "", encoding, delimiter)
    except DatasetLoadError:
        raise
    except pd.errors.EmptyDataError as exc:
        raise DatasetLoadError("The file has no readable data.") from exc
    except Exception as exc:
        raise DatasetLoadError(f"Could not read the file: {exc}") from exc

    if df.empty or df.shape[1] == 0:
        raise DatasetLoadError("The file was read but it contains no rows or no columns.")
    empty_cols = [c for c in df.columns if df[c].isna().all()]
    if empty_cols:
        warnings.append(f"{len(empty_cols)} column(s) are completely empty: {', '.join(map(str, empty_cols[:5]))}")
    result.df = _clean_columns(df, warnings)
    result.warnings = warnings
    return result
