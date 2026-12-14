"""Tabular sheet panels: title block, part properties and hole schedule."""

from __future__ import annotations

from reportlab.pdfgen.canvas import Canvas

from cadgen.domain.geometry import Circle

from ..base import ExportContext
from .layout import Rect
from .theme import ACCENT, FONT, FONT_BOLD, FONT_MONO, INK, LINE, MUTED, PANEL

ROW_H = 13.0


def _panel_header(c: Canvas, area: Rect, title: str) -> float:
    c.saveState()
    c.setFillColor(PANEL)
    c.rect(area.x, area.top - 15, area.w, 15, stroke=0, fill=1)
    c.setFillColor(INK)
    c.setFont(FONT_BOLD, 8)
    c.drawString(area.x + 8, area.top - 10.5, title)
    c.restoreState()
    return area.top - 15


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def draw_key_value_table(c: Canvas, area: Rect, title: str, rows: list[tuple[str, str]], row_h: float = ROW_H) -> None:
    """Striped two-column table: muted labels left, bold values right."""
    y = _panel_header(c, area, title)
    c.saveState()
    for i, (label, value) in enumerate(rows):
        row_y = y - (i + 1) * row_h
        if row_y < area.y + 2:
            break
        if i % 2:
            c.setFillColorRGB(0.985, 0.985, 0.99)
            c.rect(area.x, row_y, area.w, row_h, stroke=0, fill=1)
        c.setFillColor(MUTED)
        c.setFont(FONT, 7.5)
        c.drawString(area.x + 8, row_y + 4, label)
        c.setFillColor(INK)
        c.setFont(FONT_BOLD, 7.5)
        c.drawRightString(area.right - 8, row_y + 4, value or "—")
    c.restoreState()


class TitleBlock:
    def draw(self, c: Canvas, area: Rect, ctx: ExportContext) -> None:
        spec, order = ctx.spec, ctx.spec.order
        c.saveState()
        c.setStrokeColor(INK)
        c.setLineWidth(0.8)
        c.rect(area.x, area.y, area.w, area.h)
        c.setFillColor(ACCENT)
        c.setFont(FONT_BOLD, 13)
        c.drawString(area.x + 10, area.top - 20, spec.part_number)
        c.setFillColor(MUTED)
        c.setFont(FONT, 7.5)
        process = "BENT PART  ·  LASER CUT + PRESS BRAKE" if ctx.geometry.forming else "FLAT PLATE  ·  LASER CUT"
        subtitle = order.description or process
        c.drawString(area.x + 10, area.top - 31, _clip(subtitle, 52))
        cells = [
            ("MATERIAL", f"{spec.material.label} ({spec.material.grade})"),
            ("PCS", str(order.quantity)),
            ("FORMAT", spec.cad_format.value),
            ("DRAWING NO.", order.drawing_number or spec.part_number),
            ("REV", order.revision or "—"),
            ("DATE", ctx.generated_at.strftime("%Y-%m-%d")),
        ]
        widths = [area.w * 0.5, area.w * 0.2, area.w * 0.3]
        for i, (label, value) in enumerate(cells):
            col = i % 3
            x = area.x + sum(widths[:col])
            y = area.y + (1 - i // 3) * 24
            c.setStrokeColor(LINE)
            c.setLineWidth(0.4)
            c.rect(x, y, widths[col], 24)
            c.setFillColor(MUTED)
            c.setFont(FONT, 6)
            c.drawString(x + 5, y + 16, label)
            c.setFillColor(INK)
            c.setFont(FONT_BOLD, 7.5)
            c.drawString(x + 5, y + 5, _clip(value, 34 if col == 0 else 16))
        c.restoreState()


class PropertiesTable:
    def draw(self, c: Canvas, area: Rect, ctx: ExportContext) -> None:
        m, spec, prod = ctx.metrics, ctx.spec, ctx.production
        engraving = spec.engraving.text if spec.engraving and spec.engraving.text.strip() else "None"
        forming = ctx.geometry.forming
        if forming:
            fx, fy, fz = forming.formed_size()
            size_rows = [("Flat blank", f"{m.length:.3f} x {m.width:.3f} in"),
                         ("Formed size", f"{fx:.3f} x {fy:.3f} x {fz:.3f} in")]
        else:
            size_rows = [("Size", f"{m.length:.3f} x {m.width:.3f} in")]
        rows = [
            ("Pcs", str(spec.order.quantity)),
            *size_rows,
            ("Thickness", f"{m.thickness:.3f} in"),
            ("Weight (1 pc)", f"{m.weight_lb:.3f} lb"),
            ("Surface (1 pc)", f"{m.surface_ft2:.6f} ft²"),
            ("Cut length (1 pc)", f"{m.cut_length:.3f} in"),
            ("Pierces (1 pc)", str(m.pierces)),
            ("Holes / cutouts", f"{m.holes} / {m.cutouts}"),
            ("Bends", str(m.bends)),
            ("Engraving", _clip(engraving, 22)),
            ("Engrave length", f"{m.engraving_length:.3f} in"),
            ("Proc. time (1 pc, est.)", f"{prod.part_time_label}  ({prod.part_time_min:.3f} min)"),
            ("Total weight (all pcs)", f"{prod.total_part_weight_lb:.3f} lb"),
            ("Total runtime (est.)", prod.total_time_label),
        ]
        draw_key_value_table(c, area, "PART PROPERTIES", rows)


class HoleSchedule:
    """Multi-column hole table. Returns the holes that did not fit."""

    COLUMN_W = 150.0

    def draw(self, c: Canvas, area: Rect, holes: list[tuple[int, Circle]], title: str = "HOLE SCHEDULE") -> list[tuple[int, Circle]]:
        y = _panel_header(c, area, title)
        if not holes:
            c.setFillColor(MUTED)
            c.setFont(FONT, 7.5)
            c.drawString(area.x + 8, y - 14, "No holes.")
            return []
        rows_per_col = int((y - area.y - 4) // 10.5) - 1
        cols = max(1, int(area.w // self.COLUMN_W))
        capacity = rows_per_col * cols
        c.saveState()
        for col in range(min(cols, -(-len(holes) // rows_per_col))):
            x = area.x + 8 + col * self.COLUMN_W
            c.setFillColor(MUTED)
            c.setFont(FONT_BOLD, 6.5)
            c.drawString(x, y - 11, "ID      X        Y        DIA")
            c.setFillColor(INK)
            c.setFont(FONT_MONO, 7)
            for row, (index, hole) in enumerate(holes[col * rows_per_col:(col + 1) * rows_per_col]):
                line = f"H{index:<4}{hole.center.x:7.3f}  {hole.center.y:7.3f}  Ø{hole.diameter:.3f}"
                c.drawString(x, y - 21.5 - row * 10.5, line)
        c.restoreState()
        return holes[capacity:]
