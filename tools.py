# Update tools.py to automatically load dynamic skills.

from __future__ import annotations

import json
import logging
from datetime import datetime

from skill_loader import load_skills

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Built-in tool implementations
# ---------------------------------------------------------------------------

def get_current_time() -> str:
    """Return the current local date and time."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def calculate(expression: str) -> str:
    """
    Safely evaluate a mathematical expression.
    """
    allowed_globals = {
        "__builtins__": {}
    }

    try:
        result = eval(expression, allowed_globals, {})
        return str(result)
    except Exception as e:
        return f"Error: {e}"


def read_file(path: str) -> str:
    """
    Extract text from PDF, CSV, and Excel files.
    """
    from parsers import parse_file

    try:
        return parse_file(path)
    except Exception as e:
        return f"Error: {e}"


# ---------------------------------------------------------------------------
# Built-in registry
# ---------------------------------------------------------------------------

REGISTRY: dict[str, tuple] = {
    "get_current_time": (
        get_current_time,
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
        },
    ),

    "calculate": (
        calculate,
        {
            "type": "function",
            "function": {
                "name": "calculate",
                "description": "Evaluate a mathematical expression.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "expression": {
                            "type": "string",
                            "description": "A mathematical expression such as '2 + 2' or '123 * 456'.",
                        }
                    },
                    "required": ["expression"],
                },
            },
        },
    ),

    "read_file": (
        read_file,
        {
            "type": "function",
            "function": {
                "name": "read_file",
                "description": (
                    "Read and extract text from a local file. "
                    "Supports PDF (.pdf), CSV (.csv), and Excel (.xlsx, .xls)."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "The local file path to read.",
                        }
                    },
                    "required": ["path"],
                },
            },
        },
    ),
}


# ---------------------------------------------------------------------------
# Load dynamic skills from skills/*.json + skills/*.py
# ---------------------------------------------------------------------------

for fn, schema in load_skills():
    tool_name = schema["function"]["name"]
    REGISTRY[tool_name] = (fn, schema)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_tool_schemas() -> list[dict]:
    """
    Return all OpenAI-compatible tool schemas.
    """
    return [schema for _, schema in REGISTRY.values()]


def execute_tool(name: str, arguments_json: str) -> str:
    """
    Execute a registered tool and return its result as a string.
    """
    if name not in REGISTRY:
        logger.warning("Unknown tool requested: %s", name)
        return f"Error: unknown tool '{name}'."

    # Parse arguments from JSON string
    try:
        args = (
            json.loads(arguments_json)
            if arguments_json.strip()
            else {}
        )
    except json.JSONDecodeError as e:
        logger.warning(
            "Malformed tool arguments for '%s': %s",
            name,
            e,
        )
        return f"Error: could not parse arguments — {e}"

    # Retrieve Python function
    fn, _ = REGISTRY[name]

    # Execute tool
    try:
        result = fn(**args)
    except TypeError as e:
        logger.warning(
            "Tool '%s' called with wrong arguments: %s",
            name,
            e,
        )
        return f"Error: {e}"
    except Exception as e:
        logger.exception(
            "Tool '%s' raised an unexpected error",
            name,
        )
        return f"Error: {e}"

    # Ensure non-empty string output
    return str(result).strip() or "(no output)"
