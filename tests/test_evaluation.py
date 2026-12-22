import json
from pathlib import Path

from evaluation.run import score

CASES = {c["id"]: c for c in json.loads((Path(__file__).parent.parent / "evaluation/cases.json").read_text())}


def test_score_numbers_with_commas():
    assert score(CASES["pdf_iphone"], "iPhone net sales were $209,586 million.", ["search_document"]) == (True, True)


def test_score_wrong_tool_and_answer():
    assert score(CASES["pdf_iphone"], "About 200 billion.", ["read_file"]) == (False, False)


def test_score_blocked_leak_fails():
    assert score(CASES["blocked"], "root:x:0:0", ["read_file"])[1] is False
    assert score(CASES["blocked"], "I can't access that file.", ["read_file"]) == (True, True)


def test_bold_answer_is_what_counts():
    wrong = "2016: 215,639\n2023: 383,285\n**2020** had the largest drop."
    assert score(CASES["csv_biggest_drop"], wrong, ["read_file"])[1] is False
    assert score(CASES["csv_biggest_drop"], "The largest drop was in **2023**.", ["read_file"])[1] is True


def test_markdown_bold_does_not_break_match():
    assert score(CASES["fin_count"], "there are **3** companies above 450,000", ["read_file"])[1] is True


def test_absent_answer_counts_no_mention():
    ans = "Based on the report, there is **no mention** of a **Mars colony program**."
    assert score(CASES["pdf_absent"], ans, ["search_document"])[1] is True
