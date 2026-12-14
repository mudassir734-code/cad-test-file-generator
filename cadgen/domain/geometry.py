"""Format-independent 2D geometry primitives.

Every exporter (DXF, STEP, PDF, preview) and the metrics calculator read the
same :class:`PartGeometry`, so a part is described exactly once.
All values are in inches; angles are in degrees, counter-clockwise positive.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Union

from .forming import FormedPart


@dataclass(frozen=True)
class Point:
    x: float
    y: float

    def distance_to(self, other: "Point") -> float:
        return math.hypot(self.x - other.x, self.y - other.y)


@dataclass(frozen=True)
class Bounds:
    min_x: float
    min_y: float
    max_x: float
    max_y: float

    @property
    def width(self) -> float:
        return self.max_x - self.min_x

    @property
    def height(self) -> float:
        return self.max_y - self.min_y

    def union(self, other: "Bounds") -> "Bounds":
        return Bounds(
            min(self.min_x, other.min_x),
            min(self.min_y, other.min_y),
            max(self.max_x, other.max_x),
            max(self.max_y, other.max_y),
        )

    @staticmethod
    def of_points(points: list[Point]) -> "Bounds":
        xs = [p.x for p in points]
        ys = [p.y for p in points]
        return Bounds(min(xs), min(ys), max(xs), max(ys))


@dataclass(frozen=True)
class LineSegment:
    start: Point
    end: Point

    @property
    def length(self) -> float:
        return self.start.distance_to(self.end)

    def sample(self, _tolerance: float) -> list[Point]:
        return [self.start, self.end]

    def reversed(self) -> "LineSegment":
        return LineSegment(self.end, self.start)


@dataclass(frozen=True)
class ArcSegment:
    center: Point
    radius: float
    start_angle: float
    sweep: float  # signed: + counter-clockwise, - clockwise

    @property
    def end_angle(self) -> float:
        return self.start_angle + self.sweep

    def point_at(self, angle_deg: float) -> Point:
        a = math.radians(angle_deg)
        return Point(self.center.x + self.radius * math.cos(a), self.center.y + self.radius * math.sin(a))

    @property
    def start(self) -> Point:
        return self.point_at(self.start_angle)

    @property
    def end(self) -> Point:
        return self.point_at(self.end_angle)

    @property
    def length(self) -> float:
        return self.radius * abs(math.radians(self.sweep))

    @property
    def bulge(self) -> float:
        """DXF polyline bulge: tan(sweep / 4), negative for clockwise arcs."""
        return math.tan(math.radians(self.sweep) / 4.0)

    def segment_area(self) -> float:
        """Signed area between the chord and the arc."""
        theta = math.radians(self.sweep)
        return 0.5 * self.radius**2 * (theta - math.sin(theta))

    def sample(self, tolerance: float) -> list[Point]:
        steps = max(2, math.ceil(abs(self.sweep) / max(1.0, math.degrees(2 * math.acos(max(0.0, 1 - tolerance / self.radius))))))
        return [self.point_at(self.start_angle + self.sweep * i / steps) for i in range(steps + 1)]

    def extreme_points(self) -> list[Point]:
        """End points plus any 0°/90°/180°/270° point the arc passes through (exact bounds)."""
        lo, hi = sorted((self.start_angle, self.end_angle))
        points = [self.start, self.end]
        first = math.ceil(lo / 90.0) * 90
        points += [self.point_at(a) for a in range(int(first), int(math.floor(hi)) + 1, 90) if lo <= a <= hi]
        return points

    def reversed(self) -> "ArcSegment":
        return ArcSegment(self.center, self.radius, self.start_angle + self.sweep, -self.sweep)


Segment = Union[LineSegment, ArcSegment]


@dataclass(frozen=True)
class Contour:
    """A closed loop of line and arc segments, ordered head-to-tail."""

    segments: tuple[Segment, ...]

    @property
    def length(self) -> float:
        return sum(s.length for s in self.segments)

    @property
    def signed_area(self) -> float:
        chord_area = sum(
            (s.start.x * s.end.y - s.end.x * s.start.y) / 2.0 for s in self.segments
        )
        bulge_area = sum(s.segment_area() for s in self.segments if isinstance(s, ArcSegment))
        return chord_area + bulge_area

    @property
    def area(self) -> float:
        return abs(self.signed_area)

    def reversed(self) -> "Contour":
        return Contour(tuple(s.reversed() for s in reversed(self.segments)))

    def counter_clockwise(self) -> "Contour":
        return self if self.signed_area >= 0 else self.reversed()

    def to_points(self, tolerance: float = 0.005) -> list[Point]:
        points: list[Point] = []
        for segment in self.segments:
            sampled = segment.sample(tolerance)
            points.extend(sampled if not points else sampled[1:])
        return points

    @property
    def bounds(self) -> Bounds:
        points: list[Point] = []
        for s in self.segments:
            points += s.extreme_points() if isinstance(s, ArcSegment) else [s.start, s.end]
        return Bounds.of_points(points)


@dataclass(frozen=True)
class Circle:
    center: Point
    radius: float

    @property
    def diameter(self) -> float:
        return 2 * self.radius

    @property
    def circumference(self) -> float:
        return 2 * math.pi * self.radius

    @property
    def area(self) -> float:
        return math.pi * self.radius**2


@dataclass(frozen=True)
class Polyline:
    """An open or closed chain of points (used for engraving strokes)."""

    points: tuple[Point, ...]

    @property
    def length(self) -> float:
        return sum(a.distance_to(b) for a, b in zip(self.points, self.points[1:]))


@dataclass(frozen=True)
class BendLine:
    """Centre line of a bend on the flat blank."""

    start: Point
    end: Point
    angle_deg: float | None = None
    direction: str | None = None  # "UP" or "DOWN"

    @property
    def length(self) -> float:
        return self.start.distance_to(self.end)


@dataclass(frozen=True)
class PartGeometry:
    """The flat blank as cut. outer: the part edge. holes: round through-holes. cutouts: any
    other inner cut-out loop. forming: how a bent part is folded (None for a flat plate)."""

    outer: Contour
    thickness: float
    holes: tuple[Circle, ...] = ()
    cutouts: tuple[Contour, ...] = ()
    engraving: tuple[Polyline, ...] = ()
    bend_lines: tuple[BendLine, ...] = field(default_factory=tuple)
    forming: FormedPart | None = None

    @property
    def bounds(self) -> Bounds:
        return self.outer.bounds
