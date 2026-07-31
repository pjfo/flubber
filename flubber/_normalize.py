from ._add import bisect
from ._errors import INVALID_INPUT
from ._math import is_finite_number, same_point
from ._polygon import polygon_area
from ._svg import path_string_to_ring


def normalize_ring(ring, max_segment_length=None):
    skip_bisect = None

    if isinstance(ring, str):
        converted = path_string_to_ring(ring, max_segment_length)
        ring = converted["ring"]
        skip_bisect = converted.get("skipBisect")
    elif not isinstance(ring, (list, tuple)):
        raise TypeError(INVALID_INPUT)

    points = list(ring)

    if not _valid_ring(points):
        raise TypeError(INVALID_INPUT)

    # TODO skip this test to avoid scale issues?
    # Chosen epsilon (1e-9) is problematic for small coordinate range
    if len(points) > 1 and same_point(points[0], points[-1]):
        points.pop()

    area = polygon_area(points)

    # Make all rings clockwise
    if area > 0:
        points.reverse()

    if (
        not skip_bisect
        and max_segment_length
        and is_finite_number(max_segment_length)
        and max_segment_length > 0
    ):
        bisect(points, max_segment_length)

    return points


def _valid_ring(ring):
    return all(
        isinstance(point, (list, tuple))
        and len(point) >= 2
        and is_finite_number(point[0])
        and is_finite_number(point[1])
        for point in ring
    )
