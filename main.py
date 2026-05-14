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

messages = [
    {
        "role": "system",
        "content": (
            "You are a helpful assistant. "
            "Always use the conversation history to answer follow-up questions."
        )
    }
]

#conversation = ""

print("LLM Agent Runtime")
print("Type 'exit' or 'quit' to stop.\n")


while True:
    user_input = input("You: ").strip()

    if not user_input:
        continue

    if user_input.lower() in {"exit", "quit"}:
        print("Assistant: Goodbye!")
        break
        
    messages.append({
        "role": "user",
        "content": user_input
    })
    
#    conversation += f"User: {user_input}\nAssistant: "
    
    try:
        response = client.chat.completions.create(
            model="openai/gpt-4.1-mini",
            messages=messages,
            max_tokens=300
        )

        assistant_text = response.choices[0].message.content.strip()
        
        print(f"Assistant: {assistant_text}\n")

#        conversation += assistant_text + "\n"
        
        messages.append({
            "role": "assistant",
            "content": assistant_text
        })
        
    except Exception as e:
        print(f"Error: {e}\n")
