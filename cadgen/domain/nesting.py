"""Rectangular grid nesting: how many parts fit on a raw sheet.

Parts are placed by their bounding box in a grid, trying both 0° and 90°
orientations. This is a conservative estimate: true-shape nesting in CAM
software can interlock irregular parts and fit more.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .order import SheetSpec


@dataclass(frozen=True)
class Placement:
    x: float  # lower-left corner of the placed bounding box on the sheet
    y: float
    rotated: bool  # True = part turned 90° counter-clockwise


@dataclass(frozen=True)
class NestResult:
    parts_per_sheet: int
    columns: int
    rows: int
    rotated: bool
    sheets_needed: int
    placements: tuple[Placement, ...]  # first sheet only
    used_length: float  # "minimum blank" X
    used_width: float  # "minimum blank" Y


def _fit(count_space: float, size: float, gap: float) -> int:
    if size <= 0 or count_space < size:
        return 0
    return int(math.floor((count_space + gap + 1e-9) / (size + gap)))


class RectangularNester:
    def nest(self, part_length: float, part_width: float, quantity: int, sheet: SheetSpec) -> NestResult:
        usable_x = sheet.length - 2 * sheet.edge_margin
        usable_y = sheet.width - 2 * sheet.edge_margin
        options = []
        for rotated in (False, True):
            w, h = (part_width, part_length) if rotated else (part_length, part_width)
            cols, rows = _fit(usable_x, w, sheet.part_gap), _fit(usable_y, h, sheet.part_gap)
            options.append((cols * rows, not rotated, rotated, cols, rows, w, h))
        per_sheet, _, rotated, cols, rows, w, h = max(options)

        if per_sheet == 0:
            return NestResult(0, 0, 0, False, 0, (), 0.0, 0.0)

        on_first_sheet = min(quantity, per_sheet)
        placements = tuple(
            Placement(
                x=sheet.edge_margin + (i % cols) * (w + sheet.part_gap),
                y=sheet.edge_margin + (i // cols) * (h + sheet.part_gap),
                rotated=rotated,
            )
            for i in range(on_first_sheet)
        )
        used_cols = min(cols, on_first_sheet)
        used_rows = math.ceil(on_first_sheet / cols)
        return NestResult(
            parts_per_sheet=per_sheet,
            columns=cols,
            rows=rows,
            rotated=rotated,
            sheets_needed=math.ceil(quantity / per_sheet),
            placements=placements,
            used_length=round(used_cols * w + (used_cols - 1) * sheet.part_gap, 4),
            used_width=round(used_rows * h + (used_rows - 1) * sheet.part_gap, 4),
        )
