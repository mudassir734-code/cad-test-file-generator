"""Shaded isometric rendering of the solid model, returned as PNG bytes."""

from __future__ import annotations

import io

import matplotlib

matplotlib.use("Agg")  # headless: never open a window on the server

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection  # noqa: E402

from cadgen.domain.geometry import PartGeometry  # noqa: E402
from cadgen.exporters.solid_builder import SolidBuilder  # noqa: E402

_BASE_RGB = np.array([0.62, 0.68, 0.76])  # steel blue-grey
_LIGHT = np.array([0.35, -0.45, 0.82])
_EDGE_SAMPLES = 24


class IsometricRenderer:
    def __init__(self, solid_builder: SolidBuilder, tessellation_tolerance: float = 0.01):
        self._solid_builder = solid_builder
        self._tolerance = tessellation_tolerance

    def render_png(self, geometry: PartGeometry, width_in: float = 4.0, height_in: float = 3.4, dpi: int = 220) -> bytes:
        shape = self._solid_builder.build(geometry).val()
        triangles = self._triangles(shape)
        edges = self._edges(shape)

        fig = plt.figure(figsize=(width_in, height_in), dpi=dpi)
        ax = fig.add_axes([0, 0, 1, 1], projection="3d")
        ax.computed_zorder = False  # thin plate: draw faces, then edges, then engraving on top
        shades = self._shade(triangles)
        # Edge colour = face colour hides hairline seams between triangles.
        ax.add_collection3d(
            Poly3DCollection(triangles, facecolors=shades, edgecolors=shades, linewidths=0.3, zorder=1)
        )
        ax.add_collection3d(Line3DCollection(edges, colors="#111827", linewidths=0.45, zorder=2))
        engraving = self._engraving_lines(geometry)
        if engraving:
            ax.add_collection3d(Line3DCollection(engraving, colors="#B91C1C", linewidths=0.35, zorder=3))

        self._frame(ax, shape.BoundingBox())
        buffer = io.BytesIO()
        fig.savefig(buffer, format="png", transparent=True)
        plt.close(fig)
        return self._crop_to_content(buffer.getvalue())

    @staticmethod
    def _crop_to_content(png: bytes, margin: int = 12) -> bytes:
        image = Image.open(io.BytesIO(png))
        box = image.getchannel("A").getbbox()
        if box:
            left, top, right, bottom = box
            image = image.crop((max(0, left - margin), max(0, top - margin),
                                min(image.width, right + margin), min(image.height, bottom + margin)))
        out = io.BytesIO()
        image.save(out, format="PNG")
        return out.getvalue()

    def _triangles(self, shape) -> np.ndarray:
        vertices, faces = shape.tessellate(self._tolerance, 0.2)
        points = np.array([v.toTuple() for v in vertices])
        return points[np.array(faces)]

    @staticmethod
    def _shade(triangles: np.ndarray) -> np.ndarray:
        normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        normals /= np.linalg.norm(normals, axis=1, keepdims=True) + 1e-12
        light = _LIGHT / np.linalg.norm(_LIGHT)
        intensity = 0.45 + 0.55 * np.clip(np.abs(normals @ light), 0, 1)
        return np.clip(intensity[:, None] * _BASE_RGB, 0, 1)

    @staticmethod
    def _edges(shape) -> list[np.ndarray]:
        ts = np.linspace(0.0, 1.0, _EDGE_SAMPLES)
        return [np.array([p.toTuple() for p in edge.positions(ts)]) for edge in shape.Edges()]

    @staticmethod
    def _engraving_lines(geometry: PartGeometry) -> list[np.ndarray]:
        """Engraving sits on the top face; on a bent part it follows its flange."""
        depth = geometry.thickness + 1e-3
        if geometry.forming is None:
            return [np.array([(p.x, p.y, depth) for p in stroke.points]) for stroke in geometry.engraving]
        place = geometry.forming.map_point
        return [np.array([place(p.x, p.y, depth)[0] for p in stroke.points]) for stroke in geometry.engraving]

    @staticmethod
    def _frame(ax, box) -> None:
        ax.set_xlim(box.xmin, box.xmax)
        ax.set_ylim(box.ymin, box.ymax)
        ax.set_zlim(box.zmin, box.zmax)
        ax.set_box_aspect((box.xlen, box.ylen, box.zlen), zoom=0.9)  # true proportions
        ax.view_init(elev=30, azim=-60)
        ax.set_axis_off()
        ax.set_proj_type("ortho")
