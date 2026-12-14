"""Lightweight geometry payload the web UI draws as SVG (inches, y axis up)."""

from __future__ import annotations

import math
from collections.abc import Iterable

from cadgen.domain.geometry import PartGeometry, Point
from cadgen.domain.nesting import NestResult
from cadgen.domain.order import SheetSpec

PREVIEW_TOLERANCE_IN = 0.004
HOLE_SAMPLES = 32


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
        "formed": _formed_preview(geometry) if geometry.forming else None,
    }


def _formed_preview(geometry: PartGeometry) -> dict:
    """3D data for the browser's isometric view of a bent part: the cross-section to extrude
    along Y, plus holes and engraving already placed on the formed faces."""
    forming = geometry.forming
    t = forming.thickness

    def place(x: float, y: float, depth: float) -> list[float]:
        return [round(v, 5) for v in forming.map_point(x, y, depth)[0]]

    holes = []
    for hole in geometry.holes:
        ring = [(hole.center.x + hole.radius * math.cos(a), hole.center.y + hole.radius * math.sin(a))
                for a in (2 * math.pi * k / HOLE_SAMPLES for k in range(HOLE_SAMPLES))]
        normal = [round(v, 5) for v in forming.map_point(hole.center.x, hole.center.y, t)[1]]
        holes.append({
            "top": [place(x, y, t) for x, y in ring],  # face the normal points out of
            "bottom": [place(x, y, 0.0) for x, y in ring],
            "normal": normal,
        })
    return {
        "section": [[round(x, 5), round(z, 5)] for x, z in forming.section()],
        "width": forming.width,
        "holes": holes,
        "engraving": [
            {"points": [place(p.x, p.y, t + 1e-3) for p in stroke.points],
             "normal": [round(v, 5) for v in forming.map_point(stroke.points[0].x, stroke.points[0].y, t)[1]]}
            for stroke in geometry.engraving
        ],
        "size": [round(v, 4) for v in forming.formed_size()],
        "flat_length": round(forming.flat_length, 4),
    }


def build_nest_preview(nest: NestResult, sheet: SheetSpec) -> dict:
    """Sheet layout for the first sheet; the UI draws the part outline at each placement."""
    return {
        "sheet": {"length": sheet.length, "width": sheet.width, "edge_margin": sheet.edge_margin},
        "placements": [{"x": p.x, "y": p.y, "rotated": p.rotated} for p in nest.placements],
        "parts_per_sheet": nest.parts_per_sheet,
        "sheets_needed": nest.sheets_needed,
    }
