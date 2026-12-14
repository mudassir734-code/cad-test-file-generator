"""Generation history stored in the database."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import Response

from cadgen.api.dependencies import get_plate_service
from cadgen.api.responses import zip_response
from cadgen.api.schemas import JobOut
from cadgen.services.plate_service import PlateService

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.get("", response_model=list[JobOut])
def list_jobs(
    limit: int = Query(default=50, ge=1, le=500), service: PlateService = Depends(get_plate_service)
) -> list[JobOut]:
    return [JobOut.of(job) for job in service.history(limit)]


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: str, service: PlateService = Depends(get_plate_service)) -> JobOut:
    return JobOut.of(service.get_job(job_id))


@router.get("/{job_id}/download", response_class=Response)
def download_job(job_id: str, service: PlateService = Depends(get_plate_service)) -> Response:
    job, archive = service.download(job_id)
    return zip_response(job.archive_name, archive, job.id)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(job_id: str, service: PlateService = Depends(get_plate_service)) -> Response:
    service.delete(job_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
