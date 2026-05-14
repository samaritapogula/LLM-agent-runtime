# Replace your current agent.py with this version.
# This adds optional support for loading and saving sessions.

from __future__ import annotations

import logging

from llm import get_response
from tools import execute_tool

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are a helpful assistant. "
    "Always use the conversation history to answer follow-up questions. "
    "You have access to tools. "
    "For any question about the current date, time, or other real-time information, "
    "you MUST call the appropriate tool and never answer from memory."
)

MAX_HISTORY_TURNS = 20
MAX_TOOL_ITERATIONS = 5


class Agent:
    def __init__(
        self,
        client,
        model,
        max_tokens=1024,
        tools=None,
        messages=None,  # Loaded session history (optional)
    ):
        self.client = client
        self.model = model
        self.max_tokens = max_tokens
        self.tools = tools

        # If a saved session was provided, use it.
        # Otherwise start with the default system prompt.
        if messages:
            self.messages = messages
        else:
            self.messages = [
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT,
                }
            ]

    def chat(self, user_input: str) -> str:
        snapshot = list(self.messages)
        self.messages.append(
            {
                "role": "user",
                "content": user_input,
            }
        )

        try:
            return self._run_loop()
        except Exception:
            self.messages = snapshot
            raise

    def reset(self) -> None:
        self.messages = [self.messages[0]]

    def _run_loop(self) -> str:
        for _ in range(MAX_TOOL_ITERATIONS):
            response_msg = get_response(
                self.client,
                self.model,
                self.messages,
                self.max_tokens,
                self.tools,
            )

            if not getattr(response_msg, "tool_calls", None):
                return self._finish(response_msg)

            self._execute_tool_calls(response_msg)

        final_msg = get_response(
            self.client,
            self.model,
            self.messages,
            self.max_tokens,
            tools=None,
        )
        return self._finish(final_msg)

    def _execute_tool_calls(self, response_msg) -> None:
        self.messages.append(
            {
                "role": "assistant",
                "content": response_msg.content,
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": tc.type,
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in response_msg.tool_calls
                ],
            }
        )

        for tc in response_msg.tool_calls:
            result = execute_tool(
                tc.function.name,
                tc.function.arguments,
            )

            self.messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": result,
                }
            )

    def _finish(self, response_msg) -> str:
        text = (response_msg.content or "").strip()

        self.messages.append(
            {
                "role": "assistant",
                "content": text,
            }
        )

        self._trim_history()
        return text

    def _trim_history(self) -> None:
        system = self.messages[:1]
        turns = self.messages[1:]

        if len(turns) > MAX_HISTORY_TURNS * 2:
            turns = turns[-(MAX_HISTORY_TURNS * 2):]

        self.messages = system + turns
