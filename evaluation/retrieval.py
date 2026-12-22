"""Measure document search on its own, with no model: does search_document return
the section that contains the answer? Free and deterministic.

Hit@k = share of queries whose answer appears in the top k returned sections.
Run:  python -m evaluation.retrieval      (writes evaluation/retrieval_results.md)
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from document_search import search_file

HERE = Path(__file__).resolve().parent
PDF = str(HERE.parent / "sample_files" / "apple_annual_report.pdf")
K = (1, 3, 5)


def rank_of(query: str, expect: str, k: int = max(K)) -> int | None:
    """1-based position of the first returned section containing `expect`, or None."""
    out = search_file(PDF, query, max_chunks=k)
    sections = re.split(r"--- Chunk \d+.*? ---", out)[1:]
    for i, s in enumerate(sections, 1):
        if expect in s:
            return i
    return None


def main() -> None:
    cases = json.loads((HERE / "retrieval_cases.json").read_text())
    ranks = [rank_of(c["query"], c["expect"]) for c in cases]
    n = len(cases)
    hits = {k: sum(r is not None and r <= k for r in ranks) for k in K}
    mrr = sum(1 / r for r in ranks if r) / n
    rows = [f"| {c['query']} | {c['expect']} | {r or '—'} |" for c, r in zip(cases, ranks)]
    text = (f"# Retrieval results (TF-IDF, no model)\n\n{n} queries on Apple's 2025 10-K "
            f"(reworded queries included).\n\n" +
            "\n".join(f"- Hit@{k}: **{hits[k]}/{n}** ({hits[k] / n:.0%})" for k in K) +
            f"\n- MRR: **{mrr:.2f}**\n\n| Query | Answer text | Rank |\n|---|---|---|\n" + "\n".join(rows) + "\n")
    (HERE / "retrieval_results.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
