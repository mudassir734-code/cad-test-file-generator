"""File writers. Each exporter turns an ExportContext into one ExportedFile."""

from cadgen.domain.formats import CadFormat

from .base import ExportContext, ExportedFile, Exporter
from .dxf_exporter import DxfExporter
from .solid_builder import SolidBuilder
from .step_exporter import StepExporter


def cad_exporter_for(cad_format: CadFormat, solid_builder: SolidBuilder) -> Exporter:
    """Factory: picks the CAD writer for the requested format."""
    if cad_format is CadFormat.DXF:
        return DxfExporter()
    return StepExporter(solid_builder, extension=cad_format.extension)


__all__ = ["ExportContext", "ExportedFile", "Exporter", "cad_exporter_for", "SolidBuilder"]
