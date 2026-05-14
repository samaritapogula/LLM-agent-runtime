import logging
import sys



logging.basicConfig(
    level=logging.ERROR,
    format="%(levelname)s: %(message)s"
)

from llm import load_config, create_client
from agent import Agent
from tools import get_tool_schemas

# Change to WARNING so the tool-execution logs in agent.py are visible.
# Switch back to logging.WARNING once tool calling is confirmed working.
logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")


def main() -> None:
    try:
        config = load_config()
    except ValueError as e:
        print(f"Configuration error: {e}")
        sys.exit(1)

    client = create_client(config["api_key"], config["base_url"])
    agent  = Agent(
        client=client,
        model=config["model"],
        max_tokens=config["max_tokens"],
        tools=get_tool_schemas(),
    )

    print("LLM Agent Runtime  |  'exit'/'quit' to stop, 'reset' to clear history.\n")

    while True:
        try:
            user_input = input("You: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nAssistant: Goodbye!")
            break

        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit"}:
            print("Assistant: Goodbye!")
            break
        if user_input.lower() == "reset":
            agent.reset()
            print("(History cleared)\n")
            continue

        try:
            print(f"Assistant: {agent.chat(user_input)}\n")
        except Exception as e:
            logging.exception("Unexpected error")
            print(f"Error: {e}\n")


if __name__ == "__main__":
    main()
