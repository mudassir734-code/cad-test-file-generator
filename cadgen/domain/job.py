"""Generation job record and the repository ports the service layer depends on."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from .material import Material, ProcessParameters


@dataclass(frozen=True)
class GenerationJob:
    id: str
    part_number: str
    quantity: int
    cad_format: str
    material_id: int
    parameters: dict
    metrics: dict
    archive_name: str
    archive_size: int
    created_at: datetime


class MaterialRepository(Protocol):
    def list(self) -> list[Material]: ...

    def get(self, material_id: int) -> Material: ...

    def get_process(self, material_id: int) -> ProcessParameters: ...


class JobRepository(Protocol):
    def add(self, job: GenerationJob) -> None: ...

    def list_recent(self, limit: int) -> list[GenerationJob]: ...

    def get(self, job_id: str) -> GenerationJob: ...

    def delete(self, job_id: str) -> None: ...


class ArchiveStore(Protocol):
    def save(self, job_id: str, content: bytes) -> None: ...

    def load(self, job_id: str) -> bytes: ...

    def delete(self, job_id: str) -> None: ...
