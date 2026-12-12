"""Approximate linear interpolation in CIE Lab."""
from __future__ import annotations
from typing import Iterable
import math


def _lab(values: Iterable[float], label: str) -> tuple[float, float, float]:
    try:
        result = tuple(float(x) for x in values)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must contain three numeric values") from exc
    if len(result) != 3 or not all(math.isfinite(x) for x in result):
        raise ValueError(f"{label} must contain exactly three finite numeric values")
    if not 0 <= result[0] <= 100:
        raise ValueError(f"{label} L* must be between 0 and 100")
    return result


def mix_lab(base: Iterable[float], added: Iterable[float], proportion: float) -> tuple[float, float, float]:
    """Return (1-p)*base + p*added. Proportion p must be between 0 and 1."""
    first = _lab(base, "base")
    second = _lab(added, "added")
    try:
        p = float(proportion)
    except (TypeError, ValueError) as exc:
        raise ValueError("proportion must be numeric") from exc
    if not math.isfinite(p) or not 0 <= p <= 1:
        raise ValueError("proportion must be between 0 and 1")
    return tuple((1.0 - p) * x + p * y for x, y in zip(first, second))
