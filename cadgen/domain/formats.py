"""Supported CAD output formats."""

from __future__ import annotations

from enum import Enum


class CadFormat(str, Enum):
    DXF = "DXF"
    STEP = "STEP"
    STP = "STP"

    @property
    def extension(self) -> str:
        return self.value.lower()

    @property
    def is_solid(self) -> bool:
        """True for 3D B-rep formats (STEP/STP are the same AP214 file)."""
        return self in (CadFormat.STEP, CadFormat.STP)

    @property
    def description(self) -> str:
        return {
            CadFormat.DXF: "2D flat pattern (AutoCAD R2007)",
            CadFormat.STEP: "3D solid (ISO 10303 AP214)",
            CadFormat.STP: "3D solid (ISO 10303 AP214, .stp extension)",
        }[self]
