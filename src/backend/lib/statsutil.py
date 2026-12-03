"""Numeric helpers shared by the service layer and the benchmark runner."""

from __future__ import annotations

import math
from typing import Sequence


def percentile(values: Sequence[float], pct: float) -> float:
    """Linear-interpolated percentile of `values` (0-100). Empty input -> 0.0."""
    if not values:
        return 0.0
    xs = sorted(values)
    if len(xs) == 1:
        return float(xs[0])
    rank = (len(xs) - 1) * (pct / 100.0)
    lower = math.floor(rank)
    upper = math.ceil(rank)
    if lower == upper:
        return float(xs[int(rank)])
    return xs[lower] + (xs[upper] - xs[lower]) * (rank - lower)
