"""FastAPI dependency providers backed by the application container."""

from __future__ import annotations

from fastapi import Request

from cadgen.container import Container
from cadgen.persistence.repositories import SqlMaterialRepository
from cadgen.services.plate_service import PlateService


def get_container(request: Request) -> Container:
    return request.app.state.container


def get_plate_service(request: Request) -> PlateService:
    return get_container(request).plate_service


def get_materials(request: Request) -> SqlMaterialRepository:
    return get_container(request).materials
