"""Builds a 3D B-rep solid (CadQuery / OpenCascade) from part geometry.

Shared by the STEP exporter and the PDF 3D view so both show the same model.
"""

from __future__ import annotations

import cadquery as cq

from cadgen.domain.forming import FormedPart
from cadgen.domain.geometry import ArcSegment, Contour, PartGeometry

_CUTTER_OVERLAP = 0.01  # cutters poke this far past both faces so the cut is clean


class SolidBuilder:
    def build(self, geometry: PartGeometry) -> cq.Workplane:
        if geometry.forming is not None:
            return self._build_formed(geometry, geometry.forming)
        return self._build_flat(geometry)

    def _build_flat(self, geometry: PartGeometry) -> cq.Workplane:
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

    @classmethod
    def _build_formed(cls, geometry: PartGeometry, forming: FormedPart) -> cq.Workplane:
        """Extrude the bent cross-section along the bend lines, then drill each hole normal to its flange."""
        stations = [0.0, *(x for z in forming.zones for x in (z.start_x, z.end_x)), forming.flat_length]
        # Workplane "XZ": local x = model X, local y = model Z, extrusion along -Y (hence the minus).
        wp = cq.Workplane("XZ").moveTo(*cls._xz(forming, stations[0], 0.0))
        wp = cls._trace(wp, forming, stations, depth=0.0)  # bottom face, forwards
        wp = wp.lineTo(*cls._xz(forming, stations[-1], forming.thickness))
        wp = cls._trace(wp, forming, stations[::-1], depth=forming.thickness)  # top face, back
        solid = wp.close().extrude(-forming.width)

        for hole in geometry.holes:
            base, normal = forming.map_point(hole.center.x, hole.center.y, -_CUTTER_OVERLAP)
            cutter = cq.Solid.makeCylinder(
                hole.radius, forming.thickness + 2 * _CUTTER_OVERLAP, cq.Vector(*base), cq.Vector(*normal)
            )
            solid = solid.cut(cq.Workplane("XY").add(cutter))
        return solid

    @classmethod
    def _trace(cls, wp: cq.Workplane, forming: FormedPart, stations: list[float], depth: float) -> cq.Workplane:
        """Lines along flat stretches, arcs through the middle of each bend zone."""
        for start, end in zip(stations, stations[1:]):
            middle = (start + end) / 2.0
            if forming.zone_at(middle):
                wp = wp.threePointArc(cls._xz(forming, middle, depth), cls._xz(forming, end, depth))
            elif abs(end - start) > 1e-9:
                wp = wp.lineTo(*cls._xz(forming, end, depth))
        return wp

    @staticmethod
    def _xz(forming: FormedPart, flat_x: float, depth: float) -> tuple[float, float]:
        point = forming.map_point(flat_x, 0.0, depth)[0]
        return point[0], point[2]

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
