import json
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------

def calculate(expression: str) -> str:
    """
    Safely evaluate a mathematical expression.
    """
    allowed_names = {
        "__builtins__": {}
    }

    try:
        result = eval(expression, allowed_names, {})
        return str(result)
    except Exception as e:
        return f"Error: {e}"
        
        
def get_current_time() -> str:
    """Return the current local date and time."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------
# Maps function name → (callable, OpenAI schema).
# Adding a new tool = add one entry here.  Nothing else changes.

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
                            "description": "A mathematical expression such as '2    + 2' or '123 * 456'."
                        }
                    },
                    "required": ["expression"],
                },
            },
        },
    ),
}

# ---------------------------------------------------------------------------
# Public API used by agent.py
# ---------------------------------------------------------------------------

def get_tool_schemas() -> list[dict]:
    """Return all OpenAI-format tool schemas."""
    return [schema for _, schema in REGISTRY.values()]


def execute_tool(name: str, arguments_json: str) -> str:
    """
    Execute a registered tool and return its output as a string.

    Arguments arrive from the model as a raw JSON string; we parse them here
    so callers never have to think about it.  Unknown tools and bad JSON are
    both caught and returned as error strings — the model will see the error
    and can adjust its next response rather than crashing the runtime.
    """
    if name not in REGISTRY:
        logger.warning("Unknown tool requested: %s", name)
        return f"Error: unknown tool '{name}'."

    # Parse arguments — model occasionally emits malformed JSON.
    try:
        args: dict = json.loads(arguments_json) if arguments_json.strip() else {}
    except json.JSONDecodeError as exc:
        logger.warning("Malformed tool arguments for '%s': %s", name, exc)
        return f"Error: could not parse arguments — {exc}"

    fn, _ = REGISTRY[name]

    try:
        result = fn(**args)
    except TypeError as exc:
        # Wrong arguments passed by the model.
        logger.warning("Tool '%s' called with wrong args: %s", name, exc)
        return f"Error: {exc}"
    except Exception as exc:  # noqa: BLE001
        logger.exception("Tool '%s' raised an unexpected error", name)
        return f"Error: {exc}"

    # Guarantee a non-empty string — an empty tool result confuses models.
    return str(result).strip() or "(no output)"
