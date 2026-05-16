import logging
import os
import time

from dotenv import load_dotenv
from openai import OpenAI, RateLimitError, APIStatusError

logger = logging.getLogger(__name__)


def load_config() -> dict:
    load_dotenv()

    api_key   = os.getenv("OPENROUTER_API_KEY", "").strip()
    base_url  = os.getenv("OPENROUTER_BASE_URL", "").strip()
    model     = os.getenv("OPENROUTER_MODEL", "").strip()
    max_tokens = int(os.getenv("OPENROUTER_MAX_TOKENS", "1024"))
    print("OPENROUTER_MAX_TOKENS =", max_tokens)
    
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY is not set in .env")
    if not base_url:
        raise ValueError("OPENROUTER_BASE_URL is not set in .env")

    return {"api_key": api_key, "base_url": base_url, "model": model, "max_tokens": max_tokens}


def create_client(api_key: str, base_url: str) -> OpenAI:
    return OpenAI(
        api_key=api_key,
        base_url=base_url,
        default_headers={
            "HTTP-Referer": "https://github.com/samaritapogula/LLM-agent-runtime",
            "X-Title": "LLM Agent Runtime",
        },
    )


def get_response(
    client: OpenAI,
    model: str,
    messages: list[dict],
    max_tokens: int = 1024,
    tools: list[dict] | None = None,
    retries: int = 3,
):
    """
    Call the model and return the full response message object.
    Callers check .tool_calls for tool use or .content for text.
    """
    kwargs: dict = {"model": model, "messages": messages, "max_tokens": max_tokens}
    if tools:
        kwargs["tools"] = tools

    for attempt in range(retries):
        try:
            
            response = client.chat.completions.create(**kwargs)
            return response.choices[0].message
        except RateLimitError:
            wait = 2 ** attempt
            logger.warning("Rate limited. Retrying in %ds…", wait)
            time.sleep(wait)
        except APIStatusError as e:
            logger.error("API error %s: %s", e.status_code, e.message)
            raise

    raise RuntimeError(f"Model call failed after {retries} retries.")

def stream_response(
    client: OpenAI,
    model: str,
    messages: list[dict],
    max_tokens: int = 1024,
    tools: list[dict] | None = None,
):
    """
    Stream a text response token by token.

    Yields:
        str: chunks of text as they arrive.
    """
    kwargs = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "stream": True,
    }

    if tools:
        kwargs["tools"] = tools

    stream = client.chat.completions.create(**kwargs)

    for chunk in stream:
        delta = chunk.choices[0].delta

        if delta.content:
            yield delta.content
