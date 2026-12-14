"""Turns engraving text into stroke outlines using a TrueType font."""

from __future__ import annotations

from ezdxf.addons import text2path
from ezdxf.enums import TextEntityAlignment
from ezdxf.fonts import fonts

from cadgen.domain.geometry import Point, Polyline
from cadgen.domain.plate import EngravingSpec

FLATTEN_TOLERANCE_IN = 0.002


class EngravingRenderer:
    def __init__(self, font_family: str):
        self._font_face = fonts.FontFace(family=font_family)

    def _font(self) -> fonts.FontFace:
        return self._font_face

    def render(self, spec: EngravingSpec) -> tuple[Polyline, ...]:
        if not spec.text.strip():
            return ()
        paths = text2path.make_paths_from_str(
            spec.text,
            self._font(),
            size=spec.height,
            align=TextEntityAlignment.MIDDLE_CENTER,
        )
        outlines: list[Polyline] = []
        for path in paths:
            for sub_path in path.sub_paths():
                points = tuple(
                    Point(v.x + spec.x, v.y + spec.y) for v in sub_path.flattening(FLATTEN_TOLERANCE_IN)
                )
                if len(points) > 1:
                    outlines.append(Polyline(points))
        return tuple(outlines)
