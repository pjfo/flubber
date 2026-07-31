from ._add import add_points
from ._math import interpolate_points
from ._normalize import normalize_ring
from ._rotate import rotate


def interpolate(from_shape, to_shape, max_segment_length=10, string=True):
    from_ring = normalize_ring(from_shape, max_segment_length)
    to_ring = normalize_ring(to_shape, max_segment_length)
    interpolator = interpolate_ring(from_ring, to_ring, string)

    # Extra optimization for near either end with path strings
    if not string or (
        not isinstance(from_shape, str) and not isinstance(to_shape, str)
    ):
        return interpolator

    def string_preserving(t):
        if t < 1e-4 and isinstance(from_shape, str):
            return from_shape
        if 1 - t < 1e-4 and isinstance(to_shape, str):
            return to_shape
        return interpolator(t)

    return string_preserving


def interpolate_ring(from_ring, to_ring, string=False):
    diff = len(from_ring) - len(to_ring)

    # TODO bisect and add points in one step?
    add_points(from_ring, -diff if diff < 0 else 0)
    add_points(to_ring, diff if diff > 0 else 0)

    rotate(from_ring, to_ring)

    return interpolate_points(from_ring, to_ring, string)
