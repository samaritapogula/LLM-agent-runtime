from __future__ import annotations

import argparse
import logging
import sys

from llm import load_config, create_client
from agent import Agent
from tools import get_tool_schemas
from session import init_db, load_session, save_session, list_sessions

logging.basicConfig(level=logging.ERROR, format="%(levelname)s: %(message)s")


def parse_args():
    parser = argparse.ArgumentParser(description="LLM Agent Runtime")
    parser.add_argument("--session", type=str, help="Session name to save/resume conversations")
    parser.add_argument("--list-sessions", action="store_true", help="List all saved sessions")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    init_db()

    if args.list_sessions:
        sessions = list_sessions()
        if not sessions:
            print("No saved sessions.")
        else:
            print(f"{'Session':<30} {'Last used'}")
            print("-" * 50)
            for s in sessions:
                print(f"{s['session_id']:<30} {s['updated_at']}")
        sys.exit(0)

    try:
        config = load_config()
    except ValueError as e:
        print(f"Configuration error: {e}")
        sys.exit(1)

    client = create_client(config["api_key"], config["base_url"])

    messages = None
    if args.session:
        messages = load_session(args.session)
        print(f"{'Resumed' if messages else 'Starting new'} session: {args.session}\n")

    agent = Agent(
        client=client,
        model=config["model"],
        max_tokens=config["max_tokens"],
        tools=get_tool_schemas(),
        messages=messages,
    )

    # Show which tools are registered
    tool_names = [t["function"]["name"] for t in get_tool_schemas()]
    print(f"Tools loaded: {tool_names}")
    print("LLM Agent Runtime  |  exit/quit to stop, reset to clear history\n")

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
            if args.session:
                save_session(args.session, agent.messages)
            print("(Conversation history cleared)\n")
            continue

        try:
            assistant_text = agent.chat(user_input)
            if args.session:
                save_session(args.session, agent.messages)
            print(f"Assistant: {assistant_text}\n")   # single print — no duplicate

        except Exception as e:
            error_text = str(e)
            logging.exception("Unexpected error")
            print(f"Error: {error_text}\n")
            if "Error code: 402" in error_text:
                print("OpenRouter credit/token limit exceeded. Reduce OPENROUTER_MAX_TOKENS or add credits.")
                break


if __name__ == "__main__":
    main()
