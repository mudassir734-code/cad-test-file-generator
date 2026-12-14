"""Reference data inserted on first start (and filled into older databases)."""

from __future__ import annotations

from .database import Database
from .models import MaterialRecord, ProcessParametersRecord

# Raw-material codes follow the TRUMPF convention: ST0I0140 = steel, inch, 0.140 in.
DEFAULT_MATERIALS = [
    {"id": 1, "name": "Mild Steel", "thickness_in": 0.125, "density_lb_per_in3": 0.2836,
     "grade": "1.0038", "raw_material_code": "ST0I0125"},
    {"id": 2, "name": "Mild Steel", "thickness_in": 0.140, "density_lb_per_in3": 0.2836,
     "grade": "1.0038", "raw_material_code": "ST0I0140"},
]

# Kerf, gas, nozzle and power for 0.140 in are taken from a reference TRUMPF setup plan
# (table ST014IA0-O2S0-30-2). Cut speed 150 in/min + 0.5 s per pierce reproduces that
# plan's 00:01:40 for a 222.294 in / 22-pierce part. 0.125 in values are estimates.
DEFAULT_PROCESSES = [
    {"material_id": 1, "technology_table": "ST012IA0-O2S0-30-2", "cut_speed_in_per_min": 165.0,
     "pierce_time_s": 0.4, "engrave_speed_in_per_min": 300.0, "kerf_in": 0.02, "gas_type": 1,
     "nozzle": "EAA08", "max_laser_power_w": 6000},
    {"material_id": 2, "technology_table": "ST014IA0-O2S0-30-2", "cut_speed_in_per_min": 150.0,
     "pierce_time_s": 0.5, "engrave_speed_in_per_min": 300.0, "kerf_in": 0.02, "gas_type": 1,
     "nozzle": "EAA08", "max_laser_power_w": 6000},
]


def seed_reference_data(db: Database) -> None:
    with db.session() as s:
        for material in DEFAULT_MATERIALS:
            record = s.get(MaterialRecord, material["id"])
            if record is None:
                s.add(MaterialRecord(**material))
            elif not record.raw_material_code:  # row from an older version
                record.grade = material["grade"]
                record.raw_material_code = material["raw_material_code"]
        s.flush()
        for process in DEFAULT_PROCESSES:
            if s.get(ProcessParametersRecord, process["material_id"]) is None:
                s.add(ProcessParametersRecord(**process))
