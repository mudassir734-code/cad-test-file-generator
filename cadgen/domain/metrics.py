"""Manufacturing metrics derived from part geometry."""

from __future__ import annotations

from dataclasses import asdict, dataclass

from .geometry import PartGeometry
from .material import Material

PRECISION = 4
SQ_IN_PER_SQ_FT = 144.0


@dataclass(frozen=True)
class PartMetrics:
    length: float
    width: float
    thickness: float
    gross_area: float
    net_area: float
    surface_ft2: float  # net area in ft² ("Surface" on the setup plan)
    volume: float
    weight_lb: float
    cut_length: float
    pierces: int
    holes: int
    cutouts: int
    bends: int
    engraving_length: float

    @property
    def size_label(self) -> str:
        return f"{self.length:.3f} x {self.width:.3f} x {self.thickness:.3f} in"

    def to_dict(self) -> dict:
        return asdict(self)


class MetricsCalculator:
    """Computes size, weight, cut length, pierces, holes, bends and engraving.

    * Cut length  = outer perimeter + every hole circumference + every cutout perimeter.
    * Pierces     = one per closed cut contour (outer profile + each hole + each cutout).
    * Net area    = outer area - holes - cutouts.
    * Weight      = net area x thickness x density.
    * Surface     = net area expressed in ft².
    * Engraving is marked, not cut, so it adds no pierces or cut length.
    """

    def calculate(self, geometry: PartGeometry, material: Material) -> PartMetrics:
        bounds = geometry.bounds
        gross_area = geometry.outer.area
        net_area = gross_area - sum(h.area for h in geometry.holes) - sum(c.area for c in geometry.cutouts)
        volume = net_area * geometry.thickness
        cut_length = (
            geometry.outer.length
            + sum(h.circumference for h in geometry.holes)
            + sum(c.length for c in geometry.cutouts)
        )

        def r(value: float) -> float:
            return round(value, PRECISION)

        return PartMetrics(
            length=r(bounds.width),
            width=r(bounds.height),
            thickness=r(geometry.thickness),
            gross_area=r(gross_area),
            net_area=r(net_area),
            surface_ft2=round(net_area / SQ_IN_PER_SQ_FT, 6),
            volume=r(volume),
            weight_lb=r(volume * material.density_lb_per_in3),
            cut_length=r(cut_length),
            pierces=1 + len(geometry.holes) + len(geometry.cutouts),
            holes=len(geometry.holes),
            cutouts=len(geometry.cutouts),
            bends=len(geometry.bend_lines),
            engraving_length=r(sum(p.length for p in geometry.engraving)),
        )
