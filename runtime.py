"""Serve many chat sessions at once with a thread pool.

Each session keeps its own Agent and history. Requests for different sessions run
in parallel; requests for the same session run one at a time, in the order they were
submitted (one queue per session), so a
history is never written by two threads at once. Every finished turn is saved to
SQLite, so a session survives a restart.
"""
from __future__ import annotations

import threading
from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor

import session
from agent import Agent
from tools import get_tool_schemas


class Runtime:
    def __init__(self, client, model: str, max_tokens: int = 800, workers: int = 32):
        self.client, self.model, self.max_tokens = client, model, max_tokens
        self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="agent")
        self._agents: dict[str, Agent] = {}
        self._queues: dict[str, deque] = {}   # pending (text, future) per session
        self._busy: set[str] = set()          # sessions with a drain task running
        self._guard = threading.Lock()
        session.init_db()

    def _agent(self, session_id: str) -> Agent:
        if session_id not in self._agents:
            self._agents[session_id] = Agent(
                self.client, self.model, self.max_tokens, get_tool_schemas(),
                messages=session.load_session(session_id),
            )
        return self._agents[session_id]

    def submit(self, session_id: str, text: str) -> Future:
        fut: Future = Future()
        with self._guard:
            self._queues.setdefault(session_id, deque()).append((text, fut))
            if session_id not in self._busy:  # one drain task per session keeps turns in order
                self._busy.add(session_id)
                self.pool.submit(self._drain, session_id)
        return fut

    def _drain(self, session_id: str) -> None:
        while True:
            with self._guard:
                q = self._queues[session_id]
                if not q:
                    self._busy.discard(session_id)
                    return
                text, fut = q.popleft()
                agent = self._agent(session_id)
            if not fut.set_running_or_notify_cancel():
                continue
            try:
                reply = agent.chat(text)
                session.save_session(session_id, agent.messages)
                fut.set_result(reply)
            except Exception as e:
                fut.set_exception(e)

    def close(self) -> None:
        self.pool.shutdown(wait=True)
