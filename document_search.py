"""
document_search.py — TF-IDF search over chunked document text.

Public API:
    search_file(path: str, query: str, max_chunks: int = 3) -> str
"""

from __future__ import annotations

import logging
import os
import re
from functools import lru_cache
from typing import List

logger = logging.getLogger(__name__)

MAX_CHUNK_CHARS = 1500   # smaller chunks = less broken tables
CHUNK_OVERLAP   = 200    # chars repeated between adjacent chunks
MAX_RETURN_CHARS = 4000


# ---------------------------------------------------------------------------
# Chunking
# ---------------------------------------------------------------------------

def split_into_chunks(text: str) -> List[str]:
    """
    Split text into overlapping chunks that respect natural boundaries.

    Priority:
      1. Page markers inserted by parsers.py  (--- Page N ---)
      2. Double newlines (paragraph breaks)
      3. Single newlines
      4. Hard character limit as last resort

    Overlap between chunks prevents losing context at a boundary — critical
    for financial tables where a label and its value may be on adjacent lines.
    """
    # Split on page markers first
    pages = re.split(r"(?=--- Page \d+ ---)", text)

    raw_chunks: List[str] = []
    for page in pages:
        if len(page) <= MAX_CHUNK_CHARS:
            raw_chunks.append(page.strip())
            continue

        # Split page on paragraph breaks
        paragraphs = re.split(r"\n\n+", page)
        current = ""
        for para in paragraphs:
            if len(current) + len(para) + 2 <= MAX_CHUNK_CHARS:
                current = (current + "\n\n" + para).strip()
            else:
                if current:
                    raw_chunks.append(current)
                # Para itself too long — split on single newlines
                if len(para) <= MAX_CHUNK_CHARS:
                    current = para.strip()
                else:
                    lines = para.split("\n")
                    current = ""
                    for line in lines:
                        if len(current) + len(line) + 1 <= MAX_CHUNK_CHARS:
                            current = (current + "\n" + line).strip()
                        else:
                            if current:
                                raw_chunks.append(current)
                            # Line itself too long — hard split
                            while len(line) > MAX_CHUNK_CHARS:
                                raw_chunks.append(line[:MAX_CHUNK_CHARS])
                                line = line[MAX_CHUNK_CHARS:]
                            current = line.strip()

        if current:
            raw_chunks.append(current)

    # Remove empty chunks
    raw_chunks = [c for c in raw_chunks if c.strip()]

    # Add overlap: prepend the last CHUNK_OVERLAP chars of the previous chunk
    overlapped: List[str] = []
    for i, chunk in enumerate(raw_chunks):
        if i > 0 and CHUNK_OVERLAP > 0:
            tail = raw_chunks[i - 1][-CHUNK_OVERLAP:]
            chunk = tail + "\n" + chunk
        overlapped.append(chunk)

    return overlapped


# ---------------------------------------------------------------------------
# Caching
# ---------------------------------------------------------------------------

def load_chunks(path: str) -> tuple:
    """Return cached chunks; the file's mtime is part of the key so edits are picked up."""
    return _load_chunks(path, os.path.getmtime(path))


@lru_cache(maxsize=16)
def _load_chunks(path: str, mtime: float) -> tuple:
    """
    Parse the file once and return chunks as a tuple (hashable for lru_cache).
    Cached per file path for the lifetime of the process.
    """
    from parsers import parse_file_full

    logger.info("Parsing and chunking '%s' (first call — will be cached).", path)
    text = parse_file_full(path)
    chunks = split_into_chunks(text)
    logger.info("'%s' split into %d chunks.", path, len(chunks))
    return tuple(chunks)


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------

def search_file(path: str, query: str, max_chunks: int = 3) -> str:
    """
    Return the top-ranked chunks from the document for the given query.

    Uses TF-IDF cosine similarity.  The query is appended to the corpus
    as a pseudo-document so the vectorizer learns its vocabulary too.

    Returns a formatted string ready to be returned as a tool result.
    """
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity
    except ImportError:
        return "Error: scikit-learn is required for document search. Run: pip install scikit-learn"

    chunks = list(load_chunks(path))

    if not chunks:
        return "Error: no readable content found in the document."

    # Build TF-IDF matrix with query appended
    corpus = chunks + [query]
    try:
        vectorizer = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2),   # bigrams help match "net sales", "total revenue"
            max_features=10_000,
        )
        matrix = vectorizer.fit_transform(corpus)
    except ValueError as e:
        # Fallback: vocabulary too small (e.g. all stop words)
        logger.info("TF-IDF failed (%s).", e)
        return f"No section of the document matches '{query}'. Try a more specific query."

    query_vec = matrix[-1]
    chunk_vecs = matrix[:-1]
    scores = cosine_similarity(query_vec, chunk_vecs)[0]

    # Rank and select top chunks; filter zero-score only if better chunks exist
    ranked = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)
    selected = []
    for idx, score in ranked[:max_chunks]:
        selected.append((idx, score, chunks[idx]))
        logger.info(
            "search_file: chunk %d selected (score=%.3f, len=%d)",
            idx, score, len(chunks[idx]),
        )

    if not selected or all(s == 0.0 for _, s, _ in selected):
        # Say so instead of returning unrelated text the model might answer from.
        return f"No section of the document matches '{query}'. Try different keywords."

    result = _format_chunks(selected)

    if len(result) > MAX_RETURN_CHARS:
        result = result[:MAX_RETURN_CHARS] + \
            f"\n\n[Truncated to {MAX_RETURN_CHARS} chars. Use a more specific query to get different sections.]"

    return result


def _format_chunks(selected: List[tuple]) -> str:
    parts = []
    for idx, score, text in selected:
        header = f"--- Chunk {idx + 1}" + (f" (relevance={score:.3f})" if score > 0 else "") + " ---"
        parts.append(header + "\n" + text.strip())
    return "\n\n".join(parts)
