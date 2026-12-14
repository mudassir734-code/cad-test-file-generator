"""Pcs, nesting, scrap and processing time — checked against a real TRUMPF setup plan (0.140 in, 6 pcs)."""

from __future__ import annotations

import io
import json
import sqlite3
import zipfile

import pytest

from cadgen.domain.material import Material, ProcessParameters
from cadgen.domain.metrics import PartMetrics
from cadgen.domain.nesting import RectangularNester
from cadgen.domain.order import OrderInfo, SheetSpec
from cadgen.domain.production import ProductionCalculator, format_duration
from cadgen.persistence.database import Database
from cadgen.persistence.seed import seed_reference_data

STEEL_0140 = Material(2, "Mild Steel", 0.140, 0.2836, "1.0038", "ST0I0140")
PROCESS_0140 = ProcessParameters(2, "ST014IA0-O2S0-30-2", 150.0, 0.5, 300.0, 0.02, 1, "EAA08", 6000)


def trumpf_part_metrics() -> PartMetrics:
    """Single-part values printed on the reference TRUMPF setup plan."""
    return PartMetrics(
        length=29.634, width=34.725, thickness=0.140, gross_area=0.0, net_area=396.623,
        surface_ft2=2.754328, volume=0.0, weight_lb=15.747, cut_length=222.294,
        pierces=22, holes=21, cutouts=0, bends=0, engraving_length=0.0,
    )


def test_trumpf_sheet_fits_six_parts():
    nest = RectangularNester().nest(29.634, 34.725, 6, SheetSpec())
    assert nest.parts_per_sheet == 6
    assert nest.sheets_needed == 1
    assert len(nest.placements) == 6


def test_trumpf_production_values():
    production, _ = ProductionCalculator().calculate(
        trumpf_part_metrics(), STEEL_0140, PROCESS_0140, OrderInfo(quantity=6), SheetSpec()
    )
    assert production.quantity == 6
    assert production.sheet_weight_lb == pytest.approx(285.868, abs=0.01)  # plan: 285.8680 lb
    assert production.scrap_percent == pytest.approx(66.95, abs=0.01)  # plan: 66.95 %
    assert production.total_cut_length == pytest.approx(1333.76, abs=0.01)  # plan: 1333.7622 in
    assert production.part_time_label == "00:01:40"  # plan: 00:01:40
    assert production.total_pierces == 132


def test_quantity_spills_onto_more_sheets():
    nest = RectangularNester().nest(29.634, 34.725, 13, SheetSpec())
    assert (nest.parts_per_sheet, nest.sheets_needed) == (6, 3)


def test_part_larger_than_sheet_does_not_nest():
    assert RectangularNester().nest(130, 10, 1, SheetSpec()).parts_per_sheet == 0


def test_format_duration():
    assert format_duration(609) == "00:10:09"


def test_expected_json_has_pcs_and_order_info(client, plate_request):
    plate_request["order"] = {
        "quantity": 6, "description": "DEMO-0001~R7", "drawing_number": "DEMO-0001R7",
        "revision": "R7", "order_number": "ORD-1001", "customer": "Example Manufacturing",
    }
    response = client.post("/api/plates/generate", json=plate_request)
    assert response.status_code == 200, response.text
    expected = json.loads(zipfile.ZipFile(io.BytesIO(response.content)).read("expected.json"))

    assert expected["pcs"] == 6
    assert expected["totals"]["pcs"] == 6
    assert expected["totals"]["weight_lb"] == pytest.approx(expected["weight_lb"] * 6, abs=1e-3)
    assert expected["totals"]["cut_length_in"] == pytest.approx(expected["cut_length_in"] * 6, abs=1e-3)
    assert expected["totals"]["pierces"] == expected["pierces"] * 6
    assert expected["surface_ft2"] == pytest.approx(expected["area"]["net_in2"] / 144, abs=1e-5)
    assert expected["customer"] == "Example Manufacturing" and expected["revision"] == "R7"
    assert expected["material"]["grade"] == "1.0038"
    assert expected["sheet"]["parts_per_sheet"] >= 6
    assert expected["laser_technology"]["gas"] == "Oxygen"
    assert client.get("/api/jobs").json()[0]["quantity"] == 6


def test_invalid_quantity_rejected(client, plate_request):
    plate_request["order"] = {"quantity": 0}
    assert client.post("/api/plates/preview", json=plate_request).status_code == 422


def test_plate_bigger_than_sheet_rejected(client, plate_request):
    plate_request["sheet"] = {"length": 10, "width": 6}
    response = client.post("/api/plates/preview", json=plate_request)
    assert response.status_code == 422
    assert "does not fit on the" in response.json()["issues"][0]


def test_old_database_is_upgraded(tmp_path):
    """A database created by version 1 (no grade/quantity columns) keeps working."""
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE materials (id INTEGER PRIMARY KEY, name VARCHAR(80), "
                     "thickness_in FLOAT, density_lb_per_in3 FLOAT)")
        conn.execute("INSERT INTO materials VALUES (1, 'Mild Steel', 0.125, 0.2836)")
    db = Database(f"sqlite:///{path.as_posix()}")
    db.create_schema()
    seed_reference_data(db)
    with sqlite3.connect(path) as conn:
        rows = conn.execute("SELECT id, grade, raw_material_code FROM materials ORDER BY id").fetchall()
    assert rows == [(1, "1.0038", "ST0I0125"), (2, "1.0038", "ST0I0140")]


def test_materials_include_0140(client):
    labels = [m["label"] for m in client.get("/api/materials").json()]
    assert labels == ["Mild Steel 0.125 in", "Mild Steel 0.140 in"]

