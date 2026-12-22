"""Load-test the concurrent runtime against a mock LLM (costs nothing).

The fake model waits LATENCY seconds per call, asks for one calculator tool call,
then answers, so each request is 2 model calls + 1 real tool run + 1 SQLite save.
This measures the runtime (threads, locking, persistence), not a real model.

Run:  python -m evaluation.stress            (writes evaluation/stress_results.md)
"""
from __future__ import annotations

import statistics
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace as NS

import agent
import session
from runtime import Runtime

LATENCY = 0.5        # seconds per simulated model call
SESSIONS = 100
REQUESTS = 500       # spread evenly over the sessions
SEQUENTIAL_SAMPLE = 20
HERE = Path(__file__).resolve().parent


class FakeModel:
    """OpenAI-style client: chat.completions.create(...) -> response."""

    def __init__(self):
        self.chat = NS(completions=self)

    def create(self, messages, **_):
        time.sleep(LATENCY)
        if messages[-1]["role"] == "tool":
            msg = NS(content=f"The answer is {messages[-1]['content']}.", tool_calls=None)
        else:
            n = sum(m["role"] == "user" for m in messages)
            call = NS(id=f"c{n}", type="function",
                      function=NS(name="calculate", arguments=f'{{"expression": "{n} * 2"}}'))
            msg = NS(content=None, tool_calls=[call])
        return NS(choices=[NS(message=msg)])


def run(workers: int, n_requests: int, n_sessions: int) -> dict:
    rt = Runtime(FakeModel(), "fake", workers=workers)
    errors, service = 0, []
    chat = agent.Agent.chat

    def timed_chat(self, text):  # processing time of one turn, excluding queueing
        t0 = time.perf_counter()
        try:
            return chat(self, text)
        finally:
            service.append(time.perf_counter() - t0)

    agent.Agent.chat = timed_chat

    start = time.perf_counter()
    futures = []
    for i in range(n_requests):
        f = rt.submit(f"s{i % n_sessions}", f"question {i}")
        f.add_done_callback(lambda f, t0=time.perf_counter(): setattr(f, "elapsed", time.perf_counter() - t0))
        futures.append(f)
    for f in futures:
        try:
            f.result()
        except Exception:
            errors += 1
    # end-to-end latency per request, including waiting behind earlier turns of its session
    latencies = [getattr(f, "elapsed", 0.0) for f in futures]
    wall = time.perf_counter() - start
    rt.close()
    agent.Agent.chat = chat
    # Integrity: every session saved exactly its own turns, in order.
    per = n_requests // n_sessions
    intact = sum(
        sum(m["role"] == "user" for m in (session.load_session(f"s{i}") or [])) == per
        for i in range(n_sessions)
    )
    p95 = lambda xs: sorted(xs)[int(0.95 * len(xs)) - 1]
    return {"wall": wall, "rps": n_requests / wall, "svc": statistics.mean(service), "svc95": p95(service),
            "e2e": statistics.mean(latencies), "errors": errors,
            "intact": intact, "sessions": n_sessions, "requests": n_requests}


def main() -> None:
    with tempfile.TemporaryDirectory() as d:
        session.DB_PATH = Path(d) / "stress.db"
        seq = run(workers=1, n_requests=SEQUENTIAL_SAMPLE, n_sessions=SEQUENTIAL_SAMPLE)
        session.DB_PATH = Path(d) / "stress2.db"
        con = run(workers=SESSIONS, n_requests=REQUESTS, n_sessions=SESSIONS)
    speedup = con["rps"] / seq["rps"]
    rows = [
        "| Run | Workers | Sessions | Requests | Wall time | Throughput | Processing time avg / p95 | End-to-end avg | Errors | Sessions intact |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for name, w, r in (("Sequential", 1, seq), ("Concurrent", SESSIONS, con)):
        rows.append(f"| {name} | {w} | {r['sessions']} | {r['requests']} | {r['wall']:.1f}s | "
                    f"{r['rps']:.1f} req/s | {r['svc']:.2f}s / {r['svc95']:.2f}s | {r['e2e']:.2f}s | {r['errors']} | "
                    f"{r['intact']}/{r['sessions']} |")
    text = (f"# Load test (mock LLM, 0.5s latency)\n\nSimulated model latency {LATENCY}s per call, "
            f"2 calls + 1 tool run + 1 SQLite save per request.\n\n" + "\n".join(rows) +
            f"\n\n**Speedup: {speedup:.0f}× throughput vs sequential.** "
            "Processing time is one turn's own work; end-to-end adds time queued behind "
            "earlier turns (all requests are submitted at once, 5 per session in the concurrent run).\n")
    (HERE / "stress_results.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
