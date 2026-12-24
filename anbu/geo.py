"""Distance, shapes, and how hard an earthquake probably shook a place."""
from __future__ import annotations

from math import asin, cos, hypot, log10, radians, sin, sqrt


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = radians(lat1), radians(lat2)
    a = sin((p2 - p1) / 2) ** 2 + cos(p1) * cos(p2) * sin(radians(lon2 - lon1) / 2) ** 2
    return 12742.0 * asin(min(1.0, sqrt(a)))


def edge_km(lat: float, lon: float, rings) -> float:
    """How far a point is outside a shape, 0 inside it. Rings hold (lon, lat) pairs.

    Counting crossings over every ring handles holes and separate parts alike.
    """
    kx, ky = 111.32 * cos(radians(lat)), 110.57
    inside, near = False, float("inf")
    for ring in rings:
        pts = [((x - lon) * kx, (y - lat) * ky) for x, y in ring]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            if (y1 > 0) != (y2 > 0) and x1 - y1 * (x2 - x1) / (y2 - y1) > 0:
                inside = not inside
            dx, dy = x2 - x1, y2 - y1
            t = max(0.0, min(1.0, -(x1 * dx + y1 * dy) / (dx * dx + dy * dy))) if dx or dy else 0.0
            near = min(near, hypot(x1 + t * dx, y1 + t * dy))
    return 0.0 if inside else near


def nest(rings) -> list:
    """Loose rings as GeoJSON MultiPolygon coordinates: outlines, each with its own holes."""
    def area(r):
        return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(r, r[1:] + r[:1]))) / 2

    def inside(p, r):
        x, y, hit = *p, False
        for (x1, y1), (x2, y2) in zip(r, r[1:] + r[:1]):
            if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                hit = not hit
        return hit

    parts: list[list] = []
    for ring in sorted((list(map(tuple, r)) for r in rings), key=area, reverse=True):
        outer = next((p for p in reversed(parts) if inside(ring[0], p[0]) and not any(inside(ring[0], h) for h in p[1:])), None)
        parts.append([ring]) if outer is None else outer.append(ring)
    return [[r if r[0] == r[-1] else [*r, r[0]] for r in p] for p in parts]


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
