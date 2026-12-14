"""Database tables."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class MaterialRecord(Base):
    __tablename__ = "materials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    thickness_in: Mapped[float] = mapped_column(Float)
    density_lb_per_in3: Mapped[float] = mapped_column(Float)
    grade: Mapped[str] = mapped_column(String(40), default="1.0038")
    raw_material_code: Mapped[str] = mapped_column(String(40), default="")


class ProcessParametersRecord(Base):
    """Laser technology per material (one row per material/thickness)."""

    __tablename__ = "process_parameters"

    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id"), primary_key=True)
    technology_table: Mapped[str] = mapped_column(String(60))
    cut_speed_in_per_min: Mapped[float] = mapped_column(Float)
    pierce_time_s: Mapped[float] = mapped_column(Float)
    engrave_speed_in_per_min: Mapped[float] = mapped_column(Float)
    kerf_in: Mapped[float] = mapped_column(Float)
    gas_type: Mapped[int] = mapped_column(Integer)
    nozzle: Mapped[str] = mapped_column(String(20))
    max_laser_power_w: Mapped[int] = mapped_column(Integer)


class GenerationJobRecord(Base):
    __tablename__ = "generation_jobs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    part_number: Mapped[str] = mapped_column(String(120), index=True)
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    cad_format: Mapped[str] = mapped_column(String(8))
    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id"))
    parameters: Mapped[dict] = mapped_column(JSON)
    metrics: Mapped[dict] = mapped_column(JSON)
    archive_name: Mapped[str] = mapped_column(String(200))
    archive_size: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, index=True)
