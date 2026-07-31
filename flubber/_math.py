import math

from ._format import to_path_string
from ._polygon import polygon_centroid as _d3_centroid


def distance(a, b):
    return math.sqrt(
        (a[0] - b[0]) * (a[0] - b[0]) + (a[1] - b[1]) * (a[1] - b[1])
    )


def point_along(a, b, pct):
    return [a[0] + (b[0] - a[0]) * pct, a[1] + (b[1] - a[1]) * pct]


def same_point(a, b):
    return distance(a, b) < 1e-9


def interpolate_points(a, b, string=False):
    interpolators = [interpolate_point(d, b[i]) for i, d in enumerate(a)]

    def interpolator(t):
        values = [fn(t) for fn in interpolators]
        return to_path_string(values) if string else values

    return interpolator


def interpolate_point(a, b):
    def interpolator(t):
        return [d + t * (b[i] - d) for i, d in enumerate(a)]

    return interpolator


def is_finite_number(number):
    return (
        isinstance(number, (int, float))
        and not isinstance(number, bool)
        and math.isfinite(number)
    )


def polygon_centroid(polygon):
    # Use plain mean if it's a degenerate polygon (collinear points or single point)
    if _non_zero_area(polygon):
        return _d3_centroid(polygon)
    return [
        (polygon[0][0] + polygon[-1][0]) / 2,
        (polygon[0][1] + polygon[-1][1]) / 2,
    ]


def _non_zero_area(polygon):
    for i in range(len(polygon) - 2):
        a = polygon[i]
        b = polygon[i + 1]
        c = polygon[i + 2]
        if a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]):
            return True
    return False
