from __future__ import annotations

import logging

from llm import get_response
from tools import execute_tool

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a helpful assistant with access to tools.

DOCUMENT RULES (follow exactly):
- When the user mentions a PDF file or asks a question about a document, ALWAYS call search_document(path, query) first.
- The query should describe the specific information you need, e.g. "total net sales 2025" or "gross margin by product".
- Do NOT call read_file for PDFs — it only returns the beginning of the file and will not contain the answer.
- If the first search gives you the answer, respond immediately. Do not search again.
- If the first search does not contain the answer, try ONE more search with a different, more specific query.
- After at most two searches, give the best answer you can from what you found.

OTHER RULES:
- For current date or time, use get_current_time.
- For arithmetic, use calculate.
- For CSV or Excel files (not PDF), use read_file.
- Never repeat the same tool call with the same arguments.
"""

MAX_HISTORY_TURNS = 20
MAX_TOOL_ITERATIONS = 6


def _as_dict(tc) -> dict:
    if hasattr(tc, "model_dump"):
        return tc.model_dump(exclude_none=True)
    return {
        "id": tc.id,
        "type": tc.type,
        "function": {"name": tc.function.name, "arguments": tc.function.arguments},
    }


class Agent:
    def __init__(self, client, model, max_tokens=800, tools=None, messages=None):
        self.client = client
        self.model = model
        self.max_tokens = max_tokens
        self.tools = tools
        self.messages = messages or [{"role": "system", "content": SYSTEM_PROMPT}]

    def chat(self, user_input: str) -> str:
        snapshot = list(self.messages)
        self.messages.append({"role": "user", "content": user_input})
        try:
            return self._run_loop()
        except Exception:
            self.messages = snapshot
            raise

    def reset(self) -> None:
        self.messages = [self.messages[0]]

    def _run_loop(self) -> str:
        seen_calls: set[tuple[str, str]] = set()

        for iteration in range(MAX_TOOL_ITERATIONS):
            response_msg = get_response(
                self.client,
                self.model,
                self.messages,
                self.max_tokens,
                self.tools,
            )

            tool_calls = getattr(response_msg, "tool_calls", None)
            if not tool_calls:
                if iteration and not (response_msg.content or "").strip():
                    # Some models return an empty reply after many tool calls; ask once more.
                    logger.info("Empty answer after tool use. Asking again without tools.")
                    response_msg = get_response(
                        self.client, self.model, self.messages, self.max_tokens, tools=None
                    )
                return self._finish(response_msg)

            # Split into new vs duplicate calls
            new_calls, skipped = [], []
            for tc in tool_calls:
                key = (tc.function.name, tc.function.arguments)
                if key in seen_calls:
                    skipped.append(tc.function.name)
                else:
                    seen_calls.add(key)
                    new_calls.append(tc)

            if skipped:
                logger.info("Skipping duplicate tool calls: %s", skipped)

            if not new_calls:
                # All calls are duplicates — force a final text answer
                logger.info("All tool calls are duplicates. Forcing final answer.")
                # Sent once, never stored: a fake user turn would be saved to the session.
                nudge = {
                    "role": "system",
                    "content": (
                        "You already called these tools with the same arguments. "
                        "Answer now using the information already retrieved."
                    ),
                }
                final = get_response(
                    self.client, self.model, self.messages + [nudge], self.max_tokens, tools=None
                )
                return self._finish(final)

            logger.info(
                "Iteration %d: executing %d tool call(s).",
                iteration + 1,
                len(new_calls),
            )
            self._execute_tool_calls(response_msg, new_calls)

        logger.info("Iteration cap reached. Forcing final answer without tools.")
        final = get_response(
            self.client, self.model, self.messages, self.max_tokens, tools=None
        )
        return self._finish(final)

    def _execute_tool_calls(self, response_msg, calls: list) -> None:
        # Append the assistant message with only the calls we are executing
        self.messages.append({
            "role": "assistant",
            "content": response_msg.content,
            # Send calls back unchanged: some providers (Gemini 3) attach extra fields
            # such as thought signatures and reject the next request without them.
            "tool_calls": [_as_dict(tc) for tc in calls],
        })

        for tc in calls:
            result = execute_tool(tc.function.name, tc.function.arguments)
            logger.info(
                "Tool '%s' → %d chars returned.", tc.function.name, len(result)
            )
            self.messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": result,
            })

    def _finish(self, response_msg) -> str:
        text = (response_msg.content or "").strip()
        self.messages.append({"role": "assistant", "content": text})
        self._trim_history()
        return text

    def _trim_history(self) -> None:
        """
        Keep history within MAX_HISTORY_TURNS pairs.
        Never split a tool sequence (assistant+tool_calls must precede tool results).
        """
        system = self.messages[:1]
        turns = self.messages[1:]

        if len(turns) <= MAX_HISTORY_TURNS * 2:
            return

        target = turns[-(MAX_HISTORY_TURNS * 2):]
        # Walk forward past any orphaned tool-result messages
        while target and target[0].get("role") == "tool":
            target = target[1:]

        self.messages = system + target
