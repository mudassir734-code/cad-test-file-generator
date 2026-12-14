from __future__ import annotations

from dataclasses import replace

import pytest

from cadgen.domain.errors import ValidationError
from cadgen.domain.plate import EngravingSpec, FlatPlateValidator, GeometryValidator, HoleSpec
from cadgen.services.engraving import EngravingRenderer
from cadgen.services.geometry_builder import PlateGeometryBuilder


@pytest.fixture
def builder() -> PlateGeometryBuilder:
    return PlateGeometryBuilder(EngravingRenderer("Arial"), FlatPlateValidator(), GeometryValidator())


def with_shape(spec, **changes):
    return replace(spec, shape=replace(spec.shape, **changes))


def issues_for(builder, spec) -> list[str]:
    with pytest.raises(ValidationError) as exc:
        builder.build(spec)
    return exc.value.issues


def test_valid_spec_passes(builder, plate_spec):
    assert builder.build(plate_spec).holes


def test_hole_too_close_to_edge(builder, plate_spec):
    issues = issues_for(builder, with_shape(plate_spec, holes=(HoleSpec(0.3, 4, 0.5),)))
    assert "from the plate edge" in issues[0]


def test_hole_in_rounded_corner_is_rejected(builder, plate_spec):
    # Inside the bounding box but outside the R2 corner arc.
    spec = with_shape(plate_spec, corner_radius=2.0, holes=(HoleSpec(0.6, 0.6, 0.5),))
    assert issues_for(builder, spec)


def test_hole_smaller_than_thickness(builder, plate_spec):
    issues = issues_for(builder, with_shape(plate_spec, holes=(HoleSpec(6, 4, 0.1),)))
    assert "below the minimum" in issues[0]


def test_overlapping_holes(builder, plate_spec):
    spec = with_shape(plate_spec, holes=(HoleSpec(5, 4, 1.0), HoleSpec(5.8, 4, 1.0)))
    assert "between them" in issues_for(builder, spec)[0]


def test_corner_radius_too_large(builder, plate_spec):
    assert issues_for(builder, with_shape(plate_spec, corner_radius=5.0))


def test_engraving_outside_plate_is_rejected(client, plate_request):
    plate_request["engraving"] = {"text": "WAY TOO LONG FOR THIS PLATE", "height": 1.0, "x": 6, "y": 4}
    response = client.post("/api/plates/preview", json=plate_request)
    assert response.status_code == 422
    assert "Engraving does not fit" in response.json()["issues"][0]


def test_engraving_spec_is_optional(builder, plate_spec):
    builder.build(replace(plate_spec, engraving=None))
    builder.build(replace(plate_spec, engraving=EngravingSpec("", 0.375, 6, 4)))


def test_rectangle_requires_size(client, plate_request):
    del plate_request["length"]
    assert client.post("/api/plates/preview", json=plate_request).status_code == 422
