"""2D flat-pattern DXF writer (AutoCAD R2007, inches).

Layer convention follows common CAD flat-pattern exports:
``CutCurves`` carries every through-cut contour; engraving gets its own layer
so CAM can assign a marking process to it.
"""

from __future__ import annotations

import io

import ezdxf
from ezdxf import units

from cadgen.domain.geometry import ArcSegment, Contour

from .base import ExportContext, ExportedFile

LAYER_CUT = "CutCurves"
LAYER_ENGRAVE = "Engrave"
LAYER_BEND = "BendLines"
BEND_NOTE_HEIGHT = 0.12  # in


class DxfExporter:
    def export(self, context: ExportContext) -> ExportedFile:
        doc = ezdxf.new("R2007", setup=False)
        doc.units = units.IN
        doc.header["$MEASUREMENT"] = 0  # imperial
        doc.layers.add(LAYER_CUT, color=7)
        doc.layers.add(LAYER_ENGRAVE, color=1)
        doc.layers.add(LAYER_BEND, color=3, linetype="Continuous")
        msp = doc.modelspace()

        geometry = context.geometry
        self._add_contour(msp, geometry.outer)
        for cutout in geometry.cutouts:
            self._add_contour(msp, cutout)
        for hole in geometry.holes:
            msp.add_circle((hole.center.x, hole.center.y), hole.radius, dxfattribs={"layer": LAYER_CUT})
        for stroke in geometry.engraving:
            msp.add_lwpolyline([(p.x, p.y) for p in stroke.points], dxfattribs={"layer": LAYER_ENGRAVE})
        for index, bend in enumerate(geometry.bend_lines, start=1):
            msp.add_line((bend.start.x, bend.start.y), (bend.end.x, bend.end.y), dxfattribs={"layer": LAYER_BEND})
            if geometry.forming:
                # Bend note along the line, as CAM / press-brake programs expect it.
                note = f"B{index} {bend.direction} {bend.angle_deg:g} R{geometry.forming.radius:.3f}"
                text = msp.add_text(note, height=BEND_NOTE_HEIGHT, rotation=90,
                                    dxfattribs={"layer": LAYER_BEND})
                text.set_placement((bend.start.x - BEND_NOTE_HEIGHT * 0.4, bend.start.y + BEND_NOTE_HEIGHT))

        stream = io.StringIO()
        doc.write(stream)
        return ExportedFile(f"{context.base_name}.dxf", stream.getvalue().encode("utf-8"))

    @staticmethod
    def _add_contour(msp, contour: Contour) -> None:
        vertices = [
            (seg.start.x, seg.start.y, seg.bulge if isinstance(seg, ArcSegment) else 0.0)
            for seg in contour.segments
        ]
        msp.add_lwpolyline(vertices, format="xyb", close=True, dxfattribs={"layer": LAYER_CUT})
