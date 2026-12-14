"""Orthographic 2D views: dimensioned top view and edge (thickness) view."""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

from reportlab.pdfgen.canvas import Canvas

from cadgen.domain.forming import FormedPart
from cadgen.domain.geometry import ArcSegment, Circle, Contour, PartGeometry, Point

from . import dimensions as dim
from .layout import Rect
from .theme import ACCENT, ENGRAVE, INK, LINE, OUTLINE_WIDTH, THIN_WIDTH

# Room reserved around the part (points): dimensions sit left/below,
# hole and radius callouts sit above/right.
PAD_LEFT, PAD_RIGHT, PAD_BOTTOM, PAD_TOP = 40.0, 120.0, 38.0, 44.0
CALLOUT_STEP = 13.0


@dataclass(frozen=True)
class ViewTransform:
    """Maps part inches to page points."""

    scale: float
    origin_x: float
    origin_y: float
    min_x: float
    min_y: float

    def x(self, value: float) -> float:
        return self.origin_x + (value - self.min_x) * self.scale

    def y(self, value: float) -> float:
        return self.origin_y + (value - self.min_y) * self.scale

    def pt(self, p: Point) -> tuple[float, float]:
        return self.x(p.x), self.y(p.y)


def fit_transform(geometry: PartGeometry, area: Rect) -> ViewTransform:
    b = geometry.bounds
    usable_w = area.w - PAD_LEFT - PAD_RIGHT
    usable_h = area.h - PAD_BOTTOM - PAD_TOP
    scale = min(usable_w / b.width, usable_h / b.height)
    origin_x = area.x + PAD_LEFT + (usable_w - b.width * scale) / 2
    origin_y = area.y + PAD_BOTTOM + (usable_h - b.height * scale) / 2
    return ViewTransform(scale, origin_x, origin_y, b.min_x, b.min_y)


class TopViewRenderer:
    def draw(self, c: Canvas, geometry: PartGeometry, area: Rect) -> ViewTransform:
        t = fit_transform(geometry, area)
        title = "FLAT PATTERN" if geometry.forming else "TOP VIEW"
        dim.view_caption(c, area.x + 10, area.top - 14, title, f"Scale {t.scale / 72:.3f}:1  (in)")
        self._outline(c, geometry, t)
        self._holes(c, geometry.holes, t)
        self._bend_lines(c, geometry, t)
        self._engraving(c, geometry, t)
        self._overall_dimensions(c, geometry, t)
        self._callouts(c, geometry, t)
        return t

    @staticmethod
    def _contour_path(c: Canvas, contour: Contour, t: ViewTransform):
        points = contour.to_points(tolerance=0.5 / t.scale)
        path = c.beginPath()
        path.moveTo(*t.pt(points[0]))
        for p in points[1:]:
            path.lineTo(*t.pt(p))
        path.close()
        return path

    def _outline(self, c: Canvas, geometry: PartGeometry, t: ViewTransform) -> None:
        c.saveState()
        c.setStrokeColor(INK)
        c.setLineWidth(OUTLINE_WIDTH)
        c.setFillColorRGB(0.97, 0.98, 0.99)
        c.drawPath(self._contour_path(c, geometry.outer, t), stroke=1, fill=1)
        for index, cutout in enumerate(geometry.cutouts, start=1):
            c.setFillColorRGB(1, 1, 1)
            c.drawPath(self._contour_path(c, cutout, t), stroke=1, fill=1)
            b = cutout.bounds
            c.setFillColor(ACCENT)
            c.setFont("Helvetica-Bold", 6)
            c.drawCentredString(t.x((b.min_x + b.max_x) / 2), t.y((b.min_y + b.max_y) / 2) - 2, f"C{index}")
        c.restoreState()

    @staticmethod
    def _holes(c: Canvas, holes: tuple[Circle, ...], t: ViewTransform) -> None:
        c.saveState()
        for index, hole in enumerate(holes, start=1):
            cx, cy = t.pt(hole.center)
            r = hole.radius * t.scale
            c.setStrokeColor(INK)
            c.setFillColorRGB(1, 1, 1)
            c.setLineWidth(OUTLINE_WIDTH)
            c.circle(cx, cy, r, stroke=1, fill=1)
            c.setStrokeColor(LINE)
            c.setLineWidth(THIN_WIDTH)
            c.setDash(4, 1.5)
            ext = r + 3
            c.line(cx - ext, cy, cx + ext, cy)
            c.line(cx, cy - ext, cx, cy + ext)
            c.setDash()
            c.setFillColor(ACCENT)
            c.setFont("Helvetica-Bold", 6)
            c.drawRightString(cx - r * 0.72 - 1, cy + r * 0.72 + 1, f"H{index}")
        c.restoreState()

    @staticmethod
    def _bend_lines(c: Canvas, geometry: PartGeometry, t: ViewTransform) -> None:
        if not geometry.bend_lines:
            return
        c.saveState()
        c.setStrokeColorRGB(0.09, 0.64, 0.29)
        c.setLineWidth(0.8)
        c.setDash(6, 3)
        for index, bend in enumerate(geometry.bend_lines, start=1):
            (x1, y1), (x2, y2) = t.pt(bend.start), t.pt(bend.end)
            c.line(x1, y1, x2, y2)
            c.setFillColorRGB(0.09, 0.64, 0.29)
            c.setFont("Helvetica-Bold", 6)
            c.drawString(x2 + 2, y2 + 2, f"B{index}")
        c.restoreState()

    @staticmethod
    def _engraving(c: Canvas, geometry: PartGeometry, t: ViewTransform) -> None:
        if not geometry.engraving:
            return
        c.saveState()
        c.setStrokeColor(ENGRAVE)
        c.setLineWidth(0.4)
        for stroke in geometry.engraving:
            path = c.beginPath()
            path.moveTo(*t.pt(stroke.points[0]))
            for p in stroke.points[1:]:
                path.lineTo(*t.pt(p))
            c.drawPath(path, stroke=1, fill=0)
        c.restoreState()

    @staticmethod
    def _overall_dimensions(c: Canvas, geometry: PartGeometry, t: ViewTransform) -> None:
        b = geometry.bounds
        x1, x2, y1, y2 = t.x(b.min_x), t.x(b.max_x), t.y(b.min_y), t.y(b.max_y)
        dim.horizontal_dimension(c, x1, x2, y1, y1 - 20, f"{b.width:.3f}")
        dim.vertical_dimension(c, y1, y2, x1, x1 - 20, f"{b.height:.3f}")

    @staticmethod
    def _callouts(c: Canvas, geometry: PartGeometry, t: ViewTransform) -> None:
        """Corner-radius and hole-size notes stacked in a column right of the part."""
        b = geometry.bounds
        column_x = t.x(b.max_x) + 16
        row_y = t.y(b.max_y) + 14

        arcs = [s for s in geometry.outer.segments if isinstance(s, ArcSegment)]
        # A shared "nX R" note only makes sense when every edge arc has the same radius.
        if arcs and max(a.radius for a in arcs) - min(a.radius for a in arcs) < 1e-4:
            corner = max(arcs, key=lambda a: (a.center.x, a.center.y))
            tip = t.pt(corner.point_at(corner.start_angle + corner.sweep / 2))
            count = f"{len(arcs)}X " if len(arcs) > 1 else ""
            dim.leader(c, *tip, column_x, row_y, f"{count}R{corner.radius:.3f}")
            row_y -= CALLOUT_STEP

        groups: dict[float, list[Circle]] = defaultdict(list)
        for hole in geometry.holes:
            groups[round(hole.diameter, 4)].append(hole)
        for diameter, members in sorted(groups.items(), reverse=True):
            anchor = max(members, key=lambda h: (h.center.x, h.center.y))
            cx, cy = t.pt(anchor.center)
            angle = math.atan2(row_y - cy, column_x - cx)
            r = anchor.radius * t.scale
            count = f"{len(members)}X " if len(members) > 1 else ""
            dim.leader(c, cx + r * math.cos(angle), cy + r * math.sin(angle), column_x, row_y,
                       f"{count}Ø{diameter:.3f} THRU")
            row_y -= CALLOUT_STEP

        if geometry.forming:
            TopViewRenderer._bend_notes(c, geometry.forming, column_x, row_y - 4)

    @staticmethod
    def _bend_notes(c: Canvas, forming: FormedPart, x: float, y: float) -> None:
        c.saveState()
        c.setFillColorRGB(0.09, 0.64, 0.29)
        c.setFont("Helvetica-Bold", 6.5)
        for zone in forming.zones:
            c.drawString(x, y, f"B{zone.index}  {zone.direction} {zone.angle_deg:g}°  R{forming.radius:.3f}")
            y -= CALLOUT_STEP - 3
        c.setFont("Helvetica", 6)
        c.drawString(x, y, f"K-factor {forming.k_factor:g}")
        c.restoreState()


class EdgeViewRenderer:
    """Front edge view drawn at the top view's scale, aligned beneath it.
    For a bent part it shows the formed side profile instead, scaled to fit."""

    def draw(self, c: Canvas, geometry: PartGeometry, area: Rect, top: ViewTransform) -> None:
        if geometry.forming:
            self._draw_formed(c, geometry.forming, area)
            return
        b = geometry.bounds
        x1, x2 = top.x(b.min_x), top.x(b.max_x)
        height = max(geometry.thickness * top.scale, 1.5)
        y = area.y + (area.h - height) / 2
        c.saveState()
        c.setStrokeColor(INK)
        c.setFillColorRGB(0.62, 0.68, 0.76)
        c.setLineWidth(0.8)
        c.rect(x1, y, x2 - x1, height, stroke=1, fill=1)
        c.restoreState()
        dim.view_caption(c, area.x + 10, area.top - 12, "EDGE VIEW")
        dim.leader(c, x2, y + height / 2, x2 + 18, y + height / 2 + 10, f"{geometry.thickness:.3f} THK")

    @staticmethod
    def _draw_formed(c: Canvas, forming: FormedPart, area: Rect) -> None:
        section = forming.section()
        xs, zs = [p[0] for p in section], [p[1] for p in section]
        width, height = max(xs) - min(xs), max(zs) - min(zs)
        box = Rect(area.x + 130, area.y + 6, area.w - 260, area.h - 12)
        scale = min(box.w / width, box.h / height)
        ox = box.x + (box.w - width * scale) / 2 - min(xs) * scale
        oy = box.y + (box.h - height * scale) / 2 - min(zs) * scale
        path = c.beginPath()
        for i, (x, z) in enumerate(section):
            (path.lineTo if i else path.moveTo)(ox + x * scale, oy + z * scale)
        path.close()
        c.saveState()
        c.setStrokeColor(INK)
        c.setFillColorRGB(0.62, 0.68, 0.76)
        c.setLineWidth(0.6)
        c.drawPath(path, stroke=1, fill=1)
        c.restoreState()
        formed_x, _, formed_z = forming.formed_size()
        dim.view_caption(c, area.x + 10, area.top - 12, "SIDE VIEW (FORMED)", f"Scale {scale / 72:.3f}:1")
        dim.view_caption(c, area.x + 10, area.top - 24, f"{formed_x:.3f} x {formed_z:.3f} in",
                         f"{forming.thickness:.3f} THK")
