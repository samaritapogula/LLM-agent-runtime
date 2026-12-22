"""Serve many chat sessions at once with a thread pool.

Each session keeps its own Agent and history. Requests for different sessions run
in parallel; requests for the same session run one at a time, in order, so a
history is never written by two threads at once. Every finished turn is saved to
SQLite, so a session survives a restart.
"""
from __future__ import annotations

import threading
from concurrent.futures import Future, ThreadPoolExecutor

import session
from agent import Agent
from tools import get_tool_schemas


class Runtime:
    def __init__(self, client, model: str, max_tokens: int = 800, workers: int = 32):
        self.client, self.model, self.max_tokens = client, model, max_tokens
        self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="agent")
        self._agents: dict[str, Agent] = {}
        self._locks: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()
        session.init_db()

    def _session(self, session_id: str) -> tuple[Agent, threading.Lock]:
        with self._guard:
            if session_id not in self._agents:
                self._agents[session_id] = Agent(
                    self.client, self.model, self.max_tokens, get_tool_schemas(),
                    messages=session.load_session(session_id),
                )
                self._locks[session_id] = threading.Lock()
            return self._agents[session_id], self._locks[session_id]

    def _handle(self, session_id: str, text: str) -> str:
        agent, lock = self._session(session_id)
        with lock:  # one turn at a time per session
            reply = agent.chat(text)
            session.save_session(session_id, agent.messages)
            return reply

    def submit(self, session_id: str, text: str) -> Future:
        return self.pool.submit(self._handle, session_id, text)

    def close(self) -> None:
        self.pool.shutdown(wait=True)
