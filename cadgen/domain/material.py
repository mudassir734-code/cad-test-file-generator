"""Material and laser process value objects."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Material:
    id: int
    name: str
    thickness_in: float
    density_lb_per_in3: float
    grade: str = "1.0038"  # EN material number (S235JR mild steel), as shown on TRUMPF setup plans
    raw_material_code: str = ""  # e.g. ST0I0125 = steel, inch, 0.125 in

    @property
    def label(self) -> str:
        return f"{self.name} {self.thickness_in:.3f} in"


GAS_NAMES = {1: "Oxygen", 2: "Nitrogen", 4: "Compressed air"}


@dataclass(frozen=True)
class ProcessParameters:
    """Laser technology for one material/thickness.

    Speeds and pierce times drive the processing-time *estimate*; the machine's
    own CAM (e.g. TruTops) remains the authority for real cycle times.
    """

    material_id: int
    technology_table: str
    cut_speed_in_per_min: float
    pierce_time_s: float
    engrave_speed_in_per_min: float
    kerf_in: float
    gas_type: int
    nozzle: str
    max_laser_power_w: int

    @property
    def gas_name(self) -> str:
        return GAS_NAMES.get(self.gas_type, f"Type {self.gas_type}")
