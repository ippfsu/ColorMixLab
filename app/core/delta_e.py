"""CIEDE2000 colour difference."""
from __future__ import annotations
from typing import Iterable
import math
from app.core.colour_backend import colour


def delta_e_2000(lab1: Iterable[float], lab2: Iterable[float]) -> float:
    """Calculate CIEDE2000 ΔE00 for two Lab triples under matching conditions."""
    try:
        first = tuple(float(x) for x in lab1)
        second = tuple(float(x) for x in lab2)
    except (TypeError, ValueError) as exc:
        raise ValueError("Both Lab values must contain numeric triples") from exc
    if len(first) != 3 or len(second) != 3:
        raise ValueError("Both Lab values must contain exactly three values")
    if not all(math.isfinite(x) for x in first + second):
        raise ValueError("Lab values must be finite")
    return float(colour.delta_E(first, second, method="CIE 2000"))
