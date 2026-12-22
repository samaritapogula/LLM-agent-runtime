from __future__ import annotations

import importlib
import json
from pathlib import Path


def load_skills(skills_dir: str = "skills") -> list[tuple]:
    """
    Load all JSON-defined skills.

    Returns:
        List of (function, schema) tuples.
    """
    loaded = []

    # Relative to this file, so the app works from any working directory.
    path = Path(__file__).resolve().parent / skills_dir

    if not path.exists():
        return loaded

    for manifest in path.glob("*.json"):
        schema = json.loads(manifest.read_text())

        module_name = f"{skills_dir}.{manifest.stem}"
        module = importlib.import_module(module_name)

        function_name = schema["function"]["name"]
        fn = getattr(module, function_name)

        loaded.append((fn, schema))

    return loaded
