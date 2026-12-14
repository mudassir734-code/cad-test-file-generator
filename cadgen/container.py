"""Composition root: the only place that wires concrete classes together."""

from __future__ import annotations

from dataclasses import dataclass

from cadgen.config import Settings
from cadgen.domain.metrics import MetricsCalculator
from cadgen.domain.plate import FlatPlateValidator, GeometryValidator
from cadgen.domain.production import ProductionCalculator
from cadgen.exporters import SolidBuilder
from cadgen.exporters.pdf import IsometricRenderer, PdfDrawingExporter
from cadgen.persistence.archive_store import FileArchiveStore
from cadgen.persistence.database import Database
from cadgen.persistence.repositories import SqlJobRepository, SqlMaterialRepository
from cadgen.persistence.seed import seed_reference_data
from cadgen.services.engraving import EngravingRenderer
from cadgen.services.geometry_builder import PlateGeometryBuilder
from cadgen.services.package_builder import PackageBuilder
from cadgen.services.plate_service import PlateService


@dataclass(frozen=True)
class Container:
    settings: Settings
    database: Database
    materials: SqlMaterialRepository
    plate_service: PlateService


def build_container(settings: Settings) -> Container:
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    database = Database(settings.database_url)
    database.create_schema()
    seed_reference_data(database)

    materials = SqlMaterialRepository(database)
    solid_builder = SolidBuilder()
    plate_service = PlateService(
        materials=materials,
        jobs=SqlJobRepository(database),
        archives=FileArchiveStore(settings.output_dir / "archives"),
        geometry_builder=PlateGeometryBuilder(
            EngravingRenderer(settings.engraving_font), FlatPlateValidator(), GeometryValidator()
        ),
        metrics_calculator=MetricsCalculator(),
        production_calculator=ProductionCalculator(),
        package_builder=PackageBuilder(solid_builder, PdfDrawingExporter(IsometricRenderer(solid_builder))),
    )
    return Container(settings, database, materials, plate_service)
