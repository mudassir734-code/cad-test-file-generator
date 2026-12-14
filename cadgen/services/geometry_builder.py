"""Builds format-independent :class:`PartGeometry` from a plate specification."""

from __future__ import annotations

from cadgen.domain.geometry import ArcSegment, Circle, Contour, LineSegment, PartGeometry, Point, Segment
from cadgen.domain.plate import FlatPlateSpec, FlatPlateValidator, GeometryValidator

from .engraving import EngravingRenderer

_EPS = 1e-9


def rounded_rectangle(length: float, width: float, radius: float) -> Contour:
    """Counter-clockwise rounded rectangle with its lower-left corner at the origin."""
    if radius <= _EPS:
        corners = [Point(0, 0), Point(length, 0), Point(length, width), Point(0, width)]
        return Contour(tuple(LineSegment(a, b) for a, b in zip(corners, corners[1:] + corners[:1])))
    r = radius
    corners = [  # (corner-arc centre, start angle) in CCW order, starting bottom-right
        (Point(length - r, r), 270.0),
        (Point(length - r, width - r), 0.0),
        (Point(r, width - r), 90.0),
        (Point(r, r), 180.0),
    ]
    edges = [  # straight edge that precedes each corner
        (Point(r, 0), Point(length - r, 0)),
        (Point(length, r), Point(length, width - r)),
        (Point(length - r, width), Point(r, width)),
        (Point(0, width - r), Point(0, r)),
    ]
    segments: list[Segment] = []
    for (start, end), (centre, angle) in zip(edges, corners):
        if start.distance_to(end) > _EPS:
            segments.append(LineSegment(start, end))
        segments.append(ArcSegment(centre, r, angle, 90.0))
    return Contour(tuple(segments))


class PlateGeometryBuilder:
    def __init__(
        self,
        engraving_renderer: EngravingRenderer,
        spec_validator: FlatPlateValidator,
        geometry_validator: GeometryValidator,
    ):
        self._engraving = engraving_renderer
        self._spec_validator = spec_validator
        self._geometry_validator = geometry_validator

    def build(self, spec: FlatPlateSpec) -> PartGeometry:
        self._spec_validator.validate(spec)
        shape = spec.shape
        geometry = PartGeometry(
            outer=rounded_rectangle(shape.length, shape.width, shape.corner_radius),
            thickness=spec.thickness,
            holes=tuple(Circle(Point(h.x, h.y), h.radius) for h in shape.holes),
            engraving=self._engraving.render(spec.engraving) if spec.engraving else (),
        )
        self._geometry_validator.validate(spec, geometry)
        return geometry
