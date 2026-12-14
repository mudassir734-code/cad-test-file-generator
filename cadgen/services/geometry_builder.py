"""Builds format-independent :class:`PartGeometry` from a plate specification."""

from __future__ import annotations

from cadgen.domain.forming import FormedPart
from cadgen.domain.geometry import ArcSegment, BendLine, Circle, Contour, LineSegment, PartGeometry, Point, Segment
from cadgen.domain.plate import BentShape, FlatPlateSpec, FlatPlateValidator, GeometryValidator, RectangleShape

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
        common = {
            "thickness": spec.thickness,
            "holes": tuple(Circle(Point(h.x, h.y), h.radius) for h in shape.holes),
            "engraving": self._engraving.render(spec.engraving) if spec.engraving else (),
        }
        if isinstance(shape, BentShape):
            geometry = self._bent(shape, spec.thickness, common)
        else:
            geometry = self._flat(shape, common)
        self._geometry_validator.validate(spec, geometry)
        return geometry

    @staticmethod
    def _flat(shape: RectangleShape, common: dict) -> PartGeometry:
        return PartGeometry(outer=rounded_rectangle(shape.length, shape.width, shape.corner_radius), **common)

    @staticmethod
    def _bent(shape: BentShape, thickness: float, common: dict) -> PartGeometry:
        """The cut geometry is the unfolded blank; ``forming`` says how to fold it."""
        forming = FormedPart(shape.design, shape.width, thickness)
        bend_lines = tuple(
            BendLine(Point(z.center_x, 0.0), Point(z.center_x, shape.width), z.angle_deg, z.direction)
            for z in forming.zones
        )
        return PartGeometry(
            outer=rounded_rectangle(forming.flat_length, shape.width, 0.0),
            bend_lines=bend_lines,
            forming=forming,
            **common,
        )
