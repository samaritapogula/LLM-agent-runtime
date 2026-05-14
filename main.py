from dotenv import load_dotenv
from openai import OpenAI
import os

load_dotenv()

api_key = os.getenv("OPENROUTER_API_KEY")
base_url = os.getenv("OPENROUTER_BASE_URL")

if not api_key:
    raise ValueError("OPENROUTER_API_KEY is not set in .env")

client = OpenAI(
    api_key=api_key,
    base_url=base_url,
    default_headers={
        "HTTP-Referer": "https://github.com/samaritapogula/LLM-agent-runtime",
        "X-Title": "LLM Agent Runtime"
    }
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
        response = client.responses.create(
            model="openrouter/auto",
            input=user_input
        )

        print(f"Assistant: {response.output_text}\n")

    except Exception as e:
        print(f"Error: {e}\n")
