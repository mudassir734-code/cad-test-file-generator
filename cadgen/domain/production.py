"""Order-level production figures: the values a TRUMPF setup plan reports."""

from __future__ import annotations

from dataclasses import asdict, dataclass

from .material import Material, ProcessParameters
from .metrics import PRECISION, PartMetrics
from .nesting import NestResult, RectangularNester
from .order import OrderInfo, SheetSpec


def format_duration(seconds: float) -> str:
    """Seconds -> ``hh:mm:ss`` (setup-plan style)."""
    total = int(round(seconds))
    return f"{total // 3600:02d}:{total % 3600 // 60:02d}:{total % 60:02d}"


@dataclass(frozen=True)
class ProductionMetrics:
    quantity: int
    part_time_s: float  # estimated laser time for one part
    part_time_min: float  # same, decimal minutes ("Part processing time dec.")
    total_time_s: float
    total_cut_length: float
    total_pierces: int
    total_engraving_length: float
    total_part_weight_lb: float
    sheet_length: float
    sheet_width: float
    sheet_thickness: float
    sheet_weight_lb: float  # one raw sheet
    parts_per_sheet: int
    sheets_needed: int
    material_weight_lb: float  # all raw sheets ("Production package weight")
    scrap_percent: float
    min_blank_length: float
    min_blank_width: float

    @property
    def part_time_label(self) -> str:
        return format_duration(self.part_time_s)

    @property
    def total_time_label(self) -> str:
        return format_duration(self.total_time_s)

    def to_dict(self) -> dict:
        return {**asdict(self), "part_time": self.part_time_label, "total_time": self.total_time_label}


class ProductionCalculator:
    """Multiplies single-part metrics by Pcs and nests the order on raw sheets.

    * Part time  = cut length / cut speed + pierces x pierce time + engraving / engrave speed
    * Scrap %    = 1 - (Pcs x part weight) / (sheets x sheet weight)
    """

    def __init__(self, nester: RectangularNester | None = None):
        self._nester = nester or RectangularNester()

    def calculate(
        self,
        metrics: PartMetrics,
        material: Material,
        process: ProcessParameters,
        order: OrderInfo,
        sheet: SheetSpec,
    ) -> tuple[ProductionMetrics, NestResult]:
        qty = order.quantity
        part_time = (
            metrics.cut_length / process.cut_speed_in_per_min * 60.0
            + metrics.pierces * process.pierce_time_s
            + metrics.engraving_length / process.engrave_speed_in_per_min * 60.0
        )
        nest = self._nester.nest(metrics.length, metrics.width, qty, sheet)
        sheet_weight = sheet.length * sheet.width * material.thickness_in * material.density_lb_per_in3
        material_weight = sheet_weight * nest.sheets_needed
        parts_weight = metrics.weight_lb * qty
        scrap = (1 - parts_weight / material_weight) * 100 if material_weight else 0.0

        def r(v: float) -> float:
            return round(v, PRECISION)

        production = ProductionMetrics(
            quantity=qty,
            part_time_s=round(part_time, 1),
            part_time_min=round(part_time / 60.0, 3),
            total_time_s=round(part_time * qty, 1),
            total_cut_length=r(metrics.cut_length * qty),
            total_pierces=metrics.pierces * qty,
            total_engraving_length=r(metrics.engraving_length * qty),
            total_part_weight_lb=r(parts_weight),
            sheet_length=sheet.length,
            sheet_width=sheet.width,
            sheet_thickness=material.thickness_in,
            sheet_weight_lb=r(sheet_weight),
            parts_per_sheet=nest.parts_per_sheet,
            sheets_needed=nest.sheets_needed,
            material_weight_lb=r(material_weight),
            scrap_percent=round(scrap, 2),
            min_blank_length=nest.used_length,
            min_blank_width=nest.used_width,
        )
        return production, nest
