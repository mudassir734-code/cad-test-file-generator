"""Setup plan page: order data, production totals, sheet nest and laser technology.

Mirrors the sections of a TRUMPF setup plan so shop and QA read the same values.
"""

from __future__ import annotations

from reportlab.pdfgen.canvas import Canvas

from cadgen.domain.geometry import PartGeometry, Point
from cadgen.domain.nesting import Placement

from ..base import ExportContext
from . import dimensions as dim
from .layout import SETUP_HEADER, SETUP_NEST, SETUP_ORDER, SETUP_PRODUCTION, SETUP_TECHNOLOGY, Rect
from .panels import draw_key_value_table
from .theme import ACCENT, ENGRAVE, FONT, FONT_BOLD, INK, LINE, MUTED, PANEL

ROW_H = 12.4
NEST_PAD = 26.0


def _place(point: Point, placement: Placement, geometry: PartGeometry) -> tuple[float, float]:
    """Part coordinates -> sheet coordinates for one placement (0° or 90° CCW)."""
    b = geometry.bounds
    px, py = point.x - b.min_x, point.y - b.min_y
    if placement.rotated:
        return placement.x + (b.height - py), placement.y + px
    return placement.x + px, placement.y + py


class SetupPlanPage:
    def draw(self, c: Canvas, ctx: ExportContext) -> None:
        self._header(c, ctx)
        draw_key_value_table(c, SETUP_ORDER, "PART / ORDER INFORMATION", self._order_rows(ctx), ROW_H)
        draw_key_value_table(c, SETUP_PRODUCTION, "PRODUCTION PACKAGE", self._production_rows(ctx), ROW_H)
        self._nest(c, ctx, SETUP_NEST)
        self._technology(c, ctx, SETUP_TECHNOLOGY)

    @staticmethod
    def _header(c: Canvas, ctx: ExportContext) -> None:
        area = SETUP_HEADER
        c.saveState()
        c.setFillColor(PANEL)
        c.rect(area.x, area.y, area.w, area.h, stroke=0, fill=1)
        c.setFillColor(INK)
        c.setFont(FONT_BOLD, 13)
        c.drawString(area.x + 10, area.y + 10, "SETUP PLAN")
        c.setFillColor(ACCENT)
        c.drawString(area.x + 110, area.y + 10, ctx.spec.part_number)
        c.setFillColor(MUTED)
        c.setFont(FONT, 8)
        c.drawRightString(area.right - 10, area.y + 11, ctx.generated_at.strftime("%Y-%m-%d %H:%M"))
        c.restoreState()

    @staticmethod
    def _order_rows(ctx: ExportContext) -> list[tuple[str, str]]:
        spec, order, m = ctx.spec, ctx.spec.order, ctx.metrics
        return [
            ("Part no.", spec.part_number),
            ("Part des.", order.description),
            ("Drawing no.", order.drawing_number),
            ("Version / Rev", order.revision),
            ("Order no.", order.order_number),
            ("Customer", order.customer),
            ("Pcs", str(order.quantity)),
            ("Material", f"{spec.material.name} ({spec.material.grade})"),
            ("Raw material", spec.material.raw_material_code),
            ("Dimensions", f"{m.length:.4f} x {m.width:.4f} in"),
            ("Part weight", f"{m.weight_lb:.3f} lb"),
            ("Surface", f"{m.surface_ft2:.6f} ft²"),
            ("Cutting length", f"{m.cut_length:.3f} in"),
        ]

    @staticmethod
    def _production_rows(ctx: ExportContext) -> list[tuple[str, str]]:
        p, m = ctx.production, ctx.metrics
        return [
            ("Piercing points (1 pc)", str(m.pierces)),
            ("Part processing time (est.)", p.part_time_label),
            ("Part processing time dec. (min)", f"{p.part_time_min:.3f}"),
            ("Raw sheet", f"{p.sheet_length:.4f} x {p.sheet_width:.4f} x {p.sheet_thickness:.4f} in"),
            ("Quantity on sheet", str(p.parts_per_sheet)),
            ("Number of sheets", str(p.sheets_needed)),
            ("Production package weight", f"{p.material_weight_lb:.4f} lb"),
            ("Production package scrap", f"{p.scrap_percent:.2f} %"),
            ("Minimum blank", f"{p.min_blank_length:.4f} x {p.min_blank_width:.4f} in"),
            ("Total cutting length", f"{p.total_cut_length:.4f} in"),
            ("Total piercing points", str(p.total_pierces)),
            ("Total weight of parts", f"{p.total_part_weight_lb:.3f} lb"),
            ("Total runtime (est.)", p.total_time_label),
        ]

    @staticmethod
    def _nest(c: Canvas, ctx: ExportContext, area: Rect) -> None:
        sheet, geometry, nest = ctx.spec.sheet, ctx.geometry, ctx.nest
        dim.view_caption(
            c, area.x + 10, area.top - 14, "SHEET 1 NEST",
            f"{len(nest.placements)} of {ctx.production.quantity} pcs  ·  {nest.parts_per_sheet} per sheet  ·  "
            f"rectangular grid estimate",
        )
        inner = Rect(area.x + NEST_PAD, area.y + NEST_PAD, area.w - 2 * NEST_PAD, area.h - 2 * NEST_PAD - 10)
        scale = min(inner.w / sheet.length, inner.h / sheet.width)
        ox = inner.x + (inner.w - sheet.length * scale) / 2
        oy = inner.y + (inner.h - sheet.width * scale) / 2

        def pt(x: float, y: float) -> tuple[float, float]:
            return ox + x * scale, oy + y * scale

        c.saveState()
        c.setStrokeColor(INK)
        c.setFillColorRGB(0.95, 0.96, 0.98)
        c.setLineWidth(0.8)
        c.rect(ox, oy, sheet.length * scale, sheet.width * scale, stroke=1, fill=1)

        loops = [geometry.outer.to_points(tolerance=1.0 / scale)]
        loops += [cutout.to_points(tolerance=1.0 / scale) for cutout in geometry.cutouts]
        for index, placement in enumerate(nest.placements, start=1):
            c.setStrokeColor(INK)
            c.setLineWidth(0.5)
            for k, loop in enumerate(loops):
                path = c.beginPath()
                for i, p in enumerate(loop):
                    (path.lineTo if i else path.moveTo)(*pt(*_place(p, placement, geometry)))
                path.close()
                if k == 0:
                    c.setFillColorRGB(1, 1, 1)
                else:
                    c.setFillColorRGB(0.95, 0.96, 0.98)
                c.drawPath(path, stroke=1, fill=1)
            for hole in geometry.holes:
                c.circle(*pt(*_place(hole.center, placement, geometry)), hole.radius * scale, stroke=1, fill=0)
            c.setStrokeColor(ENGRAVE)
            c.setLineWidth(0.25)
            for stroke in geometry.engraving:
                epath = c.beginPath()
                for i, p in enumerate(stroke.points):
                    (epath.lineTo if i else epath.moveTo)(*pt(*_place(p, placement, geometry)))
                c.drawPath(epath, stroke=1, fill=0)
            w, h = (geometry.bounds.height, geometry.bounds.width) if placement.rotated else (
                geometry.bounds.width, geometry.bounds.height)
            c.setFillColor(ACCENT)
            c.setFont(FONT_BOLD, 7)
            c.drawCentredString(*pt(placement.x + w * 0.12, placement.y + h / 2), str(index))
        c.restoreState()

        x0, y0 = pt(0, 0)
        x1, y1 = pt(sheet.length, sheet.width)
        dim.horizontal_dimension(c, x0, x1, y0, y0 - 14, f"{sheet.length:.3f}")
        dim.vertical_dimension(c, y0, y1, x0, x0 - 14, f"{sheet.width:.3f}")

    @staticmethod
    def _technology(c: Canvas, ctx: ExportContext, area: Rect) -> None:
        p = ctx.process
        columns = [
            ("Table number", p.technology_table),
            ("Kerf", f"{p.kerf_in:g} in"),
            ("Nozzle", p.nozzle),
            ("Max. laser power", f"{p.max_laser_power_w} W"),
            ("Gas", f"{p.gas_type} = {p.gas_name}"),
            ("Cut speed", f"{p.cut_speed_in_per_min:g} in/min"),
            ("Pierce time", f"{p.pierce_time_s:g} s"),
            ("Engrave speed", f"{p.engrave_speed_in_per_min:g} in/min"),
        ]
        c.saveState()
        c.setFillColor(PANEL)
        c.rect(area.x, area.top - 15, area.w, 15, stroke=0, fill=1)
        c.setFillColor(INK)
        c.setFont(FONT_BOLD, 8)
        c.drawString(area.x + 8, area.top - 10.5, "LASER TECHNOLOGY")
        col_w = area.w / len(columns)
        for i, (label, value) in enumerate(columns):
            x = area.x + i * col_w
            c.setStrokeColor(LINE)
            c.setLineWidth(0.4)
            c.rect(x, area.top - 47, col_w, 32)
            c.setFillColor(MUTED)
            c.setFont(FONT, 6.5)
            c.drawString(x + 5, area.top - 26, label)
            c.setFillColor(INK)
            c.setFont(FONT_BOLD, 8)
            c.drawString(x + 5, area.top - 40, value)
        c.setFillColor(MUTED)
        c.setFont(FONT, 6.5)
        c.drawString(
            area.x + 8, area.y + 10,
            "Processing time = cut length / cut speed + pierces x pierce time + engraving / engrave speed. "
            "Times and nesting are estimates; the machine CAM (e.g. TruTops) is the final authority.",
        )
        c.restoreState()
