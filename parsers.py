"""
parsers.py — extract plain text from PDF, CSV, and Excel files.

Public API:
    parse_file(path: str) -> str

All functions return plain text.  Callers do not need to know the file type.
"""

from __future__ import annotations

import csv
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# Characters kept per file.  Keeps the text inside typical LLM context limits.
MAX_CHARS = 8_000


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def parse_file(path: str) -> str:
    """
    Detect the file type by extension and extract readable text.

    Raises:
        FileNotFoundError  — path does not exist
        ValueError         — unsupported or unreadable file
    """
    p = Path(path)

    if not p.exists():
        raise FileNotFoundError(f"File not found: {path}")

    if p.stat().st_size == 0:
        raise ValueError(f"File is empty: {path}")

    ext = p.suffix.lower()

    parsers = {
        ".pdf":  _parse_pdf,
        ".csv":  _parse_csv,
        ".xlsx": _parse_excel,
        ".xls":  _parse_excel,
    }

    if ext not in parsers:
        raise ValueError(
            f"Unsupported file type '{ext}'. "
            f"Supported: {', '.join(parsers)}"
        )

    text = parsers[ext](p)
    return _truncate(text, path)


# ---------------------------------------------------------------------------
# Format-specific parsers
# ---------------------------------------------------------------------------

def _parse_pdf(path: Path) -> str:
    try:
        import pdfplumber
    except ImportError:
        raise ImportError("pdfplumber is required for PDF parsing. Run: pip install pdfplumber")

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
            raise ValueError(f"PDF contains no extractable text (may be scanned/image-only): {path}")

        return "\n\n".join(parts)

    except (ValueError, ImportError):
        raise
    except Exception as exc:
        raise ValueError(f"Could not read PDF '{path}': {exc}") from exc


def _parse_csv(path: Path) -> str:
    # Try pandas first (better encoding handling); fall back to stdlib csv.
    try:
        return _parse_csv_pandas(path)
    except ImportError:
        logger.info("pandas not available; using stdlib csv for %s", path)
        return _parse_csv_stdlib(path)


def _parse_csv_pandas(path: Path) -> str:
    import pandas as pd  # noqa: PLC0415

    try:
        # engine="python" handles more delimiter edge cases than the C engine.
        df = pd.read_csv(path, engine="python")
    except pd.errors.EmptyDataError:
        raise ValueError(f"CSV file is empty or has no columns: {path}")
    except Exception as exc:
        raise ValueError(f"Could not read CSV '{path}': {exc}") from exc

    if df.empty:
        raise ValueError(f"CSV has no data rows: {path}")

    rows, cols = df.shape
    header = f"CSV: {rows} rows × {cols} columns\n\n"
    return header + df.to_string(index=False)


def _parse_csv_stdlib(path: Path) -> str:
    try:
        with open(path, newline="", encoding="utf-8", errors="replace") as f:
            reader = csv.reader(f)
            rows = list(reader)
    except Exception as exc:
        raise ValueError(f"Could not read CSV '{path}': {exc}") from exc

    if not rows:
        raise ValueError(f"CSV file is empty: {path}")

    lines = [",".join(row) for row in rows]
    header = f"CSV: {len(rows) - 1} rows × {len(rows[0])} columns\n\n"
    return header + "\n".join(lines)


def _parse_excel(path: Path) -> str:
    try:
        import openpyxl
    except ImportError:
        raise ImportError("openpyxl is required for Excel parsing. Run: pip install openpyxl")

    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:
        raise ValueError(f"Could not open Excel file '{path}': {exc}") from exc

    parts: list[str] = []

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows = list(ws.iter_rows(values_only=True))

        # Strip trailing all-None rows (common in large Excel files)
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


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _truncate(text: str, path: str) -> str:
    """Trim to MAX_CHARS and append a clear notice if truncated."""
    if len(text) <= MAX_CHARS:
        return text

    logger.warning("File '%s' truncated to %d characters.", path, MAX_CHARS)
    notice = (
        f"\n\n[Document truncated: showing first {MAX_CHARS:,} of "
        f"{len(text):,} characters. Ask about a specific section for more detail.]"
    )
    return text[:MAX_CHARS] + notice
