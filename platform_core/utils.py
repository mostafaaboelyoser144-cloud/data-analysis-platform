"""Shared helpers used by every module of the platform."""
import re

import numpy as np
import pandas as pd

DEFAULT_PLACEHOLDERS = [
    "", "n/a", "na", "n.a.", "nan", "null", "unknown", "not specified",
    "unspecified", "missing", "?", "undefined", "unknown_category",
]

_UNITS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90,
}

_NUMBER_RE = re.compile(r"-?\d+(?:\.\d+)?")
_RANGE_RE = re.compile(r"\d+\s*(?:-|to)\s*\d+")
_NUMERIC_TEXT_RE = re.compile(
    r"^\s*[$\u20ac\u00a3]?\s*[-+]?\d[\d,]*(?:\.\d+)?\s*(?:%|[A-Za-z]{1,10}(?:\s[A-Za-z]{1,10})?)?\s*$"
)


def is_text_like(series):
    """True for object / string dtypes (works with pandas 2 and pandas 3)."""
    return series.dtype == object or isinstance(series.dtype, pd.StringDtype)


def is_numeric(series):
    return pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series)


def words_to_number(text):
    """'fifty years' -> 50, 'twenty five' -> 25, 'one hundred' -> 100.

    Returns None unless the text is made of number words (plus at most one unit word).
    """
    tokens = re.findall(r"[a-z]+", str(text).lower())
    if not tokens:
        return None
    total, current, found, other = 0, 0, False, 0
    for token in tokens:
        if token in _UNITS:
            current += _UNITS[token]
            found = True
        elif token == "hundred":
            current = (current or 1) * 100
            found = True
        elif token == "thousand":
            total += (current or 1) * 1000
            current = 0
            found = True
        elif token != "and":
            other += 1
    if not found or other > 1:
        return None
    return float(total + current)


def parse_number(value):
    """Convert one raw value to float or NaN.

    Accepts numbers, numeric strings (spaces, thousands commas, currency, %, one short unit
    such as 'hours' or 'GPA') and English number words. Ranges ('25-34 years old') and sentences
    ('Less than 20 employees') are NOT numbers.
    """
    if value is None or isinstance(value, bool):
        return np.nan
    if isinstance(value, (int, float, np.integer, np.floating)):
        return float(value)
    text = str(value).strip()
    if not text or _RANGE_RE.search(text):
        return np.nan
    if _NUMERIC_TEXT_RE.match(text):
        cleaned = re.sub(r"(?<=\d),(?=\d)", "", text)
        match = _NUMBER_RE.search(cleaned)
        return float(match.group()) if match else np.nan
    word_value = words_to_number(text) if not re.search(r"\d", text) else None
    return np.nan if word_value is None else word_value


def smart_to_numeric(series):
    """Numeric conversion based on parse_number (unique values are parsed once)."""
    if is_numeric(series):
        return series.astype(float)
    unique = series.dropna().unique()
    mapping = {value: parse_number(value) for value in unique}
    return series.map(mapping).astype(float)


def numeric_success_rate(series):
    """Share of non-null values that can be read as numbers (0..1)."""
    non_null = series.dropna()
    if non_null.empty:
        return 0.0
    if is_numeric(series):
        return 1.0
    parsed = smart_to_numeric(non_null)
    return float(parsed.notna().mean())


def normalise_key(value):
    """Lower-case, trimmed, single-spaced text used to compare spellings."""
    return re.sub(r"\s+", " ", str(value).strip()).lower()


def format_pct(value, digits=1):
    return f"{value:.{digits}f}%"


def looks_like_identifier(series, name=""):
    """Unique, ID-named column (e.g. ResponseId, student_id)."""
    non_null = series.dropna()
    if non_null.empty:
        return False
    label = str(name).lower()
    id_named = label == "id" or label.endswith("id") or "_id" in label or label.startswith("id_")
    return id_named and non_null.nunique() / len(non_null) >= 0.95


def string_mask(series):
    """Boolean mask of cells that hold text (fast path for pandas string dtype)."""
    if isinstance(series.dtype, pd.StringDtype):
        return series.notna()
    return series.map(lambda v: isinstance(v, str)).fillna(False).astype(bool)


def map_unique(series, func, dtype=None):
    """Apply `func` once per distinct value and map the result back (much faster than Series.map(func))."""
    unique = series.dropna().unique()
    mapping = {value: func(value) for value in unique}
    result = series.map(mapping)
    return result.astype(dtype) if dtype else result
