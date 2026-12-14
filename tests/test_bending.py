"""Bent parts: unfolding math, formed shape, bend design rules and the full package."""

from __future__ import annotations

import io
import json
import math
import tempfile
import zipfile
from dataclasses import replace
from pathlib import Path

import cadquery as cq
import ezdxf
import pytest
from OCP.Interface import Interface_Static
from OCP.STEPControl import STEPControl_Reader

from cadgen.domain.errors import ValidationError
from cadgen.domain.forming import DOWN, UP, BendDesign, BendSpec, FormedPart
from cadgen.domain.metrics import MetricsCalculator
from cadgen.domain.plate import BentShape, EngravingSpec, FlatPlateSpec, FlatPlateValidator, GeometryValidator, HoleSpec
from cadgen.exporters.solid_builder import SolidBuilder
from cadgen.services.engraving import EngravingRenderer
from cadgen.services.geometry_builder import PlateGeometryBuilder

from .conftest import MILD_STEEL

T = 0.125  # MILD_STEEL thickness
L_BRACKET = BendDesign(flanges=(4.0, 3.0), bends=(BendSpec(90, UP),))


@pytest.fixture
def builder() -> PlateGeometryBuilder:
    return PlateGeometryBuilder(EngravingRenderer("Arial"), FlatPlateValidator(), GeometryValidator())


def bent_spec(plate_spec, design=L_BRACKET, holes=(), engraving=None, width=6.0) -> FlatPlateSpec:
    return replace(plate_spec, shape=BentShape(width, design, tuple(holes)), engraving=engraving)


# ── Unfolding math ──────────────────────────────────────────────
def test_l_bracket_flat_length_matches_hand_calculation():
    # R = T = 0.125, K = 0.33, 90°: OSSB = 0.25, BA = π/2 · (0.125 + 0.33 · 0.125) = 0.26114
    part = FormedPart(L_BRACKET, 6.0, T)
    bend_allowance = math.pi / 2 * (T + 0.33 * T)
    assert part.flat_length == pytest.approx(4 + 3 - 2 * 0.25 + bend_allowance)  # 6.7611
    zone = part.zones[0]
    assert (zone.start_x, zone.allowance) == pytest.approx((3.75, bend_allowance))
    assert zone.deduction == pytest.approx(0.5 - bend_allowance)


@pytest.mark.parametrize(
    ("flanges", "bends", "size"),
    [
        ((4, 3), (BendSpec(90, UP),), (4, 6, 3)),  # L-bracket
        ((4, 3), (BendSpec(90, DOWN),), (4, 6, 3)),
        ((2, 3, 2), (BendSpec(90, UP), BendSpec(90, UP)), (2, 6, 3)),  # U-channel
        ((2, 2, 2), (BendSpec(90, UP), BendSpec(90, DOWN)), (4 - T, 6, 2)),  # Z: outside dims on opposite faces
        ((3, 3), (BendSpec(45, UP),), (3 + 3 * math.cos(math.pi / 4), 6, 3 * math.sin(math.pi / 4) + T * math.cos(math.pi / 4))),
    ],
)
def test_formed_size(flanges, bends, size):
    assert FormedPart(BendDesign(flanges, bends), 6.0, T).formed_size() == pytest.approx(size, abs=1e-9)


@pytest.mark.parametrize("bends", [(BendSpec(90, UP), BendSpec(90, UP)), (BendSpec(60, DOWN), BendSpec(120, UP))])
def test_solid_volume_equals_flat_blank_when_neutral_axis_is_centred(builder, plate_spec, bends):
    # With K = 0.5 the neutral axis is mid-thickness, so folding must not change the volume.
    design = BendDesign((2.0, 3.0, 2.5), bends, k_factor=0.5)
    holes = (HoleSpec(1.0, 2.0, 0.5), HoleSpec(1.0, 4.0, 0.5))
    geometry = builder.build(bent_spec(plate_spec, design, holes))
    solid = SolidBuilder().build(geometry).val()
    assert solid.isValid()
    metrics = MetricsCalculator().calculate(geometry, MILD_STEEL)
    assert solid.Volume() == pytest.approx(metrics.volume, abs=1e-4)


def test_metrics_use_the_flat_blank(builder, plate_spec):
    geometry = builder.build(bent_spec(plate_spec, holes=(HoleSpec(1.5, 3, 0.5),)))
    m = MetricsCalculator().calculate(geometry, MILD_STEEL)
    flat = FormedPart(L_BRACKET, 6.0, T).flat_length
    assert (m.length, m.width, m.bends, m.pierces) == pytest.approx((flat, 6.0, 1, 2), abs=1e-4)
    assert m.cut_length == pytest.approx(2 * (flat + 6) + math.pi * 0.5, abs=1e-4)


# ── Design rules ────────────────────────────────────────────────
def issues(builder, spec) -> list[str]:
    with pytest.raises(ValidationError) as exc:
        builder.build(spec)
    return exc.value.issues


def test_short_flange_is_rejected(builder, plate_spec):
    design = BendDesign((0.4, 3.0), (BendSpec(90, UP),))
    assert "Flange 1" in issues(builder, bent_spec(plate_spec, design))[0]


def test_flange_and_bend_counts_must_match(builder, plate_spec):
    design = BendDesign((4.0, 3.0, 2.0), (BendSpec(90, UP),))
    assert any("one more flange than bends" in i for i in issues(builder, bent_spec(plate_spec, design)))


def test_bend_angle_and_direction_are_checked(builder, plate_spec):
    design = BendDesign((4.0, 3.0), (BendSpec(170, "SIDEWAYS"),))
    found = issues(builder, bent_spec(plate_spec, design))
    assert any("angle" in i for i in found) and any("direction" in i for i in found)


def test_hole_too_close_to_a_bend_is_rejected(builder, plate_spec):
    found = issues(builder, bent_spec(plate_spec, holes=(HoleSpec(3.6, 3, 0.5),)))
    assert "away from bend 1" in found[0]


def test_engraving_across_a_bend_is_rejected(builder, plate_spec):
    found = issues(builder, bent_spec(plate_spec, engraving=EngravingSpec("ACROSS THE BEND", 0.3, 3.9, 3)))
    assert "crosses bend 1" in found[0]


# ── Full package ────────────────────────────────────────────────
@pytest.fixture
def bent_request(plate_request) -> dict:
    request = {**plate_request, "part_number": "BR-API", "width": 6}
    del request["length"]
    request.update(
        holes=[{"x": 1.5, "y": 1.5, "diameter": 0.5}, {"x": 5.5, "y": 3, "diameter": 0.75}],
        engraving={"text": "BR", "height": 0.3, "x": 1.8, "y": 3.5},
        bending={"flanges": [4, 3], "bends": [{"angle": 90, "direction": "UP"}]},
    )
    return request


def generate(client, request, fmt):
    response = client.post("/api/plates/generate", json={**request, "format": fmt})
    assert response.status_code == 200, response.text
    return zipfile.ZipFile(io.BytesIO(response.content))


def test_bent_dxf_has_flat_blank_and_bend_note(client, bent_request):
    archive = generate(client, bent_request, "DXF")
    msp = ezdxf.read(io.StringIO(archive.read("BR-API.dxf").decode("utf-8"))).modelspace()
    bend_line = msp.query("LINE[layer=='BendLines']")[0]
    assert bend_line.dxf.start.x == pytest.approx(3.75 + math.pi / 2 * (T + 0.33 * T) / 2, abs=1e-4)
    assert msp.query("TEXT[layer=='BendLines']")[0].dxf.text == "B1 UP 90 R0.125"

    expected = json.loads(archive.read("expected.json"))
    assert expected["part_type"] == "bent_part"
    forming = expected["forming"]
    assert forming["formed_size_in"] == {"x": 4.0, "y": 6.0, "z": 3.0}
    assert forming["flat_length_in"] == pytest.approx(6.7611, abs=1e-4)
    assert expected["bends"]["count"] == 1


def test_bent_step_is_the_formed_solid(client, bent_request):
    archive = generate(client, bent_request, "STEP")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "part.step"
        path.write_bytes(archive.read("BR-API.step"))
        reader = STEPControl_Reader()
        Interface_Static.SetCVal_s("xstep.cascade.unit", "INCH")
        reader.ReadFile(str(path))
        reader.TransferRoots()
        shape = cq.Shape.cast(reader.OneShape())
    bb = shape.BoundingBox()
    assert (bb.xlen, bb.ylen, bb.zlen) == pytest.approx((4, 6, 3), abs=1e-4)


def test_preview_returns_formed_view(client, bent_request):
    preview = client.post("/api/plates/preview", json=bent_request).json()
    formed = preview["geometry"]["formed"]
    assert formed["size"] == [4.0, 6.0, 3.0]
    assert len(formed["holes"]) == 2 and formed["engraving"]


def test_flat_plate_still_needs_a_length(client, plate_request):
    del plate_request["length"]
    assert client.post("/api/plates/preview", json=plate_request).status_code == 422
