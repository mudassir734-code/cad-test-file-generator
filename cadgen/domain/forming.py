"""Sheet-metal forming: parallel bends, the flat blank they unfold to, and the formed shape.

Conventions
* A bent part is a strip of width ``W`` (model Y) folded about lines parallel to Y.
* Flange lengths are **outside** dimensions, measured to the virtual sharp
  (where the outer surfaces of neighbouring flanges would meet), as on a drawing.
* The flat blank lies in X (``0 .. flat_length``) and Y (``0 .. W``). Its top face
  (z = thickness) is the face that is up when the part lies flat; an ``UP`` bend
  folds the next flange towards that face, ``DOWN`` away from it.

Formulas (angles are the bend angle, i.e. how far the flange turns; 90° = L-bracket)
* outside setback   OSSB = (R + T) · tan(A / 2)
* bend allowance    BA   = A[rad] · (R + K · T)      (length of the neutral arc)
* bend deduction    BD   = 2 · OSSB − BA
* flat length       = Σ flange lengths − Σ BD
"""

from __future__ import annotations

import math
from dataclasses import dataclass

UP = "UP"
DOWN = "DOWN"
DIRECTIONS = (UP, DOWN)

DEFAULT_K_FACTOR = 0.33  # typical for air-bending mild steel
MIN_BEND_ANGLE_DEG = 15.0
MAX_BEND_ANGLE_DEG = 150.0
MAX_BENDS = 10
BEND_SAMPLES = 12  # points per bend arc in sampled outlines


@dataclass(frozen=True)
class BendSpec:
    angle_deg: float = 90.0
    direction: str = UP


@dataclass(frozen=True)
class BendDesign:
    """What the user designs: flange lengths (outside) and the bends between them."""

    flanges: tuple[float, ...]
    bends: tuple[BendSpec, ...]
    inside_radius: float | None = None  # None: one material thickness
    k_factor: float = DEFAULT_K_FACTOR

    def radius_for(self, thickness: float) -> float:
        return thickness if self.inside_radius is None else self.inside_radius


def outside_setback(angle_deg: float, radius: float, thickness: float) -> float:
    return (radius + thickness) * math.tan(math.radians(angle_deg) / 2.0)


def bend_allowance(angle_deg: float, radius: float, thickness: float, k_factor: float) -> float:
    return math.radians(angle_deg) * (radius + k_factor * thickness)


@dataclass(frozen=True)
class BendZone:
    """Where one bend sits on the flat blank: the strip ``start_x .. end_x`` gets curved."""

    index: int
    start_x: float
    end_x: float
    angle_deg: float
    direction: str
    allowance: float
    deduction: float

    @property
    def center_x(self) -> float:
        return (self.start_x + self.end_x) / 2.0


@dataclass(frozen=True)
class _Frame:
    """A 2D frame in the formed cross-section (model X, Z) at the start of a flat stretch."""

    px: float
    pz: float
    dx: float  # direction along the material
    dz: float

    @property
    def normal(self) -> tuple[float, float]:  # towards the top face
        return -self.dz, self.dx


def _rotate(x: float, z: float, angle: float) -> tuple[float, float]:
    c, s = math.cos(angle), math.sin(angle)
    return x * c - z * s, x * s + z * c


class FormedPart:
    """Unfolds a :class:`BendDesign` and maps flat-blank points onto the formed part."""

    def __init__(self, design: BendDesign, width: float, thickness: float):
        self.design = design
        self.width = width
        self.thickness = thickness
        self.radius = design.radius_for(thickness)
        self.k_factor = design.k_factor
        self._straights: list[tuple[float, float]] = []  # flat x ranges of the straight flanges
        self.zones: tuple[BendZone, ...] = ()
        self._frames: list[_Frame] = []
        self._unfold()
        self._fold()

    # ── unfolding ────────────────────────────────────────────────
    def setbacks(self) -> list[float]:
        return [outside_setback(b.angle_deg, self.radius, self.thickness) for b in self.design.bends]

    def straight_lengths(self) -> list[float]:
        """Length of the flat (unbent) part of each flange."""
        sb = self.setbacks()
        return [
            length - (sb[i - 1] if i > 0 else 0.0) - (sb[i] if i < len(sb) else 0.0)
            for i, length in enumerate(self.design.flanges)
        ]

    def _unfold(self) -> None:
        x = 0.0
        zones = []
        straights = self.straight_lengths()
        for i, straight in enumerate(straights):
            self._straights.append((x, x + straight))
            x += straight
            if i < len(self.design.bends):
                bend = self.design.bends[i]
                ba = bend_allowance(bend.angle_deg, self.radius, self.thickness, self.k_factor)
                bd = 2 * outside_setback(bend.angle_deg, self.radius, self.thickness) - ba
                zones.append(BendZone(i + 1, x, x + ba, bend.angle_deg, bend.direction, ba, bd))
                x += ba
        self.zones = tuple(zones)
        self.flat_length = x

    # ── folding ──────────────────────────────────────────────────
    def _fold(self) -> None:
        frame = _Frame(0.0, 0.0, 1.0, 0.0)
        for i, (a, b) in enumerate(self._straights):
            self._frames.append(frame)
            if i == len(self.zones):
                break
            zone = self.zones[i]
            ex, ez = frame.px + (b - a) * frame.dx, frame.pz + (b - a) * frame.dz
            cx, cz, sweep = self._bend_center(ex, ez, frame, zone)
            rx, rz = _rotate(ex - cx, ez - cz, sweep)
            dx, dz = _rotate(frame.dx, frame.dz, sweep)
            frame = _Frame(cx + rx, cz + rz, dx, dz)

    def _bend_center(self, ex: float, ez: float, frame: _Frame, zone: BendZone) -> tuple[float, float, float]:
        """Centre of the bend arc and the signed turn, for a bend starting at bottom-face point (ex, ez)."""
        nx, nz = frame.normal
        sweep = math.radians(zone.angle_deg)
        if zone.direction == UP:  # inner surface is the top face
            offset = self.radius + self.thickness
            return ex + offset * nx, ez + offset * nz, sweep
        return ex - self.radius * nx, ez - self.radius * nz, -sweep

    def map_point(self, flat_x: float, flat_y: float, depth: float) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
        """Flat-blank point (x, y) at ``depth`` above the bottom face → (3D point, unit normal of the top face)."""
        last = len(self._straights) - 1
        for i, (a, b) in enumerate(self._straights):
            if flat_x <= b + 1e-9 or i == last:
                return self._on_straight(self._frames[i], flat_x - a, flat_y, depth)
            if flat_x < self.zones[i].end_x - 1e-9:
                return self._on_bend(i, flat_x, flat_y, depth)
        raise AssertionError("unreachable")  # the last straight takes every remaining x

    def _on_straight(self, frame: _Frame, u: float, y: float, depth: float):
        nx, nz = frame.normal
        x = frame.px + u * frame.dx + depth * nx
        z = frame.pz + u * frame.dz + depth * nz
        return (x, y, z), (nx, 0.0, nz)

    def _on_bend(self, i: int, flat_x: float, y: float, depth: float):
        zone, frame = self.zones[i], self._frames[i]
        a, b = self._straights[i]
        ex, ez = frame.px + (b - a) * frame.dx, frame.pz + (b - a) * frame.dz
        cx, cz, sweep = self._bend_center(ex, ez, frame, zone)
        fraction = (flat_x - zone.start_x) / zone.allowance
        nx, nz = frame.normal
        px, pz = _rotate(ex + depth * nx - cx, ez + depth * nz - cz, sweep * fraction)
        rnx, rnz = _rotate(nx, nz, sweep * fraction)
        return (cx + px, y, cz + pz), (rnx, 0.0, rnz)

    # ── outlines ─────────────────────────────────────────────────
    def path_stations(self) -> list[tuple[float, bool]]:
        """Flat x positions along the strip; True marks a point inside a bend (arc sample)."""
        stations: list[tuple[float, bool]] = [(0.0, False)]
        for zone in self.zones:
            stations.append((zone.start_x, False))
            stations += [(zone.start_x + zone.allowance * k / BEND_SAMPLES, True) for k in range(1, BEND_SAMPLES)]
            stations.append((zone.end_x, False))
        stations.append((self.flat_length, False))
        return stations

    def section(self) -> list[tuple[float, float]]:
        """Closed cross-section polygon (model X, Z): bottom face forwards, top face back."""
        xs = [x for x, _ in self.path_stations()]
        bottom = [self.map_point(x, 0.0, 0.0)[0] for x in xs]
        top = [self.map_point(x, 0.0, self.thickness)[0] for x in reversed(xs)]
        return [(p[0], p[2]) for p in bottom + top]

    def formed_size(self) -> tuple[float, float, float]:
        """Bounding box of the formed part: (X extent, width, Z extent)."""
        pts = self.section()
        xs, zs = [p[0] for p in pts], [p[1] for p in pts]
        return max(xs) - min(xs), self.width, max(zs) - min(zs)

    def zone_at(self, flat_x: float, margin: float = 0.0) -> BendZone | None:
        return next((z for z in self.zones if z.start_x - margin < flat_x < z.end_x + margin), None)
