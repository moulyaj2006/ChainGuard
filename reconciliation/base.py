"""
Base Utilities and Normalization for ChainGuard Reconciliation Engines
"""

from typing import Any


def normalize_value(val: Any) -> Any:
    """
    Normalizes database values for reliable equality comparison across
    different database drivers (MySQL decimals vs Python floats, None vs empty,
    datetime strings, whitespace trimming).
    """
    if val is None:
        return None

    # Handle float / int / Decimal
    if isinstance(val, (int, float)):
        return round(float(val), 4)

    # If string representation of float or numeric
    try:
        f = float(val)
        return round(f, 4)
    except (ValueError, TypeError):
        pass

    s = str(val).strip()
    return s


def values_are_equal(val1: Any, val2: Any, tolerance: float = 0.0001) -> bool:
    """Compares two values with numeric tolerance for float/decimal representations."""
    if val1 is None and val2 is None:
        return True
    if val1 is None or val2 is None:
        return False

    n1 = normalize_value(val1)
    n2 = normalize_value(val2)

    if isinstance(n1, (int, float)) and isinstance(n2, (int, float)):
        return abs(n1 - n2) <= tolerance

    return str(n1) == str(n2)
