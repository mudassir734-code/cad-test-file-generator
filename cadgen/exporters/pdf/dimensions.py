"""Drafting primitives: dimension lines, arrows, leaders, view captions."""

from __future__ import annotations

import math

from reportlab.pdfgen.canvas import Canvas

from .theme import FONT, FONT_BOLD, INK, MUTED, THIN_WIDTH

ARROW_LEN = 5.0
ARROW_HALF = 1.6
EXT_GAP = 2.0
EXT_OVERSHOOT = 3.0
TEXT_SIZE = 7.5


def arrow(c: Canvas, tip_x: float, tip_y: float, angle: float) -> None:
    """Filled arrowhead whose tip is at (tip_x, tip_y), pointing along ``angle`` (radians)."""
    bx, by = tip_x - ARROW_LEN * math.cos(angle), tip_y - ARROW_LEN * math.sin(angle)
    nx, ny = -math.sin(angle) * ARROW_HALF, math.cos(angle) * ARROW_HALF
    path = c.beginPath()
    path.moveTo(tip_x, tip_y)
    path.lineTo(bx + nx, by + ny)
    path.lineTo(bx - nx, by - ny)
    path.close()
    c.drawPath(path, stroke=0, fill=1)


def horizontal_dimension(c: Canvas, x1: float, x2: float, feature_y: float, dim_y: float, label: str) -> None:
    c.saveState()
    c.setStrokeColor(INK)
    c.setFillColor(INK)
    c.setLineWidth(THIN_WIDTH)
    direction = 1 if dim_y > feature_y else -1
    for x in (x1, x2):
        c.line(x, feature_y + direction * EXT_GAP, x, dim_y + direction * EXT_OVERSHOOT)
    c.line(x1, dim_y, x2, dim_y)
    arrow(c, x1, dim_y, math.pi)
    arrow(c, x2, dim_y, 0.0)
    _label(c, (x1 + x2) / 2, dim_y + 2.5, label)
    c.restoreState()


def vertical_dimension(c: Canvas, y1: float, y2: float, feature_x: float, dim_x: float, label: str) -> None:
    c.saveState()
    c.setStrokeColor(INK)
    c.setFillColor(INK)
    c.setLineWidth(THIN_WIDTH)
    direction = 1 if dim_x > feature_x else -1
    for y in (y1, y2):
        c.line(feature_x + direction * EXT_GAP, y, dim_x + direction * EXT_OVERSHOOT, y)
    c.line(dim_x, y1, dim_x, y2)
    arrow(c, dim_x, y1, -math.pi / 2)
    arrow(c, dim_x, y2, math.pi / 2)
    c.translate(dim_x - 2.5, (y1 + y2) / 2)
    c.rotate(90)
    _label(c, 0, 0, label)
    c.restoreState()


def leader(c: Canvas, tip_x: float, tip_y: float, text_x: float, text_y: float, label: str) -> None:
    c.saveState()
    c.setStrokeColor(INK)
    c.setFillColor(INK)
    c.setLineWidth(THIN_WIDTH)
    angle = math.atan2(tip_y - text_y, tip_x - text_x)
    c.line(text_x, text_y, tip_x, tip_y)
    arrow(c, tip_x, tip_y, angle)
    shelf = 6.0 if text_x >= tip_x else -6.0
    c.line(text_x, text_y, text_x + shelf, text_y)
    c.setFont(FONT, TEXT_SIZE)
    if shelf > 0:
        c.drawString(text_x + shelf + 2, text_y - 2.5, label)
    else:
        c.drawRightString(text_x + shelf - 2, text_y - 2.5, label)
    c.restoreState()


def view_caption(c: Canvas, x: float, y: float, title: str, subtitle: str = "") -> None:
    c.saveState()
    c.setFillColor(INK)
    c.setFont(FONT_BOLD, 8)
    c.drawString(x, y, title)
    if subtitle:
        c.setFillColor(MUTED)
        c.setFont(FONT, 7)
        c.drawString(x + c.stringWidth(title, FONT_BOLD, 8) + 6, y, subtitle)
    c.restoreState()


def _label(c: Canvas, cx: float, y: float, text: str) -> None:
    c.setFont(FONT, TEXT_SIZE)
    width = c.stringWidth(text, FONT, TEXT_SIZE)
    c.setFillColorRGB(1, 1, 1)
    c.rect(cx - width / 2 - 1.5, y - 1.5, width + 3, TEXT_SIZE + 1, stroke=0, fill=1)
    c.setFillColor(INK)
    c.drawCentredString(cx, y, text)
