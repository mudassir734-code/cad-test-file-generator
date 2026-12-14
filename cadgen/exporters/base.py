"""Shared exporter contracts."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from cadgen.domain.geometry import PartGeometry
from cadgen.domain.material import ProcessParameters
from cadgen.domain.metrics import PartMetrics
from cadgen.domain.nesting import NestResult
from cadgen.domain.plate import FlatPlateSpec
from cadgen.domain.production import ProductionMetrics


@dataclass(frozen=True)
class ExportContext:
    """Everything an exporter may need, computed once per generation."""

    spec: FlatPlateSpec
    geometry: PartGeometry
    metrics: PartMetrics
    process: ProcessParameters
    production: ProductionMetrics
    nest: NestResult
    generated_at: datetime

    @property
    def base_name(self) -> str:
        safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in self.spec.part_number.strip())
        return safe or "part"


@dataclass(frozen=True)
class ExportedFile:
    filename: str
    content: bytes


class Exporter(Protocol):
    def export(self, context: ExportContext) -> ExportedFile: ...
