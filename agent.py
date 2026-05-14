from __future__ import annotations

import logging

from llm import get_response

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are a helpful assistant. "
    "Always use the conversation history to answer follow-up questions."
)

# Trim history when it exceeds this many turns (user+assistant pairs).
MAX_HISTORY_TURNS = 20


class Agent:
    def __init__(
        self,
        client,
        model: str,
        max_tokens: int = 1024,
        tools: list[dict] | None = None,
    ):
        self.client = client
        self.model = model
        self.max_tokens = max_tokens
        self.tools = tools  # OpenAI-format tool schemas; None = no tools
        self.messages: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}]

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def chat(self, user_input: str) -> str:
        """Process one user turn. Returns assistant text (or tool result summary)."""
        self._append({"role": "user", "content": user_input})

        try:
            response_msg = get_response(
                self.client, self.model, self.messages,
                self.max_tokens, self.tools,
            )
            return self._handle_response(response_msg)
        except Exception:
            self.messages.pop()  # roll back the user message
            raise

    def reset(self) -> None:
        """Clear conversation history (keeps system prompt)."""
        self.messages = [self.messages[0]]

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _handle_response(self, msg) -> str:
        """
        Dispatch on response type.
        Currently handles text; tool_call branch is a clear extension point.
        """
        # Tool-call response (ready for Phase 2)
        if getattr(msg, "tool_calls", None):
            return self._handle_tool_calls(msg)

        # Normal text response
        text = (msg.content or "").strip()
        self._append({"role": "assistant", "content": text})
        self._trim_history()
        return text

    def _handle_tool_calls(self, msg) -> str:
        """Placeholder — execute tool calls and feed results back."""
        # Phase 2: dispatch to tool_registry.execute(call)
        raise NotImplementedError("Tool calling not yet implemented.")

    def _append(self, message: dict) -> None:
        self.messages.append(message)

    def _trim_history(self) -> None:
        """Keep history within MAX_HISTORY_TURNS to avoid context overflow."""
        system = self.messages[:1]
        turns = self.messages[1:]
        if len(turns) > MAX_HISTORY_TURNS * 2:
            turns = turns[-(MAX_HISTORY_TURNS * 2):]
        self.messages = system + turns
