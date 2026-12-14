"""3D STEP / STP writer (AP214, inches)."""

from __future__ import annotations

import tempfile
import threading
from pathlib import Path

from OCP.IFSelect import IFSelect_RetDone
from OCP.Interface import Interface_Static
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer

from .base import ExportContext, ExportedFile
from .solid_builder import SolidBuilder

# OCC's Interface_Static settings are process-global, so serialise writers.
_WRITER_LOCK = threading.Lock()


class StepExporter:
    """Writes the plate solid. ``extension`` is ``step`` or ``stp``; the content is identical."""

    def __init__(self, solid_builder: SolidBuilder, extension: str = "step"):
        self._solid_builder = solid_builder
        self._extension = extension

    def export(self, context: ExportContext) -> ExportedFile:
        solid = self._solid_builder.build(context.geometry)

        with _WRITER_LOCK, tempfile.TemporaryDirectory() as tmp:
            writer = STEPControl_Writer()
            # Model coordinates are inches: tell OCC so no mm conversion happens.
            Interface_Static.SetCVal_s("xstep.cascade.unit", "INCH")
            Interface_Static.SetCVal_s("write.step.unit", "INCH")
            Interface_Static.SetCVal_s("write.step.schema", "AP214IS")
            Interface_Static.SetCVal_s("write.step.product.name", context.spec.part_number)
            writer.Transfer(solid.val().wrapped, STEPControl_AsIs)

            path = Path(tmp) / f"{context.base_name}.{self._extension}"
            if writer.Write(str(path)) != IFSelect_RetDone:
                raise RuntimeError("OpenCascade failed to write the STEP file.")
            content = path.read_bytes()
        return ExportedFile(path.name, content)
