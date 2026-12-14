"""Flat plate specification and its design-rule validation.

The part's shape is either a flat rounded rectangle or a bent part (a strip folded along
parallel bends, see :mod:`forming`). Both carry holes; material, engraving, order and
sheet sit beside the shape.

Validation runs in two steps:
* :class:`FlatPlateValidator` checks the typed-in values before any geometry exists.
* :class:`GeometryValidator` checks the finished geometry (holes inside the edge,
  gaps between features, engraving inside the plate, sheet fit).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .errors import ValidationError
from .formats import CadFormat
from .forming import (
    DIRECTIONS, MAX_BEND_ANGLE_DEG, MAX_BENDS, MIN_BEND_ANGLE_DEG, BendDesign, FormedPart, outside_setback,
)
from .geometry import Bounds, PartGeometry, Point
from .geometry_checks import distance_to_polygon_edge, point_in_polygon, polygon_gap
from .material import Material
from .order import MAX_QUANTITY, OrderInfo, SheetSpec

MAX_PLATE_SIZE_IN = 120.0
MIN_PLATE_SIZE_IN = 0.5
CHECK_TOLERANCE_IN = 0.002  # contour sampling accuracy for the checks
EPS = 1e-6
MIN_STRAIGHT_FLANGE_T = 3.0  # straight material each flange needs, in thicknesses (press-brake guideline)
BEND_CLEARANCE_T = 2.0  # hole / engraving distance from a bend zone, in thicknesses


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
class BentShape:
    """A strip of ``width`` folded along parallel bends; holes are placed on the flat blank."""

    width: float  # Y extent (along the bend lines)
    design: BendDesign
    holes: tuple[HoleSpec, ...] = ()


PlateShape = RectangleShape | BentShape


@dataclass(frozen=True)
class FlatPlateSpec:
    part_number: str
    material: Material
    cad_format: CadFormat
    shape: PlateShape  # the blank is always cut flat; a BentShape is then formed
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
        shape = spec.shape
        shape_issues = (self._check_bent(shape, spec.thickness) if isinstance(shape, BentShape)
                        else self._check_rectangle(shape))
        issues = self._check_common(spec) + shape_issues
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


    @staticmethod
    def _check_bent(shape: BentShape, thickness: float) -> list[str]:
        design = shape.design
        issues: list[str] = []
        if not MIN_PLATE_SIZE_IN <= shape.width <= MAX_PLATE_SIZE_IN:
            issues.append(f"Width must be between {MIN_PLATE_SIZE_IN} and {MAX_PLATE_SIZE_IN} in.")
        if not 1 <= len(design.bends) <= MAX_BENDS:
            issues.append(f"A bent part needs between 1 and {MAX_BENDS} bends.")
        if len(design.flanges) != len(design.bends) + 1:
            issues.append("There must be exactly one more flange than bends.")
        if not 0 < design.k_factor <= 0.5:
            issues.append("K-factor must be greater than 0 and at most 0.5.")
        radius = design.radius_for(thickness)
        if radius < 0:
            issues.append("Inside bend radius cannot be negative.")
        for i, bend in enumerate(design.bends, start=1):
            if not MIN_BEND_ANGLE_DEG <= bend.angle_deg <= MAX_BEND_ANGLE_DEG:
                issues.append(f"Bend {i}: angle must be between {MIN_BEND_ANGLE_DEG:g}° and {MAX_BEND_ANGLE_DEG:g}°.")
            if bend.direction not in DIRECTIONS:
                issues.append(f"Bend {i}: direction must be UP or DOWN.")
        if issues:
            return issues  # flange checks need valid bends

        setbacks = [outside_setback(b.angle_deg, radius, thickness) for b in design.bends]
        for i, length in enumerate(design.flanges):
            needed = (setbacks[i - 1] if i > 0 else 0.0) + (setbacks[i] if i < len(setbacks) else 0.0)
            needed += MIN_STRAIGHT_FLANGE_T * thickness
            if length < needed - EPS:
                issues.append(f"Flange {i + 1}: {length:.3f} in is too short for its bends; "
                              f"make it at least {needed:.3f} in.")
        if not issues:
            flat = FormedPart(design, shape.width, thickness).flat_length
            if flat > MAX_PLATE_SIZE_IN:
                issues.append(f"Flat blank is {flat:.3f} in long; the maximum is {MAX_PLATE_SIZE_IN:g} in.")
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

        if geometry.forming is not None:
            errors += self._check_bend_clearance(geometry, spec.thickness)
        errors += self._check_sheet_fit(spec, geometry.bounds)
        if errors:
            raise ValidationError(errors)

    @staticmethod
    def _check_bend_clearance(geometry: PartGeometry, thickness: float) -> list[str]:
        """Holes and engraving too close to a bend get distorted when the part is formed."""
        forming = geometry.forming
        gap = BEND_CLEARANCE_T * thickness
        errors = []
        for i, hole in enumerate(geometry.holes, start=1):
            zone = forming.zone_at(hole.center.x, margin=hole.radius + gap - EPS)
            if zone:
                errors.append(f"Hole {i}: keep it at least {gap:.3f} in away from bend {zone.index} "
                              f"(bend zone x = {zone.start_x:.3f}–{zone.end_x:.3f} in on the flat blank).")
        if geometry.engraving:
            xs = [p.x for stroke in geometry.engraving for p in stroke.points]
            lo, hi = min(xs) - gap, max(xs) + gap
            hit = next((z for z in forming.zones if lo < z.end_x and hi > z.start_x), None)
            if hit:
                errors.append(f"Engraving crosses bend {hit.index}: keep it on one flange, "
                              f"at least {gap:.3f} in from the bend.")
        return errors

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

