"""Page regions for the drawing sheet (points, origin bottom-left)."""

from __future__ import annotations

from dataclasses import dataclass

from .theme import MARGIN, PAGE_SIZE


@dataclass(frozen=True)
class Rect:
    x: float
    y: float
    w: float
    h: float

    @property
    def top(self) -> float:
        return self.y + self.h

    @property
    def right(self) -> float:
        return self.x + self.w

    def inset(self, d: float) -> "Rect":
        return Rect(self.x + d, self.y + d, self.w - 2 * d, self.h - 2 * d)


PAGE_W, PAGE_H = PAGE_SIZE
FRAME = Rect(MARGIN, MARGIN, PAGE_W - 2 * MARGIN, PAGE_H - 2 * MARGIN)

_SPLIT_X = 488.0
_BOTTOM_H = 92.0
_EDGE_H = 46.0

TITLE_BLOCK = Rect(_SPLIT_X, FRAME.y, FRAME.right - _SPLIT_X, _BOTTOM_H)
HOLE_SCHEDULE = Rect(FRAME.x, FRAME.y, _SPLIT_X - FRAME.x, _BOTTOM_H)
EDGE_VIEW = Rect(FRAME.x, HOLE_SCHEDULE.top, _SPLIT_X - FRAME.x, _EDGE_H)
TOP_VIEW = Rect(FRAME.x, EDGE_VIEW.top, _SPLIT_X - FRAME.x, FRAME.top - EDGE_VIEW.top)
ISO_VIEW = Rect(_SPLIT_X, FRAME.top - 250.0, FRAME.right - _SPLIT_X, 250.0)
PROPERTIES = Rect(_SPLIT_X, TITLE_BLOCK.top, FRAME.right - _SPLIT_X, ISO_VIEW.y - TITLE_BLOCK.top)

# ── Setup plan page ─────────────────────────────────────────────
_HEADER_H = 30.0
_INFO_H = 186.0
_TECH_H = 74.0
_HALF_X = FRAME.x + FRAME.w / 2

SETUP_HEADER = Rect(FRAME.x, FRAME.top - _HEADER_H, FRAME.w, _HEADER_H)
SETUP_ORDER = Rect(FRAME.x, SETUP_HEADER.y - _INFO_H, _HALF_X - FRAME.x, _INFO_H)
SETUP_PRODUCTION = Rect(_HALF_X, SETUP_HEADER.y - _INFO_H, FRAME.right - _HALF_X, _INFO_H)
SETUP_TECHNOLOGY = Rect(FRAME.x, FRAME.y, FRAME.w, _TECH_H)
SETUP_NEST = Rect(FRAME.x, SETUP_TECHNOLOGY.top, FRAME.w, SETUP_ORDER.y - SETUP_TECHNOLOGY.top)
