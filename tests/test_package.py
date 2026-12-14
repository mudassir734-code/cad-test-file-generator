"""End-to-end: API → ZIP → files that CAD tools can read back."""

from __future__ import annotations

import io
import json
import math
import tempfile
import zipfile
from pathlib import Path

import cadquery as cq
import ezdxf
import pytest
from ezdxf import path as dxf_path
from OCP.Interface import Interface_Static
from OCP.STEPControl import STEPControl_Reader


def polyline_length(entity) -> float:
    points = list(dxf_path.make_path(entity).flattening(1e-5))
    return sum(a.distance(b) for a, b in zip(points, points[1:]))


def generate(client, request: dict, fmt: str) -> zipfile.ZipFile:
    response = client.post("/api/plates/generate", json={**request, "format": fmt})
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/zip"
    assert response.headers["x-job-id"]
    return zipfile.ZipFile(io.BytesIO(response.content))


@pytest.mark.parametrize("fmt, ext", [("DXF", "dxf"), ("STEP", "step"), ("STP", "stp")])
def test_zip_contents(client, plate_request, fmt, ext):
    archive = generate(client, plate_request, fmt)
    assert sorted(archive.namelist()) == sorted([f"PL-API.{ext}", "PL-API.pdf", "expected.json"])
    assert archive.read("PL-API.pdf").startswith(b"%PDF")
    expected = json.loads(archive.read("expected.json"))
    assert expected["cad_file"] == {"format": fmt, "filename": f"PL-API.{ext}"}
    assert expected["units"] == "in"
    assert expected["material"]["density_lb_per_in3"] == 0.2836


def test_dxf_matches_expected_json(client, plate_request):
    archive = generate(client, plate_request, "DXF")
    expected = json.loads(archive.read("expected.json"))
    doc = ezdxf.read(io.StringIO(archive.read("PL-API.dxf").decode("utf-8")))
    msp = doc.modelspace()

    assert doc.units == ezdxf.units.IN
    circles = msp.query("CIRCLE[layer=='CutCurves']")
    outlines = msp.query("LWPOLYLINE[layer=='CutCurves']")
    assert len(circles) == expected["holes"]["count"] == 2
    assert len(outlines) == 1 and outlines[0].closed
    assert len(msp.query("LWPOLYLINE[layer=='Engrave']")) > 0

    cut = polyline_length(outlines[0]) + sum(2 * math.pi * c.dxf.radius for c in circles)
    assert cut == pytest.approx(expected["cut_length_in"], abs=1e-3)
    assert expected["pierces"] == 1 + len(circles)


def test_step_is_inch_solid_with_expected_volume(client, plate_request):
    archive = generate(client, plate_request, "STEP")
    expected = json.loads(archive.read("expected.json"))
    content = archive.read("PL-API.step")
    assert b"CONVERSION_BASED_UNIT('INCH'" in content

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "part.step"
        path.write_bytes(content)
        reader = STEPControl_Reader()
        Interface_Static.SetCVal_s("xstep.cascade.unit", "INCH")
        reader.ReadFile(str(path))
        reader.TransferRoots()
        shape = cq.Shape.cast(reader.OneShape())

    bb = shape.BoundingBox()
    assert (bb.xlen, bb.ylen, bb.zlen) == pytest.approx((12, 8, 0.125), abs=1e-4)
    assert shape.Volume() == pytest.approx(expected["volume_in3"], abs=1e-3)


def test_history_download_and_delete(client, plate_request):
    generate(client, plate_request, "DXF")
    jobs = client.get("/api/jobs").json()
    assert len(jobs) == 1 and jobs[0]["part_number"] == "PL-API"

    job_id = jobs[0]["id"]
    download = client.get(f"/api/jobs/{job_id}/download")
    assert download.status_code == 200 and download.content[:2] == b"PK"

    assert client.delete(f"/api/jobs/{job_id}").status_code == 204
    assert client.get("/api/jobs").json() == []
    assert client.get(f"/api/jobs/{job_id}").status_code == 404


def test_catalog(client):
    materials = client.get("/api/materials").json()
    assert materials[0]["label"] == "Mild Steel 0.125 in"
    assert materials[0]["raw_material_code"] == "ST0I0125"
    assert [f["value"] for f in client.get("/api/formats").json()] == ["DXF", "STEP", "STP"]


def test_database_follows_output_dir(tmp_path, monkeypatch):
    from cadgen.config import Settings

    monkeypatch.delenv("CADGEN_DATABASE_URL", raising=False)
    monkeypatch.setenv("CADGEN_OUTPUT_DIR", str(tmp_path))
    assert Settings().database_url == f"sqlite:///{(tmp_path / 'cadgen.db').as_posix()}"
    assert Settings(output_dir=tmp_path / "x").database_url.endswith("/x/cadgen.db")
    monkeypatch.setenv("CADGEN_DATABASE_URL", "sqlite:///elsewhere.db")
    assert Settings().database_url == "sqlite:///elsewhere.db"
