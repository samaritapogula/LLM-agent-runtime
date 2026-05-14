import logging

from llm import get_response
from tools import execute_tool

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are a helpful assistant. "
    "Always use the conversation history to answer follow-up questions. "
    "You have access to tools. "
    "For any question about the current date, time, or other real-time information, "
    "you MUST call the appropriate tool — never answer from memory."
)

MAX_HISTORY_TURNS = 20
MAX_TOOL_ITERATIONS = 5


class Agent:
    def __init__(self, client, model, max_tokens=1024, tools=None):
        self.client = client
        self.model = model
        self.max_tokens = max_tokens
        self.tools = tools
        self.messages: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}]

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
        for iteration in range(MAX_TOOL_ITERATIONS):
            response_msg = get_response(
                self.client,
                self.model,
                self.messages,
                self.max_tokens,
                self.tools,
            )

            tool_calls = getattr(response_msg, "tool_calls", None)

            # Log what the model decided to do — useful for debugging exactly this issue.
            if tool_calls:
                logger.warning(
                    "Iteration %d: model requested %d tool call(s): %s",
                    iteration + 1,
                    len(tool_calls),
                    [tc.function.name for tc in tool_calls],
                )
            else:
                logger.warning(
                    "Iteration %d: model returned text (no tool calls).", iteration + 1
                )

            if not tool_calls:
                return self._finish(response_msg)

            self._execute_tool_calls(response_msg)

        logger.warning(
            "Tool iteration cap (%d) reached. Requesting final answer without tools.",
            MAX_TOOL_ITERATIONS,
        )
        final_msg = get_response(
            self.client, self.model, self.messages, self.max_tokens, tools=None
        )
        return self._finish(final_msg)

    def _execute_tool_calls(self, response_msg) -> None:
        self.messages.append({
            "role": "assistant",
            "content": response_msg.content,
            "tool_calls": [
                {
                    "id":       tc.id,
                    "type":     tc.type,
                    "function": {
                        "name":      tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in response_msg.tool_calls
            ],
        })

        for tc in response_msg.tool_calls:
            tool_name = tc.function.name
            tool_args = tc.function.arguments

            logger.warning("Executing tool '%s' with args: %s", tool_name, tool_args)
            result = execute_tool(tool_name, tool_args)
            logger.warning("Tool '%s' returned: %s", tool_name, result)

            self.messages.append({
                "role":         "tool",
                "tool_call_id": tc.id,
                "content":      result,
            })

    def _finish(self, response_msg) -> str:
        text = (response_msg.content or "").strip()
        self.messages.append({"role": "assistant", "content": text})
        self._trim_history()
        return text

    def _trim_history(self) -> None:
        system = self.messages[:1]
        turns  = self.messages[1:]
        if len(turns) > MAX_HISTORY_TURNS * 2:
            turns = turns[-(MAX_HISTORY_TURNS * 2):]
        self.messages = system + turns
