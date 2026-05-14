# Replace your current main.py with this version.
# This adds:
# - --session <name> command line argument
# - Automatic loading of saved sessions
# - Automatic saving after each successful turn

from __future__ import annotations

import argparse
import logging
import sys

from llm import load_config, create_client
from agent import Agent
from tools import get_tool_schemas
from session import init_db, load_session, save_session

logging.basicConfig(
    level=logging.WARNING,
    format="%(levelname)s: %(message)s",
)


def parse_args():
    parser = argparse.ArgumentParser(
        description="LLM Agent Runtime"
    )

    parser.add_argument(
        "--session",
        type=str,
        help="Session name used to save and resume conversations",
    )

    return parser.parse_args()


def main() -> None:
    # Parse command line arguments
    args = parse_args()

    # Initialize SQLite database
    init_db()

    # Load configuration
    try:
        config = load_config()
    except ValueError as e:
        print(f"Configuration error: {e}")
        sys.exit(1)

    # Create API client
    client = create_client(
        config["api_key"],
        config["base_url"],
    )

    # Load saved session if requested
    messages = None
    if args.session:
        messages = load_session(args.session)

        if messages:
            print(f"Loaded session: {args.session}\n")
        else:
            print(f"Starting new session: {args.session}\n")

    # Create agent
    agent = Agent(
        client=client,
        model=config["model"],
        max_tokens=config["max_tokens"],
        tools=get_tool_schemas(),
        messages=messages,
    )

    print("LLM Agent Runtime")
    print("Commands:")
    print("  exit / quit  - Stop the program")
    print("  reset        - Clear conversation history\n")

    # Main chat loop
    while True:
        try:
            user_input = input("You: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nAssistant: Goodbye!")
            break

        if not user_input:
            continue

        command = user_input.lower()

        if command in {"exit", "quit"}:
            print("Assistant: Goodbye!")
            break

        if command == "reset":
            agent.reset()

            # Save cleared history
            if args.session:
                save_session(
                    args.session,
                    agent.messages,
                )

            print("(Conversation history cleared)\n")
            continue

        try:
            # Get assistant response
            assistant_text = agent.chat(user_input)

            # Save session after successful turn
            if args.session:
                save_session(
                    args.session,
                    agent.messages,
                )

            print(f"Assistant: {assistant_text}\n")

        except Exception as e:
            logging.exception("Unexpected error")
            print(f"Error: {e}\n")


if __name__ == "__main__":
    main()
