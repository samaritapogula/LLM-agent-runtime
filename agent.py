from __future__ import annotations

import json
import logging

from llm import get_response
from tools import get_schemas, execute

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are a helpful assistant. "
    "Always use the conversation history to answer follow-up questions. "
    "Use tools whenever they are helpful to answer the user's request."
)

# Maximum number of user/assistant turns to keep
MAX_HISTORY_TURNS = 20


class Agent:
    def __init__(
        self,
        client,
        model: str,
        max_tokens: int = 1024,
    ):
        self.client = client
        self.model = model
        self.max_tokens = max_tokens

        # Load all registered tool schemas
        self.tools = get_schemas()

        # Initialize conversation history with system prompt
        self.messages: list[dict] = [
            {
                "role": "system",
                "content": SYSTEM_PROMPT,
            }
        ]

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def chat(self, user_input: str) -> str:
        """
        Process one user turn and return the assistant's final response.
        """
        # Add user message
        self._append(
            {
                "role": "user",
                "content": user_input,
            }
        )

        try:
            # First model call
            response_msg = get_response(
                client=self.client,
                model=self.model,
                messages=self.messages,
                max_tokens=self.max_tokens,
                tools=self.tools,
            )

            return self._handle_response(response_msg)

        except Exception:
            # Roll back the last user message if anything fails
            self.messages.pop()
            raise

    def reset(self) -> None:
        """
        Clear conversation history while keeping the system prompt.
        """
        self.messages = [self.messages[0]]

    # ------------------------------------------------------------------
    # Internal Helpers
    # ------------------------------------------------------------------

    def _handle_response(self, msg) -> str:
        """
        Handle either:
        - A normal text response
        - A tool-calling response
        """
        # If the model requested tools, execute them
        if getattr(msg, "tool_calls", None):
            return self._handle_tool_calls(msg)

        # Normal text response
        text = (msg.content or "").strip()

        self._append(
            {
                "role": "assistant",
                "content": text,
            }
        )

        self._trim_history()
        return text

    def _handle_tool_calls(self, msg) -> str:
        """
        Execute tool calls, append results, and ask the model
        for a final answer.
        """
        # Save the assistant message containing tool calls
        assistant_message = {
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [],
        }

        for tool_call in msg.tool_calls:
            assistant_message["tool_calls"].append(
                {
                    "id": tool_call.id,
                    "type": "function",
                    "function": {
                        "name": tool_call.function.name,
                        "arguments": tool_call.function.arguments,
                    },
                }
            )

        self._append(assistant_message)

        # Execute each tool
        for tool_call in msg.tool_calls:
            tool_name = tool_call.function.name
            raw_arguments = tool_call.function.arguments

            try:
                arguments = (
                    json.loads(raw_arguments)
                    if raw_arguments
                    else {}
                )
                result = execute(tool_name, arguments)

            except Exception as e:
                result = f"Tool execution failed: {e}"

            # Append tool result
            self._append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": str(result),
                }
            )

        # Second model call: produce final response using tool results
        final_msg = get_response(
            client=self.client,
            model=self.model,
            messages=self.messages,
            max_tokens=self.max_tokens,
            tools=self.tools,
        )

        final_text = (final_msg.content or "").strip()

        # Save final assistant response
        self._append(
            {
                "role": "assistant",
                "content": final_text,
            }
        )

        self._trim_history()
        return final_text

    def _append(self, message: dict) -> None:
        """
        Append a message to the conversation history.
        """
        self.messages.append(message)

    def _trim_history(self) -> None:
        """
        Keep only the most recent turns to avoid context overflow.
        """
        system = self.messages[:1]
        turns = self.messages[1:]

        # Each turn usually consists of:
        # user + assistant (2 messages)
        if len(turns) > MAX_HISTORY_TURNS * 2:
            turns = turns[-(MAX_HISTORY_TURNS * 2):]

        self.messages = system + turns
