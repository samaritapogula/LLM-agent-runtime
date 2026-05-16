"""
parsers.py — extract plain text from PDF, CSV, and Excel files.

Public API:
    parse_file(path: str) -> str          — truncated to MAX_CHARS (for read_file tool)
    parse_file_full(path: str) -> str     — full text (for document_search)
"""

from __future__ import annotations

import csv
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

MAX_CHARS = 20_000


# ---------------------------------------------------------------------------
# Public entry points
# ---------------------------------------------------------------------------

def parse_file(path: str) -> str:
    """
    Extract text and truncate to MAX_CHARS.
    Used by the read_file tool for small-to-medium files.
    """
    text = _extract(path)
    return _truncate(text, path)


def parse_file_full(path: str) -> str:
    """
    Extract the complete text of a file with no truncation.
    Used by document_search so TF-IDF can rank across the whole document.
    """
    return _extract(path)


# ---------------------------------------------------------------------------
# Internal dispatcher
# ---------------------------------------------------------------------------

def _extract(path: str) -> str:
    p = Path(path)

    if not p.exists():
        raise FileNotFoundError(f"File not found: {path}")
    if p.stat().st_size == 0:
        raise ValueError(f"File is empty: {path}")

    ext = p.suffix.lower()
    dispatch = {
        ".pdf":  _parse_pdf,
        ".csv":  _parse_csv,
        ".xlsx": _parse_excel,
        ".xls":  _parse_excel,
    }

    if ext not in dispatch:
        raise ValueError(
            f"Unsupported file type '{ext}'. "
            f"Supported: {', '.join(dispatch)}"
        )

    return dispatch[ext](p)


# ---------------------------------------------------------------------------
# Format-specific parsers
# ---------------------------------------------------------------------------

def _parse_pdf(path: Path) -> str:
    try:
        import pdfplumber
    except ImportError:
        raise ImportError(
            "pdfplumber is required for PDF parsing. Run: pip install pdfplumber"
        )

    try:
        with pdfplumber.open(path) as pdf:
            if not pdf.pages:
                raise ValueError(f"PDF has no pages: {path}")
            parts: list[str] = []
            for i, page in enumerate(pdf.pages, start=1):
                text = page.extract_text() or ""
                if text.strip():
                    parts.append(f"--- Page {i} ---\n{text.strip()}")

        if not parts:
            raise ValueError(
                f"PDF contains no extractable text "
                f"(may be scanned/image-only): {path}"
            )
        return "\n\n".join(parts)

    except (ValueError, ImportError):
        raise
    except Exception as exc:
        raise ValueError(f"Could not read PDF '{path}': {exc}") from exc


def _parse_csv(path: Path) -> str:
    try:
        return _parse_csv_pandas(path)
    except ImportError:
        logger.info("pandas not available; using stdlib csv for %s", path)
        return _parse_csv_stdlib(path)


def _parse_csv_pandas(path: Path) -> str:
    import pandas as pd

    try:
        df = pd.read_csv(path, engine="python")
    except pd.errors.EmptyDataError:
        raise ValueError(f"CSV file is empty or has no columns: {path}")
    except Exception as exc:
        raise ValueError(f"Could not read CSV '{path}': {exc}") from exc

    if df.empty:
        raise ValueError(f"CSV has no data rows: {path}")

    rows, cols = df.shape
    return f"CSV: {rows} rows × {cols} columns\n\n" + df.to_string(index=False)


def _parse_csv_stdlib(path: Path) -> str:
    try:
        with open(path, newline="", encoding="utf-8", errors="replace") as f:
            rows = list(csv.reader(f))
    except Exception as exc:
        raise ValueError(f"Could not read CSV '{path}': {exc}") from exc

    if not rows:
        raise ValueError(f"CSV file is empty: {path}")

    lines = [",".join(row) for row in rows]
    return f"CSV: {len(rows) - 1} rows × {len(rows[0])} columns\n\n" + "\n".join(lines)


def _parse_excel(path: Path) -> str:
    ext = path.suffix.lower()

    # .xls requires xlrd; .xlsx uses openpyxl
    if ext == ".xls":
        return _parse_excel_xls(path)
    return _parse_excel_xlsx(path)


def _parse_excel_xlsx(path: Path) -> str:
    try:
        import openpyxl
    except ImportError:
        raise ImportError(
            "openpyxl is required for .xlsx parsing. Run: pip install openpyxl"
        )

    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:
        raise ValueError(f"Could not open Excel file '{path}': {exc}") from exc

    parts: list[str] = []
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows = list(ws.iter_rows(values_only=True))
        while rows and all(cell is None for cell in rows[-1]):
            rows.pop()
        if not rows:
            continue
        lines = [
            "\t".join("" if cell is None else str(cell) for cell in row)
            for row in rows
        ]
        parts.append(f"--- Sheet: {sheet_name} ---\n" + "\n".join(lines))

    wb.close()
    if not parts:
        raise ValueError(f"Excel file has no data in any sheet: {path}")
    return "\n\n".join(parts)


def _parse_excel_xls(path: Path) -> str:
    try:
        import pandas as pd
        sheets = pd.read_excel(path, sheet_name=None, engine="xlrd")
        parts = [
            f"--- Sheet: {name} ---\n{df.to_string(index=False)}"
            for name, df in sheets.items()
        ]
        if not parts:
            raise ValueError(f"Excel file has no data in any sheet: {path}")
        return "\n\n".join(parts)
    except ImportError:
        raise ImportError(
            "pandas and xlrd are required for .xls parsing. "
            "Run: pip install pandas xlrd"
        )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _truncate(text: str, path: str) -> str:
    if len(text) <= MAX_CHARS:
        return text
    logger.warning("File '%s' truncated to %d characters.", path, MAX_CHARS)
    notice = (
        f"\n\n[Document truncated: showing first {MAX_CHARS:,} of "
        f"{len(text):,} characters. "
        f"Use search_document for targeted questions about this file.]"
    )
    return text[:MAX_CHARS] + notice
