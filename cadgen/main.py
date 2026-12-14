"""FastAPI application factory."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from cadgen.api.errors import register_error_handlers
from cadgen.api.routes import ROUTERS
from cadgen.config import Settings, get_settings
from cadgen.container import build_container


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title=settings.app_name, version=settings.version)
    app.state.container = build_container(settings)

    register_error_handlers(app)
    for router in ROUTERS:
        app.include_router(router)

    @app.get("/api/health", tags=["system"])
    def health() -> dict:
        return {"status": "ok", "version": settings.version}

    app.mount("/static", StaticFiles(directory=settings.static_dir), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(settings.static_dir / "index.html")

    return app
