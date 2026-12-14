"""Composes the PDF drawing sheet from its view and panel components."""

from __future__ import annotations

import io

from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from ..base import ExportContext, ExportedFile
from . import dimensions as dim
from .layout import EDGE_VIEW, FRAME, HOLE_SCHEDULE, ISO_VIEW, PROPERTIES, TITLE_BLOCK, TOP_VIEW, Rect
from .panels import HoleSchedule, PropertiesTable, TitleBlock
from .setup_plan import SetupPlanPage
from .theme import INK, LINE, PAGE_SIZE
from .view_2d import EdgeViewRenderer, TopViewRenderer
from .view_3d import IsometricRenderer


class PdfDrawingExporter:
    def __init__(self, isometric: IsometricRenderer):
        self._isometric = isometric
        self._top_view = TopViewRenderer()
        self._edge_view = EdgeViewRenderer()
        self._title_block = TitleBlock()
        self._properties = PropertiesTable()
        self._hole_schedule = HoleSchedule()
        self._setup_plan = SetupPlanPage()

    def export(self, context: ExportContext) -> ExportedFile:
        buffer = io.BytesIO()
        c = Canvas(buffer, pagesize=PAGE_SIZE)
        c.setTitle(f"{context.spec.part_number} drawing")
        c.setAuthor("CAD Generator")
        c.setSubject(context.spec.material.label)

        remaining = self._draw_main_sheet(c, context)
        c.showPage()
        self._frame(c, [])
        self._setup_plan.draw(c, context)
        while remaining:
            c.showPage()
            remaining = self._draw_continuation(c, remaining)

        c.save()
        return ExportedFile(f"{context.base_name}.pdf", buffer.getvalue())

    def _draw_main_sheet(self, c: Canvas, ctx: ExportContext):
        self._frame(c, [TOP_VIEW, EDGE_VIEW, HOLE_SCHEDULE, ISO_VIEW, PROPERTIES, TITLE_BLOCK])
        transform = self._top_view.draw(c, ctx.geometry, TOP_VIEW)
        self._edge_view.draw(c, ctx.geometry, EDGE_VIEW, transform)
        self._draw_isometric(c, ctx)
        self._properties.draw(c, PROPERTIES, ctx)
        self._title_block.draw(c, TITLE_BLOCK, ctx)
        return self._hole_schedule.draw(c, HOLE_SCHEDULE, list(enumerate(ctx.geometry.holes, start=1)))

    def _draw_continuation(self, c: Canvas, holes):
        self._frame(c, [])
        return self._hole_schedule.draw(c, FRAME, holes, title="HOLE SCHEDULE (CONTINUED)")

    def _draw_isometric(self, c: Canvas, ctx: ExportContext) -> None:
        dim.view_caption(c, ISO_VIEW.x + 10, ISO_VIEW.top - 14, "ISOMETRIC VIEW", "3D")
        image = ImageReader(io.BytesIO(self._isometric.render_png(ctx.geometry)))
        area = ISO_VIEW.inset(8)
        c.drawImage(image, area.x, area.y, area.w, area.h - 12, preserveAspectRatio=True, anchor="c", mask="auto")

    @staticmethod
    def _frame(c: Canvas, regions: list[Rect]) -> None:
        c.saveState()
        c.setStrokeColor(LINE)
        c.setLineWidth(0.5)
        for r in regions:
            c.rect(r.x, r.y, r.w, r.h)
        c.setStrokeColor(INK)
        c.setLineWidth(1.2)
        c.rect(FRAME.x, FRAME.y, FRAME.w, FRAME.h)
        c.restoreState()
