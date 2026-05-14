from dotenv import load_dotenv
from openai import OpenAI
import os


def load_config():
    """Load configuration from .env and validate required values."""
    load_dotenv()

    api_key = os.getenv("OPENROUTER_API_KEY")
    base_url = os.getenv("OPENROUTER_BASE_URL")
    model = os.getenv("OPENROUTER_MODEL", "openai/gpt-4.1-mini")
    max_tokens = int(os.getenv("OPENROUTER_MAX_TOKENS", "300"))

    if not api_key:
        raise ValueError("OPENROUTER_API_KEY is not set in .env")

    if not base_url:
        raise ValueError("OPENROUTER_BASE_URL is not set in .env")

    return {
        "api_key": api_key,
        "base_url": base_url,
        "model": model,
        "max_tokens": max_tokens,
    }



def create_client(api_key, base_url):
    """Create and return the OpenRouter client."""
    return OpenAI(
        api_key=api_key,
        base_url=base_url,
        default_headers={
            "HTTP-Referer": "https://github.com/samaritapogula/LLM-agent-runtime",
            "X-Title": "LLM Agent Runtime",
        },
    )



def get_response(client, model, messages, max_tokens=300):
    """Send the conversation to the model and return the assistant text."""
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        max_tokens=max_tokens,
    )

    return response.choices[0].message.content.strip()
