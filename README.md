# CAD Test File Generator

**Generate laser-ready flat plate and bent part packages in seconds: DXF or STEP model, dimensioned PDF drawing and a machine-readable QA record, all in one ZIP.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688)
![Tests: pytest](https://img.shields.io/badge/tests-pytest-0A9EDC)

Enter a plate size (or the flanges and bends of a bent part), holes, engraving and quantity in the browser. The app checks the design rules,
shows a live 2D / 3D / sheet-nest preview with weight, cut length, pierces and processing time,
then builds a complete package for the shop floor.

![Generated drawing sheet](docs/images/drawing.png)

---

## Contents

- [Features](#features)
- [What is in the ZIP](#what-is-in-the-zip)
- [Quick start](#quick-start)
- [Using the app](#using-the-app)
  - [Bent parts](#bent-parts)
- [How the numbers are calculated](#how-the-numbers-are-calculated)
- [Design rules](#design-rules)
- [Configuration](#configuration)
- [REST API](#rest-api)
- [Architecture](#architecture)
- [Extending](#extending)
- [Testing](#testing)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

## Features

- **Three CAD formats** from one dropdown: DXF (AutoCAD R2007), STEP and STP (AP214, written in inches).
- **Parametric flat plates:** length, width, corner radius, any number of holes (with 4-corner and
  centre patterns), and engraved text rendered from a TrueType font.
- **Bent parts (press brake):** L, U, Z, hat and any other shape with parallel bends. Enter outside
  flange lengths, angle and up/down per bend; the app unfolds the flat blank (inside radius and K-factor),
  writes the formed 3D solid to STEP and the flat pattern with bend lines to DXF.
- **Two-page PDF:** dimensioned top view, edge view, shaded 3D isometric view, properties, hole schedule
  and title block; plus a setup plan with order info, production totals, sheet nest and laser technology.
- **`expected.json`:** every value on the PDF in machine-readable form, for automated QA checks.
- **Production estimates per order (Pcs):** parts per sheet, sheets needed, total weight, scrap %,
  total cut length, pierces and runtime.
- **Design-rule checks** with clear messages before anything is generated.
- **History:** every package is stored and can be downloaded again or deleted.
- **Clean, layered code:** a pure domain model, swappable exporters and storage, and a small API.
  The UI is plain HTML/CSS/ES modules with no build step.

Units are **inches**. Built-in materials are **Mild Steel 0.125 in** and **0.140 in**
(grade 1.0038, density 0.2836 lb/in³). You can add more in the database.

## What is in the ZIP

| File | Contents |
|---|---|
| `<part>.dxf` / `.step` / `.stp` | The CAD file in the chosen format. DXF layers: `CutCurves` (through-cuts), `Engrave`, `BendLines` |
| `<part>.pdf` | Page 1: drawing sheet. Page 2: setup plan (below). More pages if the hole schedule is long |
| `expected.json` | Acceptance values: part, order, material, single-part values, totals, sheet and laser technology |

![Generated setup plan](docs/images/setup-plan.png)

## Quick start

**Requirements:** Python 3.12 and about 1 GB of disk space (CadQuery / OpenCascade).

```bash
git clone https://github.com/mudassir734-code/cad-test-file-generator.git
cd cad-test-file-generator

python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:8000** for the app and **http://127.0.0.1:8000/docs** for the interactive API docs.

On first start the app creates `output/cadgen.db` (SQLite) and fills in the reference materials.

> Developed and tested on Windows. Engraving text uses the **Arial** font; on Linux or macOS, if Arial is not
> installed, set `engraving_font` in [`cadgen/config.py`](cadgen/config.py) to a font you have (e.g. `DejaVu Sans`).

## Using the app

1. **Part:** enter a part number and pick the material (thickness comes from the material).
2. **Order:** set **Pcs** (quantity) and, optionally, revision, description, drawing number, order number and customer.
   These go onto the drawing title block, the setup plan and `expected.json`.
3. **Size:** choose **Flat plate** (length, width, corner radius) or **Bent part** (see [Bent parts](#bent-parts)).
4. **Holes:** add holes one by one, or use the *4 corners* / *Center* patterns with a diameter and inset.
5. **Engraving:** optional text, its height and centre position.
6. **Raw sheet & nesting:** sheet size (default 120 × 60 in), gap between parts and edge margin.
7. Pick **DXF / STEP / STP** and press **Generate**. The ZIP downloads and appears in the history.

The preview and the metric cards update as you type. If a rule is broken, the problems are listed
under the preview and nothing is generated until the inputs are valid.

### Bent parts

Switch **Size** to **Bent part**, then enter:

![Bent part in the app: flanges and bends editor with the formed 3D preview](docs/images/bent-part-app.png)

- **Width:** the length along the bend lines.
- **Flanges:** outside lengths, as dimensioned on a drawing. There is always one more flange than bends.
- **Bends:** angle (15–150°, 90 = right angle) and direction. **Up** folds towards the top face, **Down** away from it.
  With *+ Add bend* you get L (1 bend), U or Z (2), hat (4) and so on, up to 10 bends.
- **Inside radius** (blank = material thickness) and **K-factor** (default 0.33).

Holes and engraving are placed on the **flat blank**, whose size is shown under the bends and in the metrics.
The 3D preview shows the formed part.

![Bent part drawing: flat pattern with bend lines and notes, formed side view and 3D view](docs/images/bent-part-drawing.png)

| Output | Bent part |
|---|---|
| DXF | flat blank with bend lines on layer `BendLines`, each with a note such as `B1 UP 90 R0.125` |
| STEP / STP | the formed solid, holes and all |
| PDF | flat pattern with bend notes, formed side view, formed size, 3D view |
| `expected.json` | `part_type: "bent_part"` and a `forming` section: flanges, radius, K-factor, flat length, formed size and each bend's line position, allowance and deduction |

The flat length uses the standard bend-deduction method (A = bend angle, R = inside radius, T = thickness):

```
outside setback  OSSB = (R + T) · tan(A / 2)
bend allowance   BA   = A[rad] · (R + K · T)
bend deduction   BD   = 2 · OSSB − BA
flat length           = Σ flanges − Σ BD
```

Example: an L-bracket 4 + 3 in, 90°, T = R = 0.125 in, K = 0.33 → flat blank **6.761 in**.

## How the numbers are calculated

### One part

| Field | Rule |
|---|---|
| Size | Bounding box length × width × thickness (the flat blank for a bent part) |
| Weight | net area (outline − holes) × thickness × density |
| Cut length | outer perimeter + every hole circumference |
| Pierces | 1 for the outer profile + 1 per hole |
| Holes | number of holes |
| Bends | number of bends (0 for flat plates) |
| Engraving | marked, not cut: adds no pierces or cut length; its stroke length is reported separately |
| Surface | net area in ft² (net in² / 144) |
| Processing time (est.) | cut length / cut speed + pierces × pierce time + engraving length / engrave speed |

Example: a 12 × 8 in plate, R0.5 corners, four Ø0.5 and one Ø1.5 hole, 0.125 in mild steel →
**3.305 lb**, **50.137 in** cut length, **6** pierces.

### The whole order (× Pcs)

| Field | Rule |
|---|---|
| Pcs | quantity ordered |
| Totals | weight, cut length, pierces, engraving and runtime = one part × Pcs |
| Quantity on sheet | rectangular grid nest of the part's bounding box, 0° or 90°, with part gap and edge margin |
| Number of sheets | ceil(Pcs / quantity on sheet) |
| Production package weight | sheets × (sheet length × width × thickness × density) |
| Scrap % | 1 − (Pcs × part weight) / production package weight |

The calculations are checked against a real TRUMPF setup plan in `tests/test_production.py`
(6 parts on a 120 × 60 sheet, 285.868 lb sheet, 66.95 % scrap, 1333.76 in total cut, 00:01:40 per part).

> **Estimates:** nesting uses a rectangular grid, so true-shape nesting in your CAM can fit more parts.
> Processing times come from the per-material laser parameters in the database. Your machine/CAM
> remains the final authority for real cycle times.

## Design rules

Inputs are rejected, with a message for each problem, when:

- length or width is outside 0.5–120 in, or the corner radius is more than half the shorter side;
- a hole is smaller in diameter than the material thickness;
- a hole is closer than one material thickness to the plate edge (rounded corners included) or to another hole;
- the engraving does not fit inside the plate with that same margin;
- the plate does not fit on the raw sheet (rotation allowed), or Pcs / sheet values are out of range.

For bent parts, also when:

- the flange count is not the bend count + 1, a bend angle is outside 15–150°, or the K-factor is outside 0–0.5;
- a flange is too short to bend: it needs at least 3 × thickness of straight material plus its bend setbacks;
- a hole is closer than 2 × thickness to a bend zone, or the engraving crosses one;
- the flat blank is longer than 120 in.

## Configuration

Environment variables (all optional):

| Variable | Default | Purpose |
|---|---|---|
| `CADGEN_OUTPUT_DIR` | `./output` | Where the database and generated ZIPs are stored |
| `CADGEN_DATABASE_URL` | `sqlite:///<output dir>/cadgen.db` | Any SQLAlchemy URL, e.g. PostgreSQL |

Other settings (engraving font, history size) are in [`cadgen/config.py`](cadgen/config.py).

### Database tables

- `materials`: name, thickness, density, grade and raw-material code.
- `process_parameters`: laser technology per material (technology table, kerf, gas, nozzle, power,
  cut speed, pierce time, engrave speed). **Edit these rows to calibrate the time estimates to your machine.**
- `generation_jobs`: every generated package with its inputs and metrics. ZIPs are stored in `output/archives/`.

Older databases are upgraded automatically on start (missing columns are added).

## REST API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Status and version |
| GET | `/api/materials`, `/api/formats` | Reference data |
| POST | `/api/plates/preview` | Validate; return metrics, production values and preview geometry |
| POST | `/api/plates/generate` | Build and download the ZIP (also saved to history) |
| GET | `/api/jobs` | History |
| GET | `/api/jobs/{id}` | One history entry |
| GET | `/api/jobs/{id}/download` | Download an earlier ZIP |
| DELETE | `/api/jobs/{id}` | Remove from history |

Validation errors return **422** with `{"detail": "...", "issues": ["...", "..."]}`.

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/plates/generate \
  -H "Content-Type: application/json" \
  -o PL-1001_STEP.zip \
  -d '{
    "part_number": "PL-1001",
    "material_id": 1,
    "format": "STEP",
    "length": 12, "width": 8, "corner_radius": 0.5,
    "holes": [{"x": 1, "y": 1, "diameter": 0.5}, {"x": 6, "y": 4.5, "diameter": 1.5}],
    "engraving": {"text": "PL-1001", "height": 0.375, "x": 6, "y": 1.75},
    "order": {"quantity": 24, "revision": "A"}
  }'
```

For a bent part, leave out `length` and `corner_radius` and add `bending` (here a U-channel):

```json
"width": 6,
"bending": {
  "flanges": [2, 3, 2],
  "bends": [{"angle": 90, "direction": "UP"}, {"angle": 90, "direction": "UP"}],
  "inside_radius": null,
  "k_factor": 0.33
}
```

## Architecture

```
app.py                      entry point (python app.py, or uvicorn app:app)
cadgen/
  config.py                 settings (paths, DB URL, font)
  container.py              composition root: wires every concrete class
  main.py                   FastAPI app factory
  domain/                   pure model, no I/O
    geometry.py             Point, Line/Arc segments, Contour, Circle, PartGeometry
    plate.py                FlatPlateSpec, FlatPlateValidator (inputs), GeometryValidator (design rules)
    geometry_checks.py      point-in-polygon and distance helpers for the rules
    metrics.py              PartMetrics + MetricsCalculator
    order.py                OrderInfo (Pcs, revision, drawing no., ...), SheetSpec
    nesting.py              RectangularNester (parts per sheet, sheets needed)
    production.py           ProductionCalculator (totals, sheet weight, scrap, processing time)
    material.py, formats.py, job.py (repository ports), errors.py
  services/                 use cases
    plate_service.py        preview / generate / history
    geometry_builder.py     spec → PartGeometry (rounded rectangle, holes, engraving)
    engraving.py            text → stroke outlines (TrueType)
    package_builder.py      CAD + PDF + expected.json → ZIP
    preview.py              geometry payload for the browser preview
  exporters/                one class per output file
    dxf_exporter.py         R2007 DXF, layers CutCurves / Engrave / BendLines
    step_exporter.py        AP214 STEP/STP written in inches
    solid_builder.py        CadQuery solid shared by STEP and the PDF 3D view
    expected_json.py
    pdf/                    drawing sheet (layout, 2D/3D views, panels) + setup plan page
  persistence/              SQLAlchemy (SQLite by default) + ZIP archive storage
  api/                      HTTP layer: schemas, routes, error mapping
static/                     UI (no build step): index.html, css/, js/ (ES modules)
tests/                      metrics, validation, production and end-to-end package tests
```

Dependencies point inward: `api → services → domain`. `exporters` and `persistence` implement the
interfaces the services need, and `container.py` is the only place that knows every concrete class.

## Extending

- **New material:** add a row to `materials` and its laser parameters to `process_parameters`
  (or extend `cadgen/persistence/seed.py`).
- **New output file:** write an exporter class with an `export(context)` method in `cadgen/exporters/`
  and add it in `PackageBuilder`.
- **New part type:** add a shape to `domain/plate.py` and build its `PartGeometry` in
  `services/geometry_builder.py`. Metrics, exporters and the PDF already work from `PartGeometry`.

## Testing

```bash
python -m pytest
```

The tests cover the metric formulas against hand calculations, every design rule, the TRUMPF setup-plan
reproduction, database upgrades, and end-to-end package generation, including reading the STEP file back
to check its size and volume.

## Roadmap

Ideas where contributions are welcome:

- More part types (gussets, flanges and hems), bends in two directions, and the bend sequence for the press brake
- True-shape nesting
- More materials (stainless, aluminium) and metric units
- Docker image and CI workflow

## Contributing

Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) for the setup, code layout rules
and pull request checklist.

## License

Released under the [MIT License](LICENSE).

*TRUMPF and TruTops are trademarks of their respective owners. This project is not affiliated with or
endorsed by them; it only produces reports in a similar layout so values can be compared.*
