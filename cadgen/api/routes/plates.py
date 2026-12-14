"""Flat plate endpoints: live preview and package generation."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import Response

from cadgen.api.dependencies import get_plate_service
from cadgen.api.responses import zip_response
from cadgen.api.schemas import MetricsOut, PlateRequest, PreviewOut, ProductionOut
from cadgen.services.plate_service import PlateService

router = APIRouter(prefix="/api/plates", tags=["plates"])


@router.post("/preview", response_model=PreviewOut)
def preview(request: PlateRequest, service: PlateService = Depends(get_plate_service)) -> PreviewOut:
    result = service.preview(request.to_command())
    return PreviewOut(
        metrics=MetricsOut.of(result.metrics),
        production=ProductionOut.of(result.production),
        geometry=result.geometry,
        nest=result.nest,
    )


@router.post("/generate", response_class=Response, responses={200: {"content": {"application/zip": {}}}})
def generate(request: PlateRequest, service: PlateService = Depends(get_plate_service)) -> Response:
    result = service.generate(request.to_command())
    return zip_response(result.job.archive_name, result.archive, result.job.id)
