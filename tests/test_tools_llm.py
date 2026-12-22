import json
import os

import httpx
import pytest
from openai import APIConnectionError

import document_search
import llm
import tools


def run(name, **args):
    return tools.execute_tool(name, json.dumps(args))


def test_calculate():
    assert run("calculate", expression="2 + 3 * 4") == "14"
    assert run("calculate", expression="__import__('os')").startswith("Error")


def test_unknown_tool_and_bad_json():
    assert "unknown tool" in tools.execute_tool("nope", "{}")
    assert "could not parse" in tools.execute_tool("calculate", "{bad")


def test_reads_sample_file_by_short_and_full_path():
    assert "Error" not in run("read_file", path="apple_revenue.csv")
    assert "Error" not in run("read_file", path="sample_files/apple_revenue.csv")


def test_blocks_files_outside_sample_folder(tmp_path):
    secret = tmp_path / "private.csv"
    secret.write_text("name,value\nsecret_row,1\n")
    for tool in ("read_file", "search_document"):
        out = run(tool, path=str(secret), **({"query": "secret"} if tool == "search_document" else {}))
        assert "access denied" in out and "secret_row" not in out
    assert "access denied" in run("read_file", path="../README.md")


def test_search_says_not_found_instead_of_returning_random_text(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "FILES_DIR", tmp_path)
    f = tmp_path / "d.csv"
    f.write_text("fruit,price\napple,1\nbanana,2\n")
    assert "apple" in run("search_document", path=str(f), query="apple price")
    assert run("search_document", path=str(f), query="quarterly dividend").startswith("No section")


def test_search_sees_file_edits(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "FILES_DIR", tmp_path)
    f = tmp_path / "d.csv"
    f.write_text("fruit,price\napple,1\n")
    run("search_document", path=str(f), query="apple")
    f.write_text("fruit,price\nmango,9\n")
    os.utime(f, (1, 2))   # force a different mtime even on coarse clocks
    assert "mango" in run("search_document", path=str(f), query="mango")


def test_connection_errors_are_retried(monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    attempts = []

    class Completions:
        @staticmethod
        def create(**kw):
            attempts.append(1)
            if len(attempts) < 3:
                raise APIConnectionError(request=httpx.Request("POST", "http://x"))
            return type("R", (), {"choices": [type("C", (), {"message": "ok"})]})

    client = type("Client", (), {"chat": type("Chat", (), {"completions": Completions})})
    assert llm.get_response(client, "m", [], 10) == "ok"
    assert len(attempts) == 3


def test_empty_model_rejected(monkeypatch):
    monkeypatch.setattr(llm, "load_dotenv", lambda: None)
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    monkeypatch.setenv("OPENROUTER_BASE_URL", "http://x")
    monkeypatch.setenv("OPENROUTER_MODEL", "")
    with pytest.raises(ValueError, match="OPENROUTER_MODEL"):
        llm.load_config()


def test_session_roundtrip(tmp_path, monkeypatch):
    import session
    monkeypatch.setattr(session, "DB_PATH", tmp_path / "s.db")
    session.init_db()
    msgs = [{"role": "system", "content": "s"}, {"role": "user", "content": "hi"}]
    session.save_session("t1", msgs)
    assert session.load_session("t1") == msgs
    assert session.load_session("missing") is None
