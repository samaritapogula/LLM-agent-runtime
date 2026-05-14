from __future__ import annotations

import logging
import sys

from llm import load_config, create_client
from agent import Agent

logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")


def main() -> None:
    try:
        config = load_config()
    except ValueError as e:
        print(f"Configuration error: {e}")
        sys.exit(1)

    client = create_client(config["api_key"], config["base_url"])
    agent = Agent(client=client, model=config["model"], max_tokens=config["max_tokens"])

    print("LLM Agent Runtime  |  'exit' or 'quit' to stop, 'reset' to clear history.\n")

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
        except NotImplementedError as e:
            print(f"Not implemented: {e}\n")
        except Exception as e:
            logging.exception("Unexpected error")
            print(f"Error: {e}\n")


if __name__ == "__main__":
    main()
