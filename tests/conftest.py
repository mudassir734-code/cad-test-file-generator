from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from cadgen.config import Settings
from cadgen.domain.formats import CadFormat
from cadgen.domain.material import Material
from cadgen.domain.plate import EngravingSpec, FlatPlateSpec, HoleSpec, RectangleShape
from cadgen.main import create_app

MILD_STEEL = Material(id=1, name="Mild Steel", thickness_in=0.125, density_lb_per_in3=0.2836)


@pytest.fixture
def plate_spec() -> FlatPlateSpec:
    return FlatPlateSpec(
        part_number="PL-TEST",
        material=MILD_STEEL,
        cad_format=CadFormat.DXF,
        shape=RectangleShape(
            length=12.0,
            width=8.0,
            corner_radius=0.5,
            holes=(HoleSpec(1, 1, 0.5), HoleSpec(11, 1, 0.5), HoleSpec(1, 7, 0.5), HoleSpec(11, 7, 0.5),
                   HoleSpec(6, 4.5, 1.5)),
        ),
        engraving=EngravingSpec("PL-TEST", 0.375, 6, 1.75),
    )


@pytest.fixture
def plate_request() -> dict:
    return {
        "part_number": "PL-API",
        "material_id": 1,
        "format": "DXF",
        "length": 12,
        "width": 8,
        "corner_radius": 0.5,
        "holes": [{"x": 1, "y": 1, "diameter": 0.5}, {"x": 11, "y": 7, "diameter": 0.5}],
        "engraving": {"text": "PL-API", "height": 0.375, "x": 6, "y": 4},
    }


@pytest.fixture
def client(tmp_path) -> TestClient:
    settings = Settings(output_dir=tmp_path, database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    with TestClient(create_app(settings)) as test_client:
        yield test_client
