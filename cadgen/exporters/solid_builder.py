"""Builds a 3D B-rep solid (CadQuery / OpenCascade) from part geometry.

Shared by the STEP exporter and the PDF 3D view so both show the same model.
"""

from __future__ import annotations

import cadquery as cq

from cadgen.domain.geometry import ArcSegment, Contour, PartGeometry


class SolidBuilder:
    def build(self, geometry: PartGeometry) -> cq.Workplane:
        solid = self._extrude(geometry.outer, geometry.thickness)
        for cutout in geometry.cutouts:
            solid = solid.cut(self._extrude(cutout, geometry.thickness))
        for hole in geometry.holes:
            cutter = (
                cq.Workplane("XY")
                .center(hole.center.x, hole.center.y)
                .circle(hole.radius)
                .extrude(geometry.thickness)
            )
            solid = solid.cut(cutter)
        return solid

    @staticmethod
    def _extrude(contour: Contour, thickness: float) -> cq.Workplane:
        segments = contour.segments
        first = segments[0].start
        wp = cq.Workplane("XY").moveTo(first.x, first.y)
        last = len(segments) - 1
        for i, seg in enumerate(segments):
            # Snap the final piece onto the start so imported loops with tiny gaps close exactly.
            end = (first.x, first.y) if i == last else (seg.end.x, seg.end.y)
            if isinstance(seg, ArcSegment):
                mid = seg.point_at(seg.start_angle + seg.sweep / 2.0)
                wp = wp.threePointArc((mid.x, mid.y), end)
            else:
                wp = wp.lineTo(*end)
        return wp.close().extrude(thickness)
