"""Bundles the CAD file, PDF drawing and expected.json into one ZIP."""

from __future__ import annotations

import io
import zipfile

from cadgen.exporters import ExportContext, ExportedFile, Exporter, SolidBuilder, cad_exporter_for
from cadgen.exporters.expected_json import ExpectedJsonExporter
from cadgen.exporters.pdf import PdfDrawingExporter


class PackageBuilder:
    def __init__(self, solid_builder: SolidBuilder, pdf_exporter: PdfDrawingExporter):
        self._solid_builder = solid_builder
        self._pdf_exporter = pdf_exporter

    def build(self, context: ExportContext) -> tuple[str, bytes]:
        cad_exporter: Exporter = cad_exporter_for(context.spec.cad_format, self._solid_builder)
        cad_file = cad_exporter.export(context)
        files: list[ExportedFile] = [
            cad_file,
            self._pdf_exporter.export(context),
            ExpectedJsonExporter(cad_file.filename).export(context),
        ]
        archive_name = f"{context.base_name}_{context.spec.cad_format.value}.zip"
        return archive_name, self._zip(files)

    @staticmethod
    def _zip(files: list[ExportedFile]) -> bytes:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for file in files:
                archive.writestr(file.filename, file.content)
        return buffer.getvalue()
