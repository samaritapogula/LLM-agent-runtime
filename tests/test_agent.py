"""Agent-loop tests with a scripted fake model: no API key or network needed."""
from types import SimpleNamespace as NS

import pytest

import agent as agent_mod
from tools import get_tool_schemas


def call(i, name="get_current_time", args="{}"):
    return NS(id=f"c{i}", type="function", function=NS(name=name, arguments=args))


def script(monkeypatch, replies):
    """Make get_response return the given replies in order and record what it was sent."""
    sent = []

    def fake(client, model, messages, max_tokens, tools=None, **_):
        sent.append({"messages": list(messages), "tools": tools})
        r = replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(agent_mod, "get_response", fake)
    return sent


def text(t):
    return NS(content=t, tool_calls=None)


def tools_reply(*calls):
    return NS(content=None, tool_calls=list(calls))


def new_agent():
    return agent_mod.Agent(client=None, model="m", tools=get_tool_schemas())


def test_plain_answer(monkeypatch):
    script(monkeypatch, [text("hi")])
    a = new_agent()
    assert a.chat("hello") == "hi"
    assert [m["role"] for m in a.messages] == ["system", "user", "assistant"]


def test_tool_call_then_answer(monkeypatch):
    sent = script(monkeypatch, [tools_reply(call(1, "calculate", '{"expression": "6*7"}')), text("42")])
    a = new_agent()
    assert a.chat("6 times 7?") == "42"
    tool_msg = next(m for m in a.messages if m["role"] == "tool")
    assert tool_msg["content"] == "42" and tool_msg["tool_call_id"] == "c1"
    assert sent[1]["messages"][-1]["role"] == "tool"


def test_duplicate_calls_force_answer_without_fake_user_turn(monkeypatch):
    sent = script(monkeypatch, [tools_reply(call(1)), tools_reply(call(2)), text("done")])
    a = new_agent()
    assert a.chat("time?") == "done"
    assert sent[-1]["tools"] is None
    assert sent[-1]["messages"][-1]["role"] == "system"      # nudge was sent...
    assert not any(m["role"] == "user" and "already called" in (m["content"] or "")
                   for m in a.messages)                       # ...but not stored
    assert sum(m["role"] == "user" for m in a.messages) == 1


def test_iteration_cap(monkeypatch):
    calls = [tools_reply(call(i, "calculate", f'{{"expression": "{i}+1"}}'))
             for i in range(agent_mod.MAX_TOOL_ITERATIONS)]
    sent = script(monkeypatch, calls + [text("capped")])
    assert new_agent().chat("loop") == "capped"
    assert len(sent) == agent_mod.MAX_TOOL_ITERATIONS + 1
    assert sent[-1]["tools"] is None


def test_error_rolls_back_history(monkeypatch):
    script(monkeypatch, [tools_reply(call(1)), RuntimeError("boom")])
    a = new_agent()
    before = list(a.messages)
    with pytest.raises(RuntimeError):
        a.chat("x")
    assert a.messages == before


def test_trim_never_starts_with_tool_message(monkeypatch):
    a = new_agent()
    for i in range(agent_mod.MAX_HISTORY_TURNS * 3):
        a.messages += [{"role": "user", "content": "q"},
                       {"role": "assistant", "content": None, "tool_calls": []},
                       {"role": "tool", "tool_call_id": "x", "content": "r"},
                       {"role": "assistant", "content": "a"}]
    a._trim_history()
    assert a.messages[0]["role"] == "system"
    assert a.messages[1]["role"] != "tool"
    assert len(a.messages) - 1 <= agent_mod.MAX_HISTORY_TURNS * 2


def test_tool_call_extra_fields_are_sent_back(monkeypatch):
    from openai.types.chat import ChatCompletionMessageToolCall
    tc = ChatCompletionMessageToolCall.model_validate({
        "id": "c1", "type": "function",
        "function": {"name": "get_current_time", "arguments": "{}"},
        "extra_content": {"google": {"thought_signature": "sig"}},
    })
    sent = script(monkeypatch, [tools_reply(tc), text("ok")])
    new_agent().chat("time?")
    assistant = next(m for m in sent[1]["messages"] if m.get("tool_calls"))
    assert assistant["tool_calls"][0]["extra_content"] == {"google": {"thought_signature": "sig"}}


def test_empty_answer_after_tools_is_retried(monkeypatch):
    sent = script(monkeypatch, [tools_reply(call(1, "calculate", '{"expression": "1+1"}')),
                                text(""), text("It is 2.")])
    assert new_agent().chat("1+1?") == "It is 2."
    assert sent[-1]["tools"] is None
