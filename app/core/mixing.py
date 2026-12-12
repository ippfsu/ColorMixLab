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


def best_proportion(base, added, target):
    """Minimum CIEDE2000 over all 1001 proportions available in the UI."""
    from app.core.colour_backend import colour
    import numpy as np

    first = np.asarray(_lab(base, "base"))
    second = np.asarray(_lab(added, "added"))
    goal = np.asarray(_lab(target, "target"))
    steps = np.arange(1001)[:, None] / 1000
    samples = first + steps * (second - first)
    distances = colour.delta_E(samples, goal, method="CIE 2000")
    index = int(np.argmin(distances))
    return index / 1000, float(distances[index])


def fit_proportions(colors, target):
    """Return integer tenths of a percent, predicted Lab and CIEDE2000."""
    from itertools import combinations
    from app.core.colour_backend import colour
    import numpy as np

    labs = np.asarray([_lab(c, "component") for c in colors])
    n = len(labs)
    if not 1 <= n <= 10:
        raise ValueError("Нужно от 1 до 10 цветов")
    goal = np.asarray(_lab(target, "target"))

    def score(weights):
        return colour.delta_E(weights @ labs / 1000, goal, method="CIE 2000")

    if n == 2:
        fraction, _ = best_proportion(*labs, goal)
        second = round(1000 * fraction)
        weights = np.array([1000 - second, second])
    else:
        # In three dimensions any point in the convex hull needs at most
        # four vertices. Seed the search with projections onto these subsets.
        basis = np.eye(n, dtype=int)
        seeds = list(1000 * basis)
        for size in range(2, min(n, 4) + 1):
            for indices in combinations(range(n), size):
                points = labs[list(indices)]
                matrix = (points[1:] - points[0]).T
                x = np.linalg.lstsq(matrix, goal - points[0], rcond=None)[0]
                shares = np.r_[1 - x.sum(), x]
                if shares.min() < -1e-10:
                    continue
                raw = np.maximum(shares, 0) * 1000
                units = np.floor(raw).astype(int)
                units[np.argsort(units - raw)[:1000 - units.sum()]] += 1
                seeds.append(units @ basis[list(indices)])
        weights = seeds[int(np.argmin(score(np.asarray(seeds))))]

        # Refine in perceptual distance, transferring units without changing total.
        transfers = (basis[:, None] - basis[None, :]).reshape(-1, n)
        for step in (100, 25, 5, 1):
            for _ in range(40):
                options = weights + step * transfers
                options = options[(options >= 0).all(axis=1)]
                best = int(np.argmin(score(options)))
                if best == 0:  # First transfer leaves weights unchanged.
                    break
                weights = options[best]

    return weights.tolist(), tuple(weights @ labs / 1000), float(score(weights))
