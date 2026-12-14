"""Visual constants shared by every PDF drawing component."""

from __future__ import annotations

from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter

PAGE_SIZE = landscape(letter)  # 792 x 612 pt
MARGIN = 24.0

INK = colors.HexColor("#111827")
MUTED = colors.HexColor("#6B7280")
LINE = colors.HexColor("#9CA3AF")
ACCENT = colors.HexColor("#1D4ED8")
ENGRAVE = colors.HexColor("#DC2626")
PANEL = colors.HexColor("#F3F4F6")

FONT = "Helvetica"
FONT_BOLD = "Helvetica-Bold"
FONT_MONO = "Courier"

OUTLINE_WIDTH = 1.1
THIN_WIDTH = 0.35
