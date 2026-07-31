"""flubber — best-guess methods for smoothly interpolating 2-D shapes.

A pure-Python port of Noah Veltman's flubber (https://github.com/veltman/flubber).

Shapes may be given as SVG path strings ("M0,0L10,0L10,10Z") or as rings —
lists of [x, y] points. Every function returns an interpolator: a callable
taking t in [0, 1] and returning a path string (default) or a ring.
"""

from ._interpolate import interpolate
from ._multiple import combine, interpolate_all, separate
from ._shape import from_circle, from_rect, to_circle, to_rect
from ._svg import split_path_string, to_path_string

__version__ = "0.4.2"

__all__ = [
    "interpolate",
    "separate",
    "combine",
    "interpolate_all",
    "to_circle",
    "from_circle",
    "to_rect",
    "from_rect",
    "split_path_string",
    "to_path_string",
]
