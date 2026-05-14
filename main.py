from llm import load_config, create_client
from agent import Agent



def main():
    # Load configuration.
    config = load_config()

    # Create API client.
    client = create_client(
        config["api_key"],
        config["base_url"],
    )

    # Create agent.
    agent = Agent(
        client=client,
        model=config["model"],
        max_tokens=config["max_tokens"],
    )

    print("LLM Agent Runtime")
    print("Type 'exit' or 'quit' to stop.\n")

    while True:
        user_input = input("You: ").strip()

        if not user_input:
            continue

        if user_input.lower() in {"exit", "quit"}:
            print("Assistant: Goodbye!")
            break

        try:
            assistant_text = agent.chat(user_input)
            print(f"Assistant: {assistant_text}\n")

        except Exception as e:
            print(f"Error: {e}\n")


if __name__ == "__main__":
    main()
