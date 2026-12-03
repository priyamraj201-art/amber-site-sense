"""Direction from a track crossing the camera line. Line is [x1,y1,x2,y2] in 0-1 frame fractions."""
from __future__ import annotations

from typing import Sequence


def side(pt: tuple[float, float], line: Sequence[float], w: int, h: int) -> float:
    x1, y1, x2, y2 = line[0] * w, line[1] * h, line[2] * w, line[3] * h
    return (x2 - x1) * (pt[1] - y1) - (y2 - y1) * (pt[0] - x1)


def crossing(prev: tuple[float, float], cur: tuple[float, float], line: Sequence[float], w: int, h: int,
             in_direction: str | None) -> str | None:
    """Return 'in' / 'out' if the segment prev->cur crosses the line, else None."""
    if not line or len(line) != 4:
        return None
    a, b = side(prev, line, w, h), side(cur, line, w, h)
    if a == 0 or (a > 0) == (b > 0):
        return None
    dx, dy = cur[0] - prev[0], cur[1] - prev[1]
    moving = {"left_to_right": dx > 0, "right_to_left": dx < 0,
              "top_to_bottom": dy > 0, "bottom_to_top": dy < 0}.get(in_direction or "left_to_right", dx > 0)
    return "in" if moving else "out"
