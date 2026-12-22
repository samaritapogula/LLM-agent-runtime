import time

import session
from evaluation import stress
from runtime import Runtime


def test_parallel_sessions_stay_separate_and_ordered(tmp_path, monkeypatch):
    monkeypatch.setattr(session, "DB_PATH", tmp_path / "s.db")
    monkeypatch.setattr(stress, "LATENCY", 0.05)
    rt = Runtime(stress.FakeModel(), "fake", workers=20)
    start = time.perf_counter()
    futures = [rt.submit(f"s{i % 10}", f"q{i}") for i in range(40)]
    replies = [f.result() for f in futures]
    elapsed = time.perf_counter() - start
    rt.close()

    # 4 turns per session, each 2 calls of 0.05s: ~0.4s in parallel vs ~4s sequentially.
    assert elapsed < 2.0
    for i in range(10):
        msgs = session.load_session(f"s{i}")
        users = [m["content"] for m in msgs if m["role"] == "user"]
        assert users == [f"q{i + 10 * k}" for k in range(4)]   # only its own turns, in order
    assert replies[0] == "The answer is 2."                       # tool result reached the answer
