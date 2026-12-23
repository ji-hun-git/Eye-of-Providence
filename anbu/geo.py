"""Distance, and how hard an earthquake probably shook a place."""
from __future__ import annotations

from math import asin, cos, log10, radians, sin, sqrt


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = radians(lat1), radians(lat2)
    a = sin((p2 - p1) / 2) ** 2 + cos(p1) * cos(p2) * sin(radians(lon2 - lon1) / 2) ** 2
    return 12742.0 * asin(min(1.0, sqrt(a)))


def shaking(magnitude: float, distance: float, depth: float = 10.0) -> float:
    """Estimated shaking (Modified Mercalli, 1 to 10) at `distance` km from the epicentre.

    Atkinson & Wald (2007), "Did You Feel It?" intensity data, California
    coefficients. The paper uses distance to the fault; an alert feed only has
    the hypocentre, so a great earthquake with a long rupture is underestimated
    far along its fault. tools/validate_quakes.py measures the error.
    """
    r = sqrt(distance**2 + max(depth, 0.0) ** 2 + 14.0**2)
    b = log10(r / 30.0) if r > 30.0 else 0.0
    m = magnitude
    mmi = (12.27 + 2.270 * (m - 6) + 0.1304 * (m - 6) ** 2 - 1.30 * log10(r)
           - 0.0007070 * r + 1.95 * b - 0.577 * m * log10(r))
    return max(1.0, min(10.0, mmi))
