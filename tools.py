from __future__ import annotations

import json
from datetime import datetime

# Registry format:
# {
#   "tool_name": {
#       "function": python_callable,
#       "schema": openai_tool_schema
#   }
# }
REGISTRY: dict[str, dict] = {}


def tool(schema: dict):
    """Decorator that registers a Python function as an LLM tool."""

    def decorator(fn):
        name = schema["function"]["name"]
        REGISTRY[name] = {
            "function": fn,
            "schema": schema,
        }
        return fn

    return decorator


@tool(
    {
        "type": "function",
        "function": {
            "name": "get_current_time",
            "description": "Return the current local date and time.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    }
)
def get_current_time() -> str:
    """Return the current local date and time."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")



def get_schemas() -> list[dict]:
    """Return all registered tool schemas."""
    return [entry["schema"] for entry in REGISTRY.values()]



def execute(name: str, arguments: dict | str | None):
    """Execute a registered tool by name."""
    if name not in REGISTRY:
        raise ValueError(f"Unknown tool: {name}")

    fn = REGISTRY[name]["function"]

    if arguments is None:
        arguments = {}
    elif isinstance(arguments, str):
        arguments = json.loads(arguments) if arguments.strip() else {}

    return fn(**arguments)
