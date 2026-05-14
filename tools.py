import json
import logging
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------

def get_current_time() -> str:
    """Return the current local date and time."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def read_file(path: str) -> str:
    """
    Extract readable text from a PDF, CSV, or Excel file.
    Returns the text content or a descriptive error string.
    """
    # Import here so parsers.py is only loaded when the tool is actually called.
    from parsers import parse_file

    try:
        return parse_file(path)
    except FileNotFoundError as exc:
        return f"Error: {exc}"
    except ValueError as exc:
        return f"Error: {exc}"
    except ImportError as exc:
        return f"Error: missing dependency — {exc}"
    except Exception as exc:
        logger.exception("read_file failed for path '%s'", path)
        return f"Error: could not read file — {exc}"


# ---------------------------------------------------------------------------
# Registry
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
    "read_file": (
        read_file,
        {
            "type": "function",
            "function": {
                "name": "read_file",
                "description": (
                    "Read and extract text from a local file. "
                    "Supports PDF (.pdf), CSV (.csv), and Excel (.xlsx, .xls) files. "
                    "Use this whenever the user provides a file path or asks about "
                    "the contents of a document."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "The local file path to read, e.g. 'data/report.pdf'",
                        }
                    },
                    "required": ["path"],
                },
            },
        },
    ),
}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_tool_schemas() -> list[dict]:
    return [schema for _, schema in REGISTRY.values()]


def execute_tool(name: str, arguments_json: str) -> str:
    if name not in REGISTRY:
        logger.warning("Unknown tool requested: %s", name)
        return f"Error: unknown tool '{name}'."

    try:
        args: dict = json.loads(arguments_json) if arguments_json.strip() else {}
    except json.JSONDecodeError as exc:
        logger.warning("Malformed tool arguments for '%s': %s", name, exc)
        return f"Error: could not parse arguments — {exc}"

    fn, _ = REGISTRY[name]

    try:
        result = fn(**args)
    except TypeError as exc:
        logger.warning("Tool '%s' called with wrong args: %s", name, exc)
        return f"Error: {exc}"
    except Exception as exc:
        logger.exception("Tool '%s' raised an unexpected error", name)
        return f"Error: {exc}"

    return str(result).strip() or "(no output)"
