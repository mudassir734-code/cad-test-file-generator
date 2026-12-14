"""Lightweight geometry payload the web UI draws as SVG (inches, y axis up)."""

from __future__ import annotations

from collections.abc import Iterable

from cadgen.domain.geometry import PartGeometry, Point
from cadgen.domain.nesting import NestResult
from cadgen.domain.order import SheetSpec

PREVIEW_TOLERANCE_IN = 0.004


def _points(points: Iterable[Point]) -> list[list[float]]:
    return [[round(p.x, 4), round(p.y, 4)] for p in points]


def build_preview(geometry: PartGeometry) -> dict:
    b = geometry.bounds
    return {
        "bounds": {"min_x": b.min_x, "min_y": b.min_y, "max_x": b.max_x, "max_y": b.max_y},
        "thickness": geometry.thickness,
        "outline": _points(geometry.outer.to_points(PREVIEW_TOLERANCE_IN)),
        "holes": [{"cx": h.center.x, "cy": h.center.y, "r": h.radius} for h in geometry.holes],
        "cutouts": [_points(c.to_points(PREVIEW_TOLERANCE_IN)) for c in geometry.cutouts],
        "engraving": [_points(stroke.points) for stroke in geometry.engraving],
        "bend_lines": [_points((b.start, b.end)) for b in geometry.bend_lines],
    }


def build_nest_preview(nest: NestResult, sheet: SheetSpec) -> dict:
    """Sheet layout for the first sheet; the UI draws the part outline at each placement."""
    return {
        "sheet": {"length": sheet.length, "width": sheet.width, "edge_margin": sheet.edge_margin},
        "placements": [{"x": p.x, "y": p.y, "rotated": p.rotated} for p in nest.placements],
        "parts_per_sheet": nest.parts_per_sheet,
        "sheets_needed": nest.sheets_needed,
    }
