"""Use cases for flat plates: live preview, generate package, browse history."""

from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime

from cadgen.domain.formats import CadFormat
from cadgen.domain.geometry import PartGeometry
from cadgen.domain.job import ArchiveStore, GenerationJob, JobRepository, MaterialRepository
from cadgen.domain.material import ProcessParameters
from cadgen.domain.metrics import MetricsCalculator, PartMetrics
from cadgen.domain.nesting import NestResult
from cadgen.domain.order import OrderInfo, SheetSpec
from cadgen.domain.forming import BendDesign
from cadgen.domain.plate import BentShape, EngravingSpec, FlatPlateSpec, HoleSpec, PlateShape, RectangleShape
from cadgen.domain.production import ProductionCalculator, ProductionMetrics
from cadgen.exporters import ExportContext

from .geometry_builder import PlateGeometryBuilder
from .package_builder import PackageBuilder
from .preview import build_nest_preview, build_preview


@dataclass(frozen=True)
class PlateCommand:
    """Plain input from any delivery mechanism (HTTP, CLI, tests)."""

    part_number: str
    material_id: int
    cad_format: CadFormat
    length: float  # flat plate only; a bent part's blank length comes from its flanges
    width: float
    corner_radius: float = 0.0  # flat plate only
    holes: list[HoleSpec] = field(default_factory=list)
    bending: BendDesign | None = None  # set for a bent part
    engraving: EngravingSpec | None = None
    order: OrderInfo = field(default_factory=OrderInfo)
    sheet: SheetSpec = field(default_factory=SheetSpec)


@dataclass(frozen=True)
class PreviewResult:
    metrics: PartMetrics
    production: ProductionMetrics
    geometry: dict
    nest: dict


@dataclass(frozen=True)
class GenerationResult:
    job: GenerationJob
    archive: bytes


@dataclass(frozen=True)
class _Evaluation:
    spec: FlatPlateSpec
    geometry: PartGeometry
    metrics: PartMetrics
    process: ProcessParameters
    production: ProductionMetrics
    nest: NestResult


class PlateService:
    def __init__(
        self,
        materials: MaterialRepository,
        jobs: JobRepository,
        archives: ArchiveStore,
        geometry_builder: PlateGeometryBuilder,
        metrics_calculator: MetricsCalculator,
        production_calculator: ProductionCalculator,
        package_builder: PackageBuilder,
    ):
        self._materials = materials
        self._jobs = jobs
        self._archives = archives
        self._geometry_builder = geometry_builder
        self._metrics = metrics_calculator
        self._production = production_calculator
        self._packages = package_builder

    def preview(self, command: PlateCommand) -> PreviewResult:
        e = self._evaluate(command)
        return PreviewResult(e.metrics, e.production, build_preview(e.geometry), build_nest_preview(e.nest, e.spec.sheet))

    def generate(self, command: PlateCommand) -> GenerationResult:
        e = self._evaluate(command)
        context = ExportContext(
            spec=e.spec, geometry=e.geometry, metrics=e.metrics, process=e.process,
            production=e.production, nest=e.nest, generated_at=datetime.now(),
        )
        archive_name, archive = self._packages.build(context)

        job = GenerationJob(
            id=uuid.uuid4().hex,
            part_number=e.spec.part_number,
            quantity=e.spec.order.quantity,
            cad_format=e.spec.cad_format.value,
            material_id=e.spec.material.id,
            parameters=self._parameters(command),
            metrics={**e.metrics.to_dict(), "production": e.production.to_dict()},
            archive_name=archive_name,
            archive_size=len(archive),
            created_at=context.generated_at,
        )
        self._archives.save(job.id, archive)
        self._jobs.add(job)
        return GenerationResult(job, archive)

    def history(self, limit: int) -> list[GenerationJob]:
        return self._jobs.list_recent(limit)

    def get_job(self, job_id: str) -> GenerationJob:
        return self._jobs.get(job_id)

    def download(self, job_id: str) -> tuple[GenerationJob, bytes]:
        job = self._jobs.get(job_id)
        return job, self._archives.load(job_id)

    def delete(self, job_id: str) -> None:
        self._jobs.delete(job_id)
        self._archives.delete(job_id)

    def _evaluate(self, command: PlateCommand) -> _Evaluation:
        spec = self._to_spec(command)
        geometry = self._geometry_builder.build(spec)
        metrics = self._metrics.calculate(geometry, spec.material)
        process = self._materials.get_process(spec.material.id)
        production, nest = self._production.calculate(metrics, spec.material, process, spec.order, spec.sheet)
        return _Evaluation(spec, geometry, metrics, process, production, nest)

    def _to_spec(self, command: PlateCommand) -> FlatPlateSpec:
        return FlatPlateSpec(
            part_number=command.part_number.strip(),
            material=self._materials.get(command.material_id),
            cad_format=command.cad_format,
            shape=self._shape(command),
            engraving=command.engraving if command.engraving and command.engraving.text.strip() else None,
            order=command.order,
            sheet=command.sheet,
        )

    @staticmethod
    def _shape(command: PlateCommand) -> PlateShape:
        holes = tuple(command.holes)
        if command.bending is not None:
            return BentShape(command.width, command.bending, holes)
        return RectangleShape(command.length, command.width, command.corner_radius, holes)

    @staticmethod
    def _parameters(command: PlateCommand) -> dict:
        data = asdict(command)
        data["cad_format"] = command.cad_format.value
        return data
