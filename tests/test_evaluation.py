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
