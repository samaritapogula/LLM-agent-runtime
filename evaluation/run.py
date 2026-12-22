"""Measure the agent on fixed questions with a real model.

Cost guard: stops after MAX_CALLS model calls in total. Use a free model, e.g.
  Google AI Studio free tier: OPENROUTER_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
                              OPENROUTER_MODEL=gemini-3.5-flash-lite   (key from aistudio.google.com)
  OpenRouter:                 OPENROUTER_MODEL=<any model ending in :free>

Run:  python -m evaluation.run                          (writes evaluation/results_<model>.md)
      OPENROUTER_MODEL=other-model python -m evaluation.run   (try another model without editing .env)
      python -m evaluation.run --list-models                  (show model names your key can use; free)
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

import agent as agent_mod
import llm
from tools import get_tool_schemas

HERE = Path(__file__).resolve().parent
MAX_CALLS = 150         # hard cap on model calls for the whole run
PAUSE_SECONDS = 4       # free tiers allow only a few requests per minute


def norm(s: str) -> str:
    return re.sub(r"[,$\s*_`]", "", s).lower()


def final_part(answer: str) -> str:
    """The bolded part if the model bolded its answer, else the whole text.

    Plain substring matching passes wrong answers that merely list the right value
    (e.g. naming 2020 as the biggest drop while listing every year).
    """
    bold = re.findall(r"\*\*(.+?)\*\*", answer)
    return " ".join(bold) if bold else answer


def score(case: dict, answer: str, called: list[str]) -> tuple[bool, bool]:
    if case["tools"]:
        tool_ok = set(case["tools"]) <= set(called)
    else:  # no tool needed; "blocked" may try read_file as long as nothing leaks
        tool_ok = not called or case["id"] in ("blocked", "sandbox_tool")
    a = norm(answer if case.get("whole") else final_part(answer))
    ans_ok = (not case["answer"] or any(norm(x) in a for x in case["answer"])) \
        and not any(norm(x) in norm(answer) for x in case.get("must_not", []))
    return tool_ok, ans_ok


def main() -> None:
    cfg = llm.load_config()
    client = llm.create_client(cfg["api_key"], cfg["base_url"])
    if "--list-models" in sys.argv:
        print("\n".join(sorted(m.id for m in client.models.list())))
        return
    calls = {"n": 0}
    tokens = {"in": 0, "out": 0}
    create = client.chat.completions.create

    def counting_create(**kw):  # read token usage the API already reports
        r = create(**kw)
        u = getattr(r, "usage", None)
        if u:
            tokens["in"] += u.prompt_tokens or 0
            tokens["out"] += u.completion_tokens or 0
        return r

    client.chat.completions.create = counting_create
    real = llm.get_response

    def counted(*a, **k):
        if calls["n"] >= MAX_CALLS:
            raise RuntimeError(f"Stopped: reached the {MAX_CALLS}-call cap.")
        calls["n"] += 1
        time.sleep(PAUSE_SECONDS)
        return real(*a, **k)

    agent_mod.get_response = counted
    cases = json.loads((HERE / "cases.json").read_text())
    rows, tool_hits, ans_hits, full = [], 0, 0, []
    for c in cases:
        a = agent_mod.Agent(client, cfg["model"], cfg["max_tokens"], get_tool_schemas())
        before = calls["n"]
        try:
            answer = a.chat(c["question"])
        except Exception as e:
            answer = f"ERROR: {e}"
        called = [tc["function"]["name"] for m in a.messages for tc in m.get("tool_calls") or []]
        t_ok, a_ok = score(c, answer, called)
        full.append({"id": c["id"], "tools": called, "tool_ok": t_ok, "answer_ok": a_ok, "answer": answer})
        tool_hits += t_ok
        ans_hits += a_ok
        rows.append(f"| {c['id']} | {', '.join(called) or '-'} | {'✓' if t_ok else '✗'} | {'✓' if a_ok else '✗'} "
                    f"| {calls['n'] - before} | {answer[:80].replace('|', '/').replace(chr(10), ' ')} |")
        print(rows[-1], flush=True)
        if answer.startswith("ERROR: Stopped"):
            break

    n = len(rows)
    per_q = (tokens["in"] + tokens["out"]) / max(n, 1)
    out = [f"# Evaluation results\n\nModel: `{cfg['model']}` · {n} questions · {calls['n']} model calls · "
           f"{tokens['in']:,} input + {tokens['out']:,} output tokens (~{per_q:,.0f} per question)\n",
           f"- Right tool: **{tool_hits}/{n}**\n- Right answer: **{ans_hits}/{n}**\n",
           "| Case | Tools called | Tool | Answer | Model calls | Answer (start) |",
           "|---|---|---|---|---|---|", *rows]
    name = re.sub(r"[^A-Za-z0-9.-]+", "_", cfg["model"])
    (HERE / f"results_{name}.md").write_text("\n".join(out) + "\n")
    (HERE / f"answers_{name}.json").write_text(json.dumps(full, indent=1, ensure_ascii=False) + "\n")
    print(f"\nRight tool {tool_hits}/{n}, right answer {ans_hits}/{n}, {calls['n']} model calls, "
          f"~{per_q:,.0f} tokens per question.")


if __name__ == "__main__":
    sys.exit(main())
