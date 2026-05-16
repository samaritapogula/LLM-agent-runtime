# File: skills/random_number.py

from __future__ import annotations
import random


def get_random_number(minimum: int, maximum: int) -> str:
    """Return a random integer between minimum and maximum (inclusive)."""
    if minimum > maximum:
        return f"Error: minimum ({minimum}) must be less than or equal to maximum ({maximum})."
    return str(random.randint(minimum, maximum))
