from __future__ import annotations

import logging
import sys

from llm import load_config, create_client
from agent import Agent

# Configure logging for warnings and errors
logging.basicConfig(
    level=logging.WARNING,
    format="%(levelname)s: %(message)s",
)


def main() -> None:
    """
    Program entry point.
    """
    # Load configuration
    try:
        config = load_config()

    except ValueError as e:
        print(f"Configuration error: {e}")
        sys.exit(1)

    # Create API client
    client = create_client(
        api_key=config["api_key"],
        base_url=config["base_url"],
    )

    # Create agent
    agent = Agent(
        client=client,
        model=config["model"],
        max_tokens=config["max_tokens"],
    )

    print("LLM Agent Runtime")
    print("Commands:")
    print("  exit / quit  - Stop the program")
    print("  reset        - Clear conversation history\n")

    # Interactive chat loop
    while True:
        # Handle Ctrl+C and Ctrl+D gracefully
        try:
            user_input = input("You: ").strip()

        except (KeyboardInterrupt, EOFError):
            print("\nAssistant: Goodbye!")
            break

        # Ignore empty input
        if not user_input:
            continue

        command = user_input.lower()

        # Exit commands
        if command in {"exit", "quit"}:
            print("Assistant: Goodbye!")
            break

        # Reset command
        if command == "reset":
            agent.reset()
            print("(Conversation history cleared)\n")
            continue

        # Normal conversation turn
        try:
            assistant_text = agent.chat(user_input)
            print(f"Assistant: {assistant_text}\n")

        except NotImplementedError as e:
            print(f"Not implemented: {e}\n")

        except Exception as e:
            logging.exception("Unexpected error")
            print(f"Error: {e}\n")


if __name__ == "__main__":
    main()
