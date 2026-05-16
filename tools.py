from __future__ import annotations

import json
import logging
from datetime import datetime

from document_search import search_file
from skill_loader import load_skills  

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Built-in tool implementations
# ---------------------------------------------------------------------------

def get_current_time() -> str:
    """Return the current local date and time."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def calculate(expression: str) -> str:
    """Safely evaluate a mathematical expression."""
    try:
        from simpleeval import simple_eval, InvalidExpression
        try:
            return str(simple_eval(expression))
        except InvalidExpression as e:
            return f"Error: invalid expression — {e}"
        except Exception as e:
            return f"Error: {e}"
    except ImportError:
        pass

    import re
    if not re.fullmatch(r"[\d\s\+\-\*\/\.\(\)\%\*]+", expression):
        return "Error: expression contains disallowed characters."
    try:
        return str(eval(expression, {"__builtins__": {}}, {}))
    except Exception as e:
        return f"Error: {e}"


def read_file(path: str) -> str:
    """
    Extract text from a small file (CSV, Excel, or short PDF).
    For large PDFs or targeted questions, use search_document instead.
    """
    from parsers import parse_file
    try:
        return parse_file(path)
    except Exception as e:
        return f"Error: {e}"


def search_document(path: str, query: str, max_chunks: int = 3) -> str:
    """
    Search a document for content relevant to a question.
    Always use this for PDFs and any question about document contents.
    """
    try:
        return search_file(path, query, max_chunks)
    except Exception as e:
        return f"Error: {e}"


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

    "calculate": (
        calculate,
        {
            "type": "function",
            "function": {
                "name": "calculate",
                "description": (
                    "Evaluate a mathematical expression. "
                    "Use for arithmetic, percentages, and numeric calculations."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "expression": {
                            "type": "string",
                            "description": "A math expression e.g. '2 + 2' or '416161 / 1000'.",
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
                    "Read the full text of a small file (CSV or Excel). "
                    "Do NOT use this for PDFs or large documents — "
                    "use search_document instead, which is faster and more accurate."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "Path to a CSV or Excel file.",
                        }
                    },
                    "required": ["path"],
                },
            },
        },
    ),

    "search_document": (
        search_document,
        {
            "type": "function",
            "function": {
                "name": "search_document",
                "description": (
                    "Search a document (PDF, CSV, or Excel) and return the sections "
                    "most relevant to your question. "
                    "Always use this tool when the user asks about the contents of a PDF "
                    "or asks a specific question about a document. "
                    "Provide a descriptive query such as 'total net sales 2025' or "
                    "'operating income by segment'."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "Path to the document file.",
                        },
                        "query": {
                            "type": "string",
                            "description": (
                                "A descriptive phrase for what to look for, "
                                "e.g. 'total net sales fiscal 2025' or "
                                "'revenue by product category'."
                            ),
                        },
                        "max_chunks": {
                            "type": "integer",
                            "description": "Number of relevant sections to return (default 3).",
                        },
                    },
                    "required": ["path", "query"],
                },
            },
        },
    ),
}

# ---------------------------------------------------------------------------
# Load dynamic skills
# ---------------------------------------------------------------------------

for _fn, _schema in load_skills():
    _name = _schema["function"]["name"]
    REGISTRY[_name] = (_fn, _schema)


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
        args = json.loads(arguments_json) if arguments_json.strip() else {}
    except json.JSONDecodeError as e:
        logger.warning("Malformed tool arguments for '%s': %s", name, e)
        return f"Error: could not parse arguments — {e}"

    fn, _ = REGISTRY[name]

    try:
        result = fn(**args)
    except TypeError as e:
        logger.warning("Tool '%s' called with wrong arguments: %s", name, e)
        return f"Error: {e}"
    except Exception as e:
        logger.exception("Tool '%s' raised an unexpected error", name)
        return f"Error: {e}"

    # Cap tool output to avoid bloating context
    result = str(result).strip() or "(no output)"
    if len(result) > 4000:
        result = result[:4000] + "\n\n[Output truncated to 4,000 chars.]"
    return result
