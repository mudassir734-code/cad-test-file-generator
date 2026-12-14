"""``expected.json``: the machine-readable acceptance record for a part.

Sections mirror a TRUMPF setup plan so QA can compare field by field:
order/part information, values for ONE part, totals for all Pcs, raw sheet
(nesting) and laser technology.
"""

from __future__ import annotations

import json

from .base import ExportContext, ExportedFile

SCHEMA_VERSION = "2.0"


class ExpectedJsonExporter:
    FILENAME = "expected.json"

    def __init__(self, cad_filename: str):
        self._cad_filename = cad_filename

    def build_document(self, context: ExportContext) -> dict:
        spec, m, prod, proc = context.spec, context.metrics, context.production, context.process
        order, sheet, material = spec.order, spec.sheet, spec.material
        engraving_text = spec.engraving.text if spec.engraving else ""
        geometry = context.geometry
        return {
            "schema_version": SCHEMA_VERSION,
            "generated_at": context.generated_at.isoformat(timespec="seconds"),
            "units": "in",
            "cad_file": {"format": spec.cad_format.value, "filename": self._cad_filename},
            # ── Part / order information ─────────────────────────
            "part_number": spec.part_number,
            "part_type": "bent_part" if geometry.forming else "flat_plate",
            "part_description": order.description,
            "drawing_number": order.drawing_number,
            "revision": order.revision,
            "order_number": order.order_number,
            "customer": order.customer,
            "pcs": order.quantity,
            "material": {
                "name": material.name,
                "grade": material.grade,
                "raw_material_code": material.raw_material_code,
                "thickness_in": material.thickness_in,
                "density_lb_per_in3": material.density_lb_per_in3,
            },
            # ── Values for ONE part ──────────────────────────────
            "size": {"length_in": m.length, "width_in": m.width, "thickness_in": m.thickness, "label": m.size_label},
            "thickness_in": m.thickness,
            "weight_lb": m.weight_lb,
            "surface_ft2": m.surface_ft2,
            "cut_length_in": m.cut_length,
            "pierces": m.pierces,
            "holes": {
                "count": m.holes,
                "items": [
                    {"x_in": round(h.center.x, 4), "y_in": round(h.center.y, 4), "diameter_in": round(h.diameter, 4)}
                    for h in geometry.holes
                ],
            },
            "cutouts": {
                "count": m.cutouts,
                "items": [
                    {"perimeter_in": round(c.length, 4), "area_in2": round(c.area, 4),
                     "bounds_in": [round(v, 4) for v in (c.bounds.min_x, c.bounds.min_y, c.bounds.max_x, c.bounds.max_y)]}
                    for c in geometry.cutouts
                ],
            },
            "bends": {
                "count": m.bends,
                "items": [
                    {"start_in": [round(b.start.x, 4), round(b.start.y, 4)], "end_in": [round(b.end.x, 4), round(b.end.y, 4)],
                     "angle_deg": b.angle_deg, "direction": b.direction}
                    for b in geometry.bend_lines
                ],
            },
            "forming": self._forming(geometry.forming),
            "engraving": {
                "present": bool(engraving_text.strip()),
                "text": engraving_text,
                "height_in": spec.engraving.height if spec.engraving else 0.0,
                "length_in": m.engraving_length,
            },
            "area": {"gross_in2": m.gross_area, "net_in2": m.net_area},
            "volume_in3": m.volume,
            "corner_radius_in": getattr(spec.shape, "corner_radius", 0.0),
            "processing_time": {
                "per_part": prod.part_time_label,
                "per_part_s": prod.part_time_s,
                "per_part_min_decimal": prod.part_time_min,
                "estimated": True,
            },
            # ── Totals for all Pcs ───────────────────────────────
            "totals": {
                "pcs": prod.quantity,
                "weight_lb": prod.total_part_weight_lb,
                "cut_length_in": prod.total_cut_length,
                "pierces": prod.total_pierces,
                "engraving_length_in": prod.total_engraving_length,
                "runtime": prod.total_time_label,
                "runtime_s": prod.total_time_s,
            },
            # ── Raw sheet / nesting ──────────────────────────────
            "sheet": {
                "raw_material_code": f"{material.raw_material_code}----{sheet.length:g}x{sheet.width:g}",
                "length_in": sheet.length,
                "width_in": sheet.width,
                "thickness_in": material.thickness_in,
                "part_gap_in": sheet.part_gap,
                "edge_margin_in": sheet.edge_margin,
                "parts_per_sheet": prod.parts_per_sheet,
                "number_of_sheets": prod.sheets_needed,
                "sheet_weight_lb": prod.sheet_weight_lb,
                "production_package_weight_lb": prod.material_weight_lb,
                "scrap_percent": prod.scrap_percent,
                "minimum_blank": {"length_in": prod.min_blank_length, "width_in": prod.min_blank_width},
                "nesting_method": "rectangular grid (estimate)",
            },
            # ── Laser technology ─────────────────────────────────
            "laser_technology": {
                "table": proc.technology_table,
                "kerf_in": proc.kerf_in,
                "gas_type": proc.gas_type,
                "gas": proc.gas_name,
                "nozzle": proc.nozzle,
                "max_laser_power_w": proc.max_laser_power_w,
                "cut_speed_in_per_min": proc.cut_speed_in_per_min,
                "pierce_time_s": proc.pierce_time_s,
                "engrave_speed_in_per_min": proc.engrave_speed_in_per_min,
            },
        }

    @staticmethod
    def _forming(forming) -> dict | None:
        """Bend data for a bent part (None for a flat plate). Flat x positions are on the blank."""
        if forming is None:
            return None
        fx, fy, fz = forming.formed_size()
        return {
            "flanges_in": list(forming.design.flanges),
            "inside_radius_in": round(forming.radius, 4),
            "k_factor": forming.k_factor,
            "flat_length_in": round(forming.flat_length, 4),
            "formed_size_in": {"x": round(fx, 4), "y": round(fy, 4), "z": round(fz, 4)},
            "bends": [
                {"index": z.index, "angle_deg": z.angle_deg, "direction": z.direction,
                 "bend_line_x_in": round(z.center_x, 4), "bend_allowance_in": round(z.allowance, 4),
                 "bend_deduction_in": round(z.deduction, 4)}
                for z in forming.zones
            ],
        }

    def export(self, context: ExportContext) -> ExportedFile:
        payload = json.dumps(self.build_document(context), indent=2, ensure_ascii=False)
        return ExportedFile(self.FILENAME, payload.encode("utf-8"))
