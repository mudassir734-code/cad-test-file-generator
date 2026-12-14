"""HTTP request/response models and their mapping to service commands."""

from __future__ import annotations

from datetime import datetime

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from cadgen.domain.formats import CadFormat
from cadgen.domain.forming import DEFAULT_K_FACTOR, BendDesign, BendSpec
from cadgen.domain.job import GenerationJob
from cadgen.domain.material import Material
from cadgen.domain.metrics import PartMetrics
from cadgen.domain.order import MAX_QUANTITY, OrderInfo, SheetSpec
from cadgen.domain.plate import EngravingSpec, HoleSpec
from cadgen.domain.production import ProductionMetrics
from cadgen.services.plate_service import PlateCommand


class HoleIn(BaseModel):
    x: float
    y: float
    diameter: float = Field(gt=0)


class EngravingIn(BaseModel):
    text: str = Field(default="", max_length=60)
    height: float = Field(default=0.375, gt=0)
    x: float
    y: float


class OrderIn(BaseModel):
    quantity: int = Field(default=1, ge=1, le=MAX_QUANTITY, description="Pcs")
    description: str = Field(default="", max_length=120)
    drawing_number: str = Field(default="", max_length=60)
    revision: str = Field(default="", max_length=20)
    order_number: str = Field(default="", max_length=60)
    customer: str = Field(default="", max_length=120)


class SheetIn(BaseModel):
    length: float = Field(default=120.0, gt=0)
    width: float = Field(default=60.0, gt=0)
    part_gap: float = Field(default=0.25, ge=0)
    edge_margin: float = Field(default=0.2, ge=0)


class BendIn(BaseModel):
    angle: float = Field(default=90.0, gt=0, lt=180, description="Bend angle, degrees (90 = right angle)")
    direction: Literal["UP", "DOWN"] = "UP"


class BendingIn(BaseModel):
    """Makes the part a bent part: flanges are outside lengths, one more flange than bends."""

    flanges: list[float] = Field(min_length=2, max_length=11, description="Outside flange lengths, in")
    bends: list[BendIn] = Field(min_length=1, max_length=10)
    inside_radius: float | None = Field(default=None, ge=0, description="Inside bend radius, in (default: thickness)")
    k_factor: float = Field(default=DEFAULT_K_FACTOR, gt=0, le=0.5)

    def to_design(self) -> BendDesign:
        return BendDesign(
            flanges=tuple(self.flanges),
            bends=tuple(BendSpec(b.angle, b.direction) for b in self.bends),
            inside_radius=self.inside_radius,
            k_factor=self.k_factor,
        )


class PlateRequest(BaseModel):
    part_number: str = Field(min_length=1, max_length=60)
    material_id: int = 1
    format: CadFormat = CadFormat.DXF
    length: float | None = Field(default=None, gt=0, description="Plate X size, in (flat plates only)")
    width: float = Field(gt=0, description="Plate Y size, in (along the bend lines for a bent part)")
    corner_radius: float = Field(default=0.0, ge=0)
    holes: list[HoleIn] = Field(default_factory=list, max_length=500)
    engraving: EngravingIn | None = None
    order: OrderIn = Field(default_factory=OrderIn)
    sheet: SheetIn = Field(default_factory=SheetIn)
    bending: BendingIn | None = Field(default=None, description="Set to make a bent part")

    @model_validator(mode="after")
    def _length_for_flat_plates(self) -> "PlateRequest":
        if self.bending is None and self.length is None:
            raise ValueError("length is required for a flat plate")
        return self

    def to_command(self) -> PlateCommand:
        return PlateCommand(
            part_number=self.part_number,
            material_id=self.material_id,
            cad_format=self.format,
            length=self.length or 0.0,
            width=self.width,
            corner_radius=self.corner_radius,
            holes=[HoleSpec(h.x, h.y, h.diameter) for h in self.holes],
            engraving=EngravingSpec(**self.engraving.model_dump()) if self.engraving else None,
            order=OrderInfo(**self.order.model_dump()),
            sheet=SheetSpec(**self.sheet.model_dump()),
            bending=self.bending.to_design() if self.bending else None,
        )


class MaterialOut(BaseModel):
    id: int
    name: str
    thickness_in: float
    density_lb_per_in3: float
    grade: str
    raw_material_code: str
    label: str

    @classmethod
    def of(cls, m: Material) -> "MaterialOut":
        return cls(id=m.id, name=m.name, thickness_in=m.thickness_in, density_lb_per_in3=m.density_lb_per_in3,
                   grade=m.grade, raw_material_code=m.raw_material_code, label=m.label)


class FormatOut(BaseModel):
    value: str
    extension: str
    description: str


class MetricsOut(BaseModel):
    length: float
    width: float
    thickness: float
    gross_area: float
    net_area: float
    surface_ft2: float
    volume: float
    weight_lb: float
    cut_length: float
    pierces: int
    holes: int
    cutouts: int
    bends: int
    engraving_length: float

    @classmethod
    def of(cls, m: PartMetrics) -> "MetricsOut":
        return cls(**m.to_dict())


class ProductionOut(BaseModel):
    quantity: int
    part_time_s: float
    part_time_min: float
    part_time: str
    total_time_s: float
    total_time: str
    total_cut_length: float
    total_pierces: int
    total_engraving_length: float
    total_part_weight_lb: float
    sheet_length: float
    sheet_width: float
    sheet_thickness: float
    sheet_weight_lb: float
    parts_per_sheet: int
    sheets_needed: int
    material_weight_lb: float
    scrap_percent: float
    min_blank_length: float
    min_blank_width: float

    @classmethod
    def of(cls, p: ProductionMetrics) -> "ProductionOut":
        return cls(**p.to_dict())


class PreviewOut(BaseModel):
    metrics: MetricsOut
    production: ProductionOut
    geometry: dict
    nest: dict


class JobOut(BaseModel):
    id: str
    part_number: str
    quantity: int
    format: str
    material_id: int
    parameters: dict
    metrics: dict
    archive_name: str
    archive_size: int
    created_at: datetime

    @classmethod
    def of(cls, job: GenerationJob) -> "JobOut":
        return cls(
            id=job.id, part_number=job.part_number, quantity=job.quantity, format=job.cad_format, material_id=job.material_id,
            parameters=job.parameters, metrics=job.metrics, archive_name=job.archive_name,
            archive_size=job.archive_size, created_at=job.created_at,
        )
