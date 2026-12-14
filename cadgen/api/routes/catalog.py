"""Reference data: materials and output formats."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from cadgen.api.dependencies import get_materials
from cadgen.api.schemas import FormatOut, MaterialOut
from cadgen.domain.formats import CadFormat
from cadgen.persistence.repositories import SqlMaterialRepository

router = APIRouter(prefix="/api", tags=["catalog"])


@router.get("/materials", response_model=list[MaterialOut])
def list_materials(materials: SqlMaterialRepository = Depends(get_materials)) -> list[MaterialOut]:
    return [MaterialOut.of(m) for m in materials.list()]


@router.get("/formats", response_model=list[FormatOut])
def list_formats() -> list[FormatOut]:
    return [FormatOut(value=f.value, extension=f.extension, description=f.description) for f in CadFormat]
