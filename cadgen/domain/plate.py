"""Flat plate specification and its design-rule validation.

The plate's shape is a parametric rounded rectangle with holes; material, engraving,
order and sheet sit beside it.

Validation runs in two steps:
* :class:`FlatPlateValidator` checks the typed-in values before any geometry exists.
* :class:`GeometryValidator` checks the finished geometry (holes inside the edge,
  gaps between features, engraving inside the plate, sheet fit).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .errors import ValidationError
from .formats import CadFormat
from .geometry import Bounds, PartGeometry, Point
from .geometry_checks import distance_to_polygon_edge, point_in_polygon, polygon_gap
from .material import Material
from .order import MAX_QUANTITY, OrderInfo, SheetSpec

MAX_PLATE_SIZE_IN = 120.0
MIN_PLATE_SIZE_IN = 0.5
CHECK_TOLERANCE_IN = 0.002  # contour sampling accuracy for the checks
EPS = 1e-6


@dataclass(frozen=True)
class HoleSpec:
    x: float
    y: float
    diameter: float

    @property
    def radius(self) -> float:
        return self.diameter / 2.0


@dataclass(frozen=True)
class EngravingSpec:
    text: str
    height: float
    x: float  # text centre, measured from the plate's lower-left corner
    y: float


@dataclass(frozen=True)
class RectangleShape:
    length: float  # X extent
    width: float  # Y extent
    corner_radius: float = 0.0
    holes: tuple[HoleSpec, ...] = ()


@dataclass(frozen=True)
class FlatPlateSpec:
    part_number: str
    material: Material
    cad_format: CadFormat
    shape: RectangleShape
    engraving: EngravingSpec | None = None
    order: OrderInfo = field(default_factory=OrderInfo)
    sheet: SheetSpec = field(default_factory=SheetSpec)

    @property
    def thickness(self) -> float:
        return self.material.thickness_in

    @property
    def min_web(self) -> float:
        """Minimum material left between features: one material thickness."""
        return self.thickness


class FlatPlateValidator:
    """Input checks that need no geometry."""

    def validate(self, spec: FlatPlateSpec) -> None:
        issues = self._check_common(spec) + self._check_rectangle(spec.shape)
        if issues:
            raise ValidationError(issues)

    @staticmethod
    def _check_common(spec: FlatPlateSpec) -> list[str]:
        issues: list[str] = []
        order, sheet = spec.order, spec.sheet
        if not spec.part_number.strip():
            issues.append("Part number is required.")
        if spec.engraving is not None and spec.engraving.height <= 0:
            issues.append("Engraving height must be greater than zero.")
        if not 1 <= order.quantity <= MAX_QUANTITY:
            issues.append(f"Pcs (quantity) must be between 1 and {MAX_QUANTITY}.")
        if sheet.length <= 0 or sheet.width <= 0:
            issues.append("Sheet length and width must be greater than zero.")
        if sheet.part_gap < 0 or sheet.edge_margin < 0:
            issues.append("Part gap and edge margin cannot be negative.")
        return issues

    @staticmethod
    def _check_rectangle(shape: RectangleShape) -> list[str]:
        issues: list[str] = []
        for name, value in (("Length", shape.length), ("Width", shape.width)):
            if not MIN_PLATE_SIZE_IN <= value <= MAX_PLATE_SIZE_IN:
                issues.append(f"{name} must be between {MIN_PLATE_SIZE_IN} and {MAX_PLATE_SIZE_IN} in.")
        if shape.corner_radius < 0:
            issues.append("Corner radius cannot be negative.")
        elif shape.corner_radius > min(shape.length, shape.width) / 2.0:
            issues.append("Corner radius cannot exceed half of the smaller plate side.")
        return issues


class GeometryValidator:
    """Design rules checked on the finished geometry; raises with every problem found."""

    def validate(self, spec: FlatPlateSpec, geometry: PartGeometry) -> None:
        web = spec.min_web
        outer = geometry.outer.to_points(CHECK_TOLERANCE_IN)
        cutouts = [c.to_points(CHECK_TOLERANCE_IN) for c in geometry.cutouts]
        errors: list[str] = []

        for i, hole in enumerate(geometry.holes, start=1):
            if hole.diameter < spec.thickness - EPS:
                errors.append(f"Hole {i}: diameter {hole.diameter:.3f} in is below the minimum "
                              f"({spec.thickness:.3f} in = material thickness).")
                continue
            inside = point_in_polygon(hole.center, outer)
            if not inside or distance_to_polygon_edge(hole.center, outer) < hole.radius + web - EPS:
                errors.append(f"Hole {i}: must stay at least {web:.3f} in from the plate edge.")

        for i, a in enumerate(geometry.holes, start=1):
            for j, b in enumerate(geometry.holes[i:], start=i + 1):
                if a.center.distance_to(b.center) - a.radius - b.radius < web - EPS:
                    errors.append(f"Holes {i} and {j}: need at least {web:.3f} in between them.")

        for k, cutout in enumerate(cutouts, start=1):
            if not all(point_in_polygon(p, outer) for p in cutout[:: max(1, len(cutout) // 16)]) \
                    or polygon_gap(cutout, outer) < web - EPS:
                errors.append(f"Cutout {k}: must stay at least {web:.3f} in inside the plate edge.")
            for i, hole in enumerate(geometry.holes, start=1):
                if point_in_polygon(hole.center, cutout) or \
                        distance_to_polygon_edge(hole.center, cutout) < hole.radius + web - EPS:
                    errors.append(f"Hole {i} and cutout {k}: need at least {web:.3f} in between them.")

        if geometry.engraving:
            extent = Bounds.of_points([p for stroke in geometry.engraving for p in stroke.points])
            corners = [(extent.min_x, extent.min_y), (extent.min_x, extent.max_y),
                       (extent.max_x, extent.min_y), (extent.max_x, extent.max_y)]
            if any(not point_in_polygon(Point(x, y), outer) or distance_to_polygon_edge(Point(x, y), outer) < web
                   for x, y in corners):
                errors.append(f"Engraving does not fit: keep it at least {web:.3f} in inside the plate edge.")

        errors += self._check_sheet_fit(spec, geometry.bounds)
        if errors:
            raise ValidationError(errors)

    @staticmethod
    def _check_sheet_fit(spec: FlatPlateSpec, bounds: Bounds) -> list[str]:
        # Compare short side with short side so a 90° rotation is allowed.
        sheet = spec.sheet
        usable = sorted((sheet.length - 2 * sheet.edge_margin, sheet.width - 2 * sheet.edge_margin))
        part = sorted((bounds.width, bounds.height))
        if part[0] > usable[0] + EPS or part[1] > usable[1] + EPS:
            return [f"Part {bounds.width:.3f} x {bounds.height:.3f} in does not fit on the "
                    f"{sheet.length:g} x {sheet.width:g} in sheet (edge margin {sheet.edge_margin:g} in)."]
        return []

