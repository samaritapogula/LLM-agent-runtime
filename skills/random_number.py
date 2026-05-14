# File: skills/random_number.py

import random


def get_random_number(minimum: int, maximum: int) -> str:
    """
    Return a random integer between minimum and maximum.
    """
    if minimum > maximum:
        return "Error: minimum cannot be greater than maximum."

    return str(random.randint(minimum, maximum))
