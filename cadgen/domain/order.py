"""Order and raw-sheet information that travels with a part."""

from __future__ import annotations

from dataclasses import dataclass

MAX_QUANTITY = 10_000


@dataclass(frozen=True)
class OrderInfo:
    quantity: int = 1  # "Pcs" on the setup plan
    description: str = ""  # "Part des."
    drawing_number: str = ""
    revision: str = ""  # "Version"
    order_number: str = ""
    customer: str = ""


@dataclass(frozen=True)
class SheetSpec:
    """Raw sheet the parts are nested on (TRUMPF standard 120 x 60 in by default)."""

    length: float = 120.0
    width: float = 60.0
    part_gap: float = 0.25  # web between neighbouring parts
    edge_margin: float = 0.2  # trim kept along the sheet edges
