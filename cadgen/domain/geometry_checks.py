"""Pure 2D queries used by the design-rule checks (points sampled from contours)."""

from __future__ import annotations

import math

from .geometry import Point

Polygon = list[Point]


def point_in_polygon(p: Point, polygon: Polygon) -> bool:
    """Even-odd ray casting."""
    inside = False
    n = len(polygon)
    for i in range(n):
        a, b = polygon[i], polygon[(i + 1) % n]
        if (a.y > p.y) != (b.y > p.y):
            x_cross = a.x + (p.y - a.y) * (b.x - a.x) / (b.y - a.y)
            if p.x < x_cross:
                inside = not inside
    return inside


def _distance_to_segment(p: Point, a: Point, b: Point) -> float:
    dx, dy = b.x - a.x, b.y - a.y
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return p.distance_to(a)
    t = max(0.0, min(1.0, ((p.x - a.x) * dx + (p.y - a.y) * dy) / length_sq))
    return math.hypot(p.x - (a.x + t * dx), p.y - (a.y + t * dy))


def distance_to_polygon_edge(p: Point, polygon: Polygon) -> float:
    n = len(polygon)
    return min(_distance_to_segment(p, polygon[i], polygon[(i + 1) % n]) for i in range(n))


def polygon_gap(a: Polygon, b: Polygon) -> float:
    """Smallest distance between the edges of two polygons (0 if they cross)."""
    return min(min(distance_to_polygon_edge(p, b) for p in a), min(distance_to_polygon_edge(p, a) for p in b))
