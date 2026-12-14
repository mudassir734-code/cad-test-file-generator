"""Metrics must match closed-form formulas for a rounded rectangle with holes."""

from __future__ import annotations

import math
from dataclasses import replace

import pytest

from cadgen.domain.metrics import MetricsCalculator
from cadgen.domain.plate import FlatPlateValidator, GeometryValidator, RectangleShape
from cadgen.services.engraving import EngravingRenderer
from cadgen.services.geometry_builder import PlateGeometryBuilder, rounded_rectangle

from .conftest import MILD_STEEL


@pytest.fixture
def builder() -> PlateGeometryBuilder:
    return PlateGeometryBuilder(EngravingRenderer("Arial"), FlatPlateValidator(), GeometryValidator())


@pytest.mark.parametrize("radius", [0.0, 0.25, 0.5, 4.0])
def test_rounded_rectangle_area_and_perimeter(radius):
    contour = rounded_rectangle(12.0, 8.0, radius)
    assert contour.area == pytest.approx(96.0 - (4 - math.pi) * radius**2)
    assert contour.length == pytest.approx(40.0 - 8 * radius + 2 * math.pi * radius)
    b = contour.bounds
    assert (b.width, b.height) == pytest.approx((12.0, 8.0))


def test_plate_metrics(builder, plate_spec):
    geometry = builder.build(plate_spec)
    m = MetricsCalculator().calculate(geometry, MILD_STEEL)

    holes_area = 4 * math.pi * 0.25**2 + math.pi * 0.75**2
    net_area = 96.0 - (4 - math.pi) * 0.25 - holes_area
    perimeter = 40.0 - 4.0 + math.pi
    holes_cut = 4 * math.pi * 0.5 + math.pi * 1.5

    assert (m.length, m.width, m.thickness) == (12.0, 8.0, 0.125)
    assert m.net_area == pytest.approx(net_area, abs=1e-4)
    assert m.surface_ft2 == pytest.approx(net_area / 144, abs=1e-6)
    assert m.weight_lb == pytest.approx(net_area * 0.125 * 0.2836, abs=1e-4)
    assert m.cut_length == pytest.approx(perimeter + holes_cut, abs=1e-4)
    assert (m.pierces, m.holes, m.cutouts, m.bends) == (6, 5, 0, 0)
    assert m.engraving_length > 0


def test_plain_plate_weight(builder, plate_spec):
    spec = replace(plate_spec, shape=RectangleShape(12.0, 8.0), engraving=None)
    m = MetricsCalculator().calculate(builder.build(spec), MILD_STEEL)
    assert m.weight_lb == pytest.approx(12 * 8 * 0.125 * 0.2836, abs=1e-4)  # 3.4032 lb
    assert m.pierces == 1
    assert m.engraving_length == 0
