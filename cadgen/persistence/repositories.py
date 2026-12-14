"""SQLAlchemy implementations of the domain repository ports."""

from __future__ import annotations

from sqlalchemy import select

from cadgen.domain.errors import NotFoundError
from cadgen.domain.job import GenerationJob
from cadgen.domain.material import Material, ProcessParameters

from .database import Database
from .models import GenerationJobRecord, MaterialRecord, ProcessParametersRecord


def _to_material(record: MaterialRecord) -> Material:
    return Material(
        id=record.id,
        name=record.name,
        thickness_in=record.thickness_in,
        density_lb_per_in3=record.density_lb_per_in3,
        grade=record.grade or "",
        raw_material_code=record.raw_material_code or "",
    )


def _to_process(record: ProcessParametersRecord) -> ProcessParameters:
    return ProcessParameters(
        material_id=record.material_id,
        technology_table=record.technology_table,
        cut_speed_in_per_min=record.cut_speed_in_per_min,
        pierce_time_s=record.pierce_time_s,
        engrave_speed_in_per_min=record.engrave_speed_in_per_min,
        kerf_in=record.kerf_in,
        gas_type=record.gas_type,
        nozzle=record.nozzle,
        max_laser_power_w=record.max_laser_power_w,
    )


def _to_job(record: GenerationJobRecord) -> GenerationJob:
    return GenerationJob(
        id=record.id,
        part_number=record.part_number,
        quantity=record.quantity or 1,
        cad_format=record.cad_format,
        material_id=record.material_id,
        parameters=record.parameters,
        metrics=record.metrics,
        archive_name=record.archive_name,
        archive_size=record.archive_size,
        created_at=record.created_at,
    )


class SqlMaterialRepository:
    def __init__(self, db: Database):
        self._db = db

    def list(self) -> list[Material]:
        with self._db.session() as s:
            return [_to_material(r) for r in s.scalars(select(MaterialRecord).order_by(MaterialRecord.id))]

    def get(self, material_id: int) -> Material:
        with self._db.session() as s:
            record = s.get(MaterialRecord, material_id)
            if record is None:
                raise NotFoundError(f"Material {material_id} not found.")
            return _to_material(record)

    def get_process(self, material_id: int) -> ProcessParameters:
        with self._db.session() as s:
            record = s.get(ProcessParametersRecord, material_id)
            if record is None:
                raise NotFoundError(f"No laser process parameters for material {material_id}.")
            return _to_process(record)


class SqlJobRepository:
    def __init__(self, db: Database):
        self._db = db

    def add(self, job: GenerationJob) -> None:
        with self._db.session() as s:
            s.add(GenerationJobRecord(**job.__dict__))

    def list_recent(self, limit: int) -> list[GenerationJob]:
        query = select(GenerationJobRecord).order_by(GenerationJobRecord.created_at.desc()).limit(limit)
        with self._db.session() as s:
            return [_to_job(r) for r in s.scalars(query)]

    def get(self, job_id: str) -> GenerationJob:
        with self._db.session() as s:
            record = s.get(GenerationJobRecord, job_id)
            if record is None:
                raise NotFoundError(f"Job {job_id} not found.")
            return _to_job(record)

    def delete(self, job_id: str) -> None:
        with self._db.session() as s:
            record = s.get(GenerationJobRecord, job_id)
            if record is None:
                raise NotFoundError(f"Job {job_id} not found.")
            s.delete(record)
